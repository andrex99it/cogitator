from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import asyncio
import bcrypt
import jwt
import secrets
from bson import ObjectId

from auth_utils import clear_auth_cookies, set_auth_cookies, to_utc_datetime
from fivem import (
    FiveMApiError,
    clean_hostname,
    extract_full_server_data,
    fetch_server_json,
    fivem_client,
    match_player,
    max_clients,
    parse_player_identifiers,
    parse_players,
)

ROOT_DIR = Path(__file__).parent

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# JWT Configuration
JWT_ALGORITHM = "HS256"

def get_jwt_secret() -> str:
    return os.environ["JWT_SECRET"]

# Password Hashing
def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))

# JWT Token Management
def create_access_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        "type": "access"
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
        "type": "refresh"
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

# Auth Helper
async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])}, {"_id": 0, "password_hash": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user["id"] = payload["sub"]
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def get_current_user_optional(request: Request) -> Optional[dict]:
    try:
        return await get_current_user(request)
    except HTTPException:
        return None

async def require_admin(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

# Auth Models
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class ForgotPassword(BaseModel):
    email: EmailStr

class ResetPassword(BaseModel):
    token: str
    new_password: str

class GoogleAuthCallback(BaseModel):
    session_id: str

# Brute Force Protection
async def check_brute_force(ip: str, email: str):
    identifier = f"{ip}:{email.lower()}"
    attempt = await db.login_attempts.find_one({"identifier": identifier})
    if attempt:
        if attempt.get("locked_until"):
            locked_until = to_utc_datetime(attempt["locked_until"])
            if locked_until > datetime.now(timezone.utc):
                raise HTTPException(status_code=429, detail="Too many failed attempts. Try again later.")
    return identifier

async def record_failed_attempt(identifier: str):
    attempt = await db.login_attempts.find_one({"identifier": identifier})
    if attempt:
        count = attempt.get("count", 0) + 1
        update = {"$set": {"count": count, "last_attempt": datetime.now(timezone.utc)}}
        if count >= 5:
            update["$set"]["locked_until"] = datetime.now(timezone.utc) + timedelta(minutes=15)
        await db.login_attempts.update_one({"identifier": identifier}, update)
    else:
        await db.login_attempts.insert_one({
            "identifier": identifier,
            "count": 1,
            "last_attempt": datetime.now(timezone.utc)
        })

async def clear_failed_attempts(identifier: str):
    await db.login_attempts.delete_one({"identifier": identifier})

# Auth Endpoints
@api_router.post("/auth/register")
async def register(input: UserRegister, request: Request):
    """Register a new user - ADMIN ONLY"""
    # Require admin to create new users
    await require_admin(request)
    
    email = input.email.lower()
    
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    password_hash = hash_password(input.password)
    
    user_doc = {
        "email": email,
        "password_hash": password_hash,
        "name": input.name,
        "role": "user",
        "created_at": datetime.now(timezone.utc),
        "auth_provider": "email"
    }
    
    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)
    
    return {
        "id": user_id,
        "email": email,
        "name": input.name,
        "role": "user"
    }

@api_router.post("/auth/login")
async def login(input: UserLogin, request: Request, response: Response):
    email = input.email.lower()
    ip = request.client.host if request.client else "unknown"
    
    identifier = await check_brute_force(ip, email)
    
    user = await db.users.find_one({"email": email})
    if not user:
        await record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(input.password, user["password_hash"]):
        await record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    await clear_failed_attempts(identifier)
    
    user_id = str(user["_id"])
    role = user.get("role", "user")
    
    access_token = create_access_token(user_id, email, role)
    refresh_token = create_refresh_token(user_id)
    
    set_auth_cookies(response, access_token, refresh_token)
    
    return {
        "id": user_id,
        "email": user["email"],
        "name": user.get("name", ""),
        "role": role
    }

@api_router.post("/auth/logout")
async def logout(response: Response):
    clear_auth_cookies(response)
    return {"message": "Logged out successfully"}

@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    return user

@api_router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")
    
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
        
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        
        user_id = str(user["_id"])
        access_token = create_access_token(user_id, user["email"], user.get("role", "user"))
        
        set_auth_cookies(response, access_token)
        
        return {"message": "Token refreshed"}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

@api_router.post("/auth/forgot-password")
async def forgot_password(input: ForgotPassword):
    email = input.email.lower()
    user = await db.users.find_one({"email": email})
    
    if user:
        token = secrets.token_urlsafe(32)
        await db.password_reset_tokens.insert_one({
            "token": token,
            "user_id": str(user["_id"]),
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
            "used": False
        })
        logger.info(f"Password reset link: /reset-password?token={token}")
    
    return {"message": "If email exists, reset link has been sent"}

@api_router.post("/auth/reset-password")
async def reset_password(input: ResetPassword):
    token_doc = await db.password_reset_tokens.find_one({"token": input.token, "used": False})
    if not token_doc:
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    
    expires_at = to_utc_datetime(token_doc["expires_at"])
    
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Token expired")
    
    password_hash = hash_password(input.new_password)
    await db.users.update_one(
        {"_id": ObjectId(token_doc["user_id"])},
        {"$set": {"password_hash": password_hash}}
    )
    
    await db.password_reset_tokens.update_one(
        {"token": input.token},
        {"$set": {"used": True}}
    )
    
    return {"message": "Password reset successfully"}

# Google OAuth Callback
# REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
@api_router.post("/auth/google/callback")
async def google_auth_callback(input: GoogleAuthCallback, response: Response):
    try:
        async with httpx.AsyncClient(timeout=15.0) as http_client:
            resp = await http_client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": input.session_id}
            )
            
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session")
            
            google_data = resp.json()
            email = google_data["email"].lower()
            
            # Check if user exists
            user = await db.users.find_one({"email": email})
            
            if user:
                user_id = str(user["_id"])
                role = user.get("role", "user")
                name = user.get("name", google_data.get("name", ""))
            else:
                # User not found - only pre-registered users can login
                raise HTTPException(status_code=403, detail="Account not found. Contact an administrator to create your account.")
            
            access_token = create_access_token(user_id, email, role)
            refresh_token = create_refresh_token(user_id)
            
            set_auth_cookies(response, access_token, refresh_token)
            
            return {
                "id": user_id,
                "email": email,
                "name": name,
                "role": role,
                "picture": google_data.get("picture", "")
            }
            
    except httpx.RequestError as e:
        logger.error(f"Google auth error: {str(e)}")
        raise HTTPException(status_code=500, detail="Authentication service error")

# Admin Endpoints
@api_router.get("/admin/users")
async def get_all_users(request: Request):
    await require_admin(request)
    users = await db.users.find({}, {"_id": 1, "email": 1, "name": 1, "role": 1, "created_at": 1, "auth_provider": 1}).to_list(1000)
    for user in users:
        user["id"] = str(user.pop("_id"))
    return users

class CreateUserInput(BaseModel):
    email: EmailStr
    name: str
    password: Optional[str] = None
    role: str = "user"
    auth_provider: str = "email"

@api_router.post("/admin/users")
async def admin_create_user(input: CreateUserInput, request: Request):
    """Admin endpoint to create users (email or Google)"""
    await require_admin(request)
    
    email = input.email.lower()
    
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_doc = {
        "email": email,
        "name": input.name,
        "role": input.role if input.role in ["user", "admin"] else "user",
        "created_at": datetime.now(timezone.utc),
        "auth_provider": input.auth_provider
    }
    
    # Only add password hash for email auth
    if input.auth_provider == "email":
        if not input.password:
            raise HTTPException(status_code=400, detail="Password required for email authentication")
        user_doc["password_hash"] = hash_password(input.password)
    
    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)
    
    return {
        "id": user_id,
        "email": email,
        "name": input.name,
        "role": user_doc["role"],
        "auth_provider": input.auth_provider
    }

@api_router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, request: Request):
    """Admin endpoint to delete users"""
    current_user = await require_admin(request)
    
    # Prevent self-deletion
    if current_user.get("id") == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    
    result = await db.users.delete_one({"_id": ObjectId(user_id)})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {"message": "User deleted"}

@api_router.put("/admin/users/{user_id}/role")
async def update_user_role(user_id: str, role: str, request: Request):
    await require_admin(request)
    if role not in ["user", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role")
    
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"role": role}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {"message": "Role updated"}

# Define Models for FiveM
class ServerCreate(BaseModel):
    server_id: str

class Server(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    server_id: str
    name: Optional[str] = None
    discord: Optional[str] = None
    license_id: Optional[str] = None
    xbl: Optional[str] = None
    players: Optional[int] = 0
    max_players: Optional[int] = 0
    ping: Optional[int] = 0
    game_type: Optional[str] = None
    status: str = "unknown"
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ServerSnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    server_id: str
    name: Optional[str] = None
    discord: Optional[str] = None
    license_id: Optional[str] = None
    xbl: Optional[str] = None
    players: int = 0
    max_players: int = 0
    ping: int = 0
    game_type: Optional[str] = None
    status: str = "unknown"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ServerResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    server_id: str
    name: Optional[str] = None
    discord: Optional[str] = None
    license_id: Optional[str] = None
    xbl: Optional[str] = None
    players: int = 0
    max_players: int = 0
    ping: int = 0
    game_type: Optional[str] = None
    status: str = "unknown"
    last_updated: str
    created_at: str

class SnapshotResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    server_id: str
    players: int
    max_players: int
    ping: int
    status: str
    timestamp: str

SERVER_FIELDS = ("name", "discord", "license_id", "xbl", "players", "max_players", "ping", "game_type")


def fivem_http_exception(err: FiveMApiError) -> HTTPException:
    return HTTPException(status_code=err.status_code, detail=err.detail)


def server_fields(data: Dict[str, Any]) -> Dict[str, Any]:
    """Pick the monitored server fields out of a :func:`fetch_server_data` result."""
    numeric_defaults = {"players": 0, "max_players": 0, "ping": 0}
    return {field: data.get(field, numeric_defaults.get(field)) for field in SERVER_FIELDS}


def build_snapshot_doc(server_id: str, data: Dict[str, Any], timestamp: datetime) -> Dict[str, Any]:
    """Build the Mongo document for a snapshot of a fetched server state."""
    snapshot = ServerSnapshot(
        server_id=server_id,
        status=data.get("status", "unknown"),
        timestamp=timestamp,
        **server_fields(data)
    )
    snapshot_doc = snapshot.model_dump()
    snapshot_doc['timestamp'] = snapshot_doc['timestamp'].isoformat()
    return snapshot_doc


async def fetch_server_data(server_id: str) -> Dict[str, Any]:
    """Fetch server data from FiveM API, reporting failures as a status instead of raising"""
    try:
        data = await fetch_server_json(server_id)
    except FiveMApiError as err:
        if err.upstream_status == 404:
            return {"status": "not_found", "error": "Server not found"}
        if err.upstream_status is not None:
            return {"status": "error", "error": f"HTTP {err.upstream_status}"}
        if err.status_code == 504:
            return {"status": "timeout", "error": "Connection timeout"}
        logger.error(f"Error fetching server {server_id}: {err.detail}")
        return {"status": "error", "error": err.detail}

    full_data = extract_full_server_data(data)

    return {
        "status": "online",
        "name": full_data.get("hostname_clean") or full_data.get("hostname", "Unknown"),
        "discord": full_data.get("discord", "N/A"),
        "license_id": full_data.get("license_id", "N/A"),
        "xbl": full_data.get("xbl", "N/A"),
        "players": full_data.get("clients", 0),
        "max_players": full_data.get("sv_maxclients", 0),
        "ping": 0,
        "game_type": full_data.get("gametype", "Unknown"),
        "full_data": full_data
    }

async def update_server_data(server_id: str):
    """Update server data and save snapshot"""
    try:
        server = await db.servers.find_one({"server_id": server_id}, {"_id": 0})
        if not server:
            return
        
        data = await fetch_server_data(server_id)
        now = datetime.now(timezone.utc)
        
        update_data = {
            "status": data.get("status", "unknown"),
            "last_updated": now.isoformat()
        }
        
        if data.get("status") == "online":
            update_data.update(server_fields(data))
        
        await db.servers.update_one({"server_id": server_id}, {"$set": update_data})
        
        await db.server_snapshots.insert_one(build_snapshot_doc(server_id, data, now))
        
        logger.info(f"Updated server {server_id}: {data.get('status')}")
        
    except Exception as e:
        logger.error(f"Error updating server {server_id}: {str(e)}")

async def update_all_servers():
    """Update all tracked servers"""
    servers = await db.servers.find({}, {"_id": 0, "server_id": 1}).to_list(1000)
    
    for server in servers:
        await update_server_data(server["server_id"])
        await asyncio.sleep(0.5)

# Background task runner
background_task_running = False

async def background_update_loop():
    """Background loop to update servers every 5 minutes"""
    global background_task_running
    background_task_running = True
    
    while True:
        try:
            await asyncio.sleep(300)
            logger.info("Running scheduled server update...")
            await update_all_servers()
        except Exception as e:
            logger.error(f"Background update error: {str(e)}")

# Admin seeding
async def seed_admin():
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@example.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        hashed = hash_password(admin_password)
        await db.users.insert_one({
            "email": admin_email,
            "password_hash": hashed,
            "name": "Admin",
            "role": "admin",
            "created_at": datetime.now(timezone.utc),
            "auth_provider": "email"
        })
        logger.info(f"Admin user created: {admin_email}")
    elif not verify_password(admin_password, existing.get("password_hash", "")):
        await db.users.update_one(
            {"email": admin_email},
            {"$set": {"password_hash": hash_password(admin_password)}}
        )
        logger.info(f"Admin password updated: {admin_email}")
    
    # Create indexes
    await db.users.create_index("email", unique=True)
    await db.password_reset_tokens.create_index("expires_at", expireAfterSeconds=0)
    await db.login_attempts.create_index("identifier")

@app.on_event("startup")
async def startup_event():
    """Start background task and seed admin on app startup"""
    await seed_admin()
    asyncio.create_task(background_update_loop())
    logger.info("Background update task started")
    
    # Write test credentials
    try:
        os.makedirs("/app/memory", exist_ok=True)
        with open("/app/memory/test_credentials.md", "w") as f:
            f.write(f"# Test Credentials\n\n")
            f.write(f"## Admin\n")
            f.write(f"- Email: {os.environ.get('ADMIN_EMAIL', 'admin@example.com')}\n")
            f.write(f"- Password: {os.environ.get('ADMIN_PASSWORD', 'admin123')}\n")
            f.write(f"- Role: admin\n\n")
            f.write(f"## Auth Endpoints\n")
            f.write(f"- POST /api/auth/register\n")
            f.write(f"- POST /api/auth/login\n")
            f.write(f"- POST /api/auth/logout\n")
            f.write(f"- GET /api/auth/me\n")
            f.write(f"- POST /api/auth/refresh\n")
            f.write(f"- POST /api/auth/google/callback\n")
    except Exception as e:
        logger.error(f"Error writing test credentials: {e}")

# API Routes (Protected - require authentication)
@api_router.get("/")
async def root():
    return {"message": "FiveM Server Monitor API - COGITATOR ONLINE"}

@api_router.post("/servers", response_model=ServerResponse)
async def add_server(input: ServerCreate, request: Request):
    """Add a server to monitor"""
    await get_current_user(request)
    
    existing = await db.servers.find_one({"server_id": input.server_id}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Server already being monitored")
    
    data = await fetch_server_data(input.server_id)
    now = datetime.now(timezone.utc)
    
    server = Server(
        server_id=input.server_id,
        status=data.get("status", "unknown"),
        last_updated=now,
        created_at=now,
        **server_fields(data)
    )
    
    server_doc = server.model_dump()
    server_doc['last_updated'] = server_doc['last_updated'].isoformat()
    server_doc['created_at'] = server_doc['created_at'].isoformat()
    
    await db.servers.insert_one(server_doc)
    
    await db.server_snapshots.insert_one(build_snapshot_doc(input.server_id, data, now))
    
    return ServerResponse(
        id=server.id,
        server_id=server.server_id,
        name=server.name,
        discord=server.discord,
        license_id=server.license_id,
        xbl=server.xbl,
        players=server.players,
        max_players=server.max_players,
        ping=server.ping,
        game_type=server.game_type,
        status=server.status,
        last_updated=server_doc['last_updated'],
        created_at=server_doc['created_at']
    )

@api_router.get("/servers", response_model=List[ServerResponse])
async def get_servers(request: Request):
    """Get all monitored servers"""
    await get_current_user(request)
    servers = await db.servers.find({}, {"_id": 0}).to_list(1000)
    return servers

@api_router.delete("/servers/{server_id}")
async def delete_server(server_id: str, request: Request):
    """Remove a server from monitoring"""
    await get_current_user(request)
    result = await db.servers.delete_one({"server_id": server_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Server not found")
    
    await db.server_snapshots.delete_many({"server_id": server_id})
    
    return {"message": "Server removed from monitoring"}

@api_router.get("/servers/{server_id}/players")
async def get_server_players(server_id: str, request: Request):
    """Get players list with identifiers for a server from FiveM API"""
    await get_current_user(request)

    try:
        raw_data = await fetch_server_json(server_id)
    except FiveMApiError as err:
        if err.upstream_status is None and err.status_code == 500:
            logger.error(f"Error fetching players for {server_id}: {err.detail}")
        raise fivem_http_exception(err)

    server_data = raw_data.get("Data", {})
    players = parse_players(server_data.get("players", []))

    return {
        "server_id": server_id,
        "server_name": server_data.get("hostname", "Unknown"),
        "total_players": len(players),
        "max_players": max_clients(server_data),
        "players": players
    }


class SearchQuery(BaseModel):
    discord: Optional[str] = None
    xbox: Optional[str] = None
    steam: Optional[str] = None
    steam_name: Optional[str] = None
    license: Optional[str] = None
    fivem: Optional[str] = None
    hwid: Optional[str] = None

@api_router.post("/search/players")
async def search_players_across_servers(query: SearchQuery, request: Request):
    """Search for a player by identifier across ALL monitored servers"""
    await get_current_user(request)

    servers = await db.servers.find({}, {"_id": 0, "server_id": 1, "name": 1, "status": 1}).to_list(1000)

    if not servers:
        return {
            "query": query.model_dump(),
            "total_servers_scanned": 0,
            "total_matches": 0,
            "results": []
        }

    query_values = query.model_dump()
    results = []
    servers_scanned = 0
    servers_with_identifiers = 0

    async with fivem_client() as http_client:
        for server in servers:
            server_id = server.get("server_id")
            if not server_id:
                continue

            try:
                raw_data = await fetch_server_json(server_id, http_client)
            except FiveMApiError as err:
                if err.upstream_status is not None:
                    servers_scanned += 1
                else:
                    logger.error(f"Error searching server {server_id}: {err.detail}")
                continue

            servers_scanned += 1
            server_data = raw_data.get("Data", {})
            server_name_clean = clean_hostname(
                server_data.get("hostname", server.get("name", "Unknown"))
            )

            has_identifiers = False

            for player in server_data.get("players", []):
                identifiers = player.get("identifiers", [])
                player_name = player.get("name", "Unknown")

                if identifiers:
                    has_identifiers = True

                player_ids = parse_player_identifiers(identifiers)
                matched_fields = match_player(query_values, player_ids, player_name)

                if matched_fields:
                    results.append({
                        "server_id": server_id,
                        "server_name": server_name_clean,
                        "player_id": player.get("id"),
                        "player_name": player_name,
                        "ping": player.get("ping", 0),
                        "matched_fields": matched_fields,
                        "identifiers": {
                            key: player_ids[key]
                            for key in ("discord", "steam", "license", "license2", "fivem", "xbl", "live")
                        }
                    })

            if has_identifiers:
                servers_with_identifiers += 1

            await asyncio.sleep(0.2)

    return {
        "query": query_values,
        "total_servers_scanned": servers_scanned,
        "servers_with_identifiers": servers_with_identifiers,
        "total_matches": len(results),
        "results": results
    }

@api_router.get("/servers/{server_id}/full")
async def get_server_full_data(server_id: str, request: Request):
    """Get FULL detailed data for a server from FiveM API"""
    await get_current_user(request)

    try:
        raw_data = await fetch_server_json(server_id)
    except FiveMApiError as err:
        if err.upstream_status is None and err.status_code == 500:
            logger.error(f"Error fetching full data for {server_id}: {err.detail}")
        raise fivem_http_exception(err)

    return {
        "server_id": server_id,
        "status": "online",
        "extracted_data": extract_full_server_data(raw_data),
        "raw_api_response": raw_data
    }

@api_router.get("/servers/{server_id}/history", response_model=List[SnapshotResponse])
async def get_server_history(server_id: str, request: Request, limit: int = 100):
    """Get historical snapshots for a server"""
    await get_current_user(request)
    
    snapshots = await db.server_snapshots.find(
        {"server_id": server_id},
        {"_id": 0}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    
    snapshots.reverse()
    
    return snapshots

@api_router.post("/servers/{server_id}/refresh")
async def refresh_server(server_id: str, request: Request):
    """Manually refresh a server's data"""
    await get_current_user(request)
    
    server = await db.servers.find_one({"server_id": server_id}, {"_id": 0})
    if not server:
        raise HTTPException(status_code=404, detail="Server not being monitored")
    
    await update_server_data(server_id)
    
    updated = await db.servers.find_one({"server_id": server_id}, {"_id": 0})
    return updated

@api_router.post("/servers/refresh-all")
async def refresh_all_servers(request: Request):
    """Manually refresh all servers"""
    await get_current_user(request)
    await update_all_servers()
    return {"message": "All servers refreshed"}

@api_router.get("/system/status")
async def system_status(request: Request):
    """Get system status"""
    await get_current_user(request)
    
    server_count = await db.servers.count_documents({})
    snapshot_count = await db.server_snapshots.count_documents({})
    
    return {
        "status": "OPERATIONAL",
        "servers_monitored": server_count,
        "total_snapshots": snapshot_count,
        "update_interval": "5 minutes",
        "background_task": background_task_running
    }

# Include the router in the main app
app.include_router(api_router)

# CORS Configuration
frontend_url = os.environ.get("FRONTEND_URL", "https://grimdark-fivem.preview.emergentagent.com")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url, "http://localhost:3000", "https://grimdark-fivem.preview.emergentagent.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
