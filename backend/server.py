from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, APIRouter, HTTPException, Query, Request, Response, Depends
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
import re
from bson import ObjectId
from bson.errors import InvalidId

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

# FiveM API base URL
FIVEM_API_BASE = "https://servers-frontend.fivem.net/api/servers/single"

# JWT Configuration
JWT_ALGORITHM = "HS256"
MIN_JWT_SECRET_LENGTH = 32
MIN_PASSWORD_LENGTH = 12

JWT_SECRET = os.environ.get("JWT_SECRET", "")
if len(JWT_SECRET) < MIN_JWT_SECRET_LENGTH:
    raise RuntimeError(
        f"JWT_SECRET must be set to a random value of at least {MIN_JWT_SECRET_LENGTH} characters"
    )

def get_jwt_secret() -> str:
    return JWT_SECRET

def parse_object_id(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid identifier")


SERVER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def validate_server_id(server_id: str) -> str:
    """FiveM server ids are short alphanumeric join codes.

    Validating them keeps caller-supplied values out of the upstream request path.
    """
    if not SERVER_ID_PATTERN.match(server_id or ""):
        raise HTTPException(status_code=400, detail="Invalid server id")
    return server_id

def validate_password_strength(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters long"
        )
    if not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        raise HTTPException(
            status_code=400,
            detail="Password must contain both letters and digits"
        )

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
        try:
            user_object_id = ObjectId(payload["sub"])
        except (InvalidId, TypeError, KeyError):
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"_id": user_object_id}, {"_id": 0, "password_hash": 0})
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
            locked_until = attempt["locked_until"]
            if isinstance(locked_until, str):
                locked_until = datetime.fromisoformat(locked_until)
            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(tzinfo=timezone.utc)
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
    
    validate_password_strength(input.password)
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
    
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=True, samesite="none", max_age=900, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=True, samesite="none", max_age=604800, path="/")
    
    return {
        "id": user_id,
        "email": user["email"],
        "name": user.get("name", ""),
        "role": role
    }

@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")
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
        
        try:
            user_object_id = ObjectId(payload["sub"])
        except (InvalidId, TypeError, KeyError):
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        
        user = await db.users.find_one({"_id": user_object_id})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        
        user_id = str(user["_id"])
        access_token = create_access_token(user_id, user["email"], user.get("role", "user"))
        
        response.set_cookie(key="access_token", value=access_token, httponly=True, secure=True, samesite="none", max_age=900, path="/")
        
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
        logger.info("Password reset token issued")
    
    return {"message": "If email exists, reset link has been sent"}

@api_router.post("/auth/reset-password")
async def reset_password(input: ResetPassword):
    validate_password_strength(input.new_password)
    
    # Consume the token atomically so it cannot be replayed
    token_doc = await db.password_reset_tokens.find_one_and_update(
        {"token": input.token, "used": False},
        {"$set": {"used": True, "used_at": datetime.now(timezone.utc)}}
    )
    if not token_doc:
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    
    expires_at = token_doc["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Token expired")
    
    password_hash = hash_password(input.new_password)
    await db.users.update_one(
        {"_id": parse_object_id(token_doc["user_id"])},
        {"$set": {"password_hash": password_hash}}
    )
    
    # Invalidate any other outstanding reset tokens for this user
    await db.password_reset_tokens.delete_many(
        {"user_id": token_doc["user_id"], "token": {"$ne": input.token}}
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
            
            response.set_cookie(key="access_token", value=access_token, httponly=True, secure=True, samesite="none", max_age=900, path="/")
            response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=True, samesite="none", max_age=604800, path="/")
            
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
        validate_password_strength(input.password)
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
    
    result = await db.users.delete_one({"_id": parse_object_id(user_id)})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {"message": "User deleted"}

@api_router.put("/admin/users/{user_id}/role")
async def update_user_role(user_id: str, role: str, request: Request):
    await require_admin(request)
    if role not in ["user", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role")
    
    result = await db.users.update_one(
        {"_id": parse_object_id(user_id)},
        {"$set": {"role": role}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {"message": "Role updated"}

# Define Models for FiveM
class ServerCreate(BaseModel):
    server_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")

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

# Helper function to extract identifiers from FiveM data
def extract_identifiers(data: Dict[str, Any]) -> Dict[str, Optional[str]]:
    """Extract Discord, License, XBL identifiers from server data"""
    identifiers = {
        "discord": None,
        "license_id": None,
        "xbl": None
    }
    
    if "Data" in data:
        server_data = data.get("Data", {})
        vars_data = server_data.get("vars", {})
        if vars_data and isinstance(vars_data, dict):
            identifiers["discord"] = vars_data.get("Discord") or vars_data.get("discord")
            
        owners = server_data.get("ownerAvatar") or server_data.get("owner")
        if isinstance(owners, list):
            for owner in owners:
                if isinstance(owner, str):
                    if owner.startswith("discord:") and not identifiers["discord"]:
                        identifiers["discord"] = owner.replace("discord:", "")
                    elif owner.startswith("license:") and not identifiers["license_id"]:
                        identifiers["license_id"] = owner.replace("license:", "")
                    elif owner.startswith("xbl:") and not identifiers["xbl"]:
                        identifiers["xbl"] = owner.replace("xbl:", "")
    
    return identifiers

def extract_full_server_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract ALL available data from FiveM API response"""
    if "Data" not in data:
        return {"status": "error", "error": "Invalid response structure"}
    
    server_data = data.get("Data", {})
    vars_data = server_data.get("vars", {})
    identifiers = extract_identifiers(data)
    
    hostname = server_data.get("hostname", "Unknown")
    clean_hostname = re.sub(r'\^[0-9]', '', hostname)
    
    all_vars = {}
    for key, value in vars_data.items():
        all_vars[key] = value
    
    return {
        "status": "online",
        "endpoint": data.get("EndPoint", ""),
        "hostname": hostname,
        "hostname_clean": clean_hostname,
        "gametype": server_data.get("gametype", "Unknown"),
        "mapname": server_data.get("mapname", "Unknown"),
        "clients": server_data.get("clients", 0),
        "sv_maxclients": server_data.get("sv_maxclients", 0) or server_data.get("svMaxclients", 0),
        "server_version": server_data.get("server", ""),
        "enhanced_host_support": server_data.get("enhancedHostSupport", False),
        "discord": identifiers["discord"] or vars_data.get("Discord", "N/A"),
        "license_id": identifiers["license_id"] or "N/A",
        "xbl": identifiers["xbl"] or "N/A",
        "project_name": vars_data.get("sv_projectName", ""),
        "project_desc": vars_data.get("sv_projectDesc", ""),
        "locale": vars_data.get("locale", ""),
        "gamename": vars_data.get("gamename", ""),
        "tags": vars_data.get("tags", ""),
        "premium": vars_data.get("premium", ""),
        "onesync_enabled": vars_data.get("onesync_enabled", "false"),
        "sv_enforceGameBuild": vars_data.get("sv_enforceGameBuild", ""),
        "sv_pureLevel": vars_data.get("sv_pureLevel", ""),
        "sv_scriptHookAllowed": vars_data.get("sv_scriptHookAllowed", "false"),
        "sv_lan": vars_data.get("sv_lan", "false"),
        "txAdmin_version": vars_data.get("txAdmin-version", ""),
        "banner_connecting": vars_data.get("banner_connecting", ""),
        "banner_detail": vars_data.get("banner_detail", ""),
        "resources": server_data.get("resources", []),
        "resources_count": len(server_data.get("resources", [])),
        "all_vars": all_vars
    }

async def fetch_server_data(server_id: str) -> Dict[str, Any]:
    """Fetch server data from FiveM API"""
    validate_server_id(server_id)
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        try:
            url = f"{FIVEM_API_BASE}/{server_id}"
            response = await http_client.get(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Referer": "https://servers.fivem.net/"
            })
            
            if response.status_code == 200:
                data = response.json()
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
            elif response.status_code == 404:
                return {"status": "not_found", "error": "Server not found"}
            else:
                return {"status": "error", "error": f"HTTP {response.status_code}"}
                
        except httpx.TimeoutException:
            return {"status": "timeout", "error": "Connection timeout"}
        except Exception as e:
            logger.error(f"Error fetching server {server_id}: {str(e)}")
            return {"status": "error", "error": str(e)}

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
            update_data.update({
                "name": data.get("name"),
                "discord": data.get("discord"),
                "license_id": data.get("license_id"),
                "xbl": data.get("xbl"),
                "players": data.get("players", 0),
                "max_players": data.get("max_players", 0),
                "ping": data.get("ping", 0),
                "game_type": data.get("game_type")
            })
        
        await db.servers.update_one({"server_id": server_id}, {"$set": update_data})
        
        snapshot = ServerSnapshot(
            server_id=server_id,
            name=data.get("name"),
            discord=data.get("discord"),
            license_id=data.get("license_id"),
            xbl=data.get("xbl"),
            players=data.get("players", 0),
            max_players=data.get("max_players", 0),
            ping=data.get("ping", 0),
            game_type=data.get("game_type"),
            status=data.get("status", "unknown"),
            timestamp=now
        )
        
        snapshot_doc = snapshot.model_dump()
        snapshot_doc['timestamp'] = snapshot_doc['timestamp'].isoformat()
        await db.server_snapshots.insert_one(snapshot_doc)
        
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
    admin_email = os.environ.get("ADMIN_EMAIL", "").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    
    if admin_email and admin_password and len(admin_password) >= MIN_PASSWORD_LENGTH:
        existing = await db.users.find_one({"email": admin_email})
        if existing is None:
            await db.users.insert_one({
                "email": admin_email,
                "password_hash": hash_password(admin_password),
                "name": "Admin",
                "role": "admin",
                "created_at": datetime.now(timezone.utc),
                "auth_provider": "email"
            })
            logger.info("Admin user created")
    else:
        logger.warning(
            "Admin seeding skipped: set ADMIN_EMAIL and an ADMIN_PASSWORD of at least "
            f"{MIN_PASSWORD_LENGTH} characters to bootstrap the first admin"
        )
    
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
        name=data.get("name"),
        discord=data.get("discord"),
        license_id=data.get("license_id"),
        xbl=data.get("xbl"),
        players=data.get("players", 0),
        max_players=data.get("max_players", 0),
        ping=data.get("ping", 0),
        game_type=data.get("game_type"),
        last_updated=now,
        created_at=now
    )
    
    server_doc = server.model_dump()
    server_doc['last_updated'] = server_doc['last_updated'].isoformat()
    server_doc['created_at'] = server_doc['created_at'].isoformat()
    
    await db.servers.insert_one(server_doc)
    
    snapshot = ServerSnapshot(
        server_id=input.server_id,
        name=data.get("name"),
        discord=data.get("discord"),
        license_id=data.get("license_id"),
        xbl=data.get("xbl"),
        players=data.get("players", 0),
        max_players=data.get("max_players", 0),
        ping=data.get("ping", 0),
        game_type=data.get("game_type"),
        status=data.get("status", "unknown"),
        timestamp=now
    )
    
    snapshot_doc = snapshot.model_dump()
    snapshot_doc['timestamp'] = snapshot_doc['timestamp'].isoformat()
    await db.server_snapshots.insert_one(snapshot_doc)
    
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
    validate_server_id(server_id)
    
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        try:
            url = f"{FIVEM_API_BASE}/{server_id}"
            response = await http_client.get(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Referer": "https://servers.fivem.net/"
            })
            
            if response.status_code == 200:
                raw_data = response.json()
                server_data = raw_data.get("Data", {})
                players_raw = server_data.get("players", [])
                
                players_parsed = []
                for player in players_raw:
                    identifiers = player.get("identifiers", [])
                    
                    parsed_ids = {
                        "discord": None,
                        "license": None,
                        "license2": None,
                        "fivem": None,
                        "live": None,
                        "xbl": None,
                        "steam": None,
                        "ip": None
                    }
                    
                    for identifier in identifiers:
                        if isinstance(identifier, str):
                            if identifier.startswith("discord:"):
                                parsed_ids["discord"] = identifier.replace("discord:", "")
                            elif identifier.startswith("license2:"):
                                parsed_ids["license2"] = identifier.replace("license2:", "")
                            elif identifier.startswith("license:"):
                                parsed_ids["license"] = identifier.replace("license:", "")
                            elif identifier.startswith("fivem:"):
                                parsed_ids["fivem"] = identifier.replace("fivem:", "")
                            elif identifier.startswith("live:"):
                                parsed_ids["live"] = identifier.replace("live:", "")
                            elif identifier.startswith("xbl:"):
                                parsed_ids["xbl"] = identifier.replace("xbl:", "")
                            elif identifier.startswith("steam:"):
                                parsed_ids["steam"] = identifier.replace("steam:", "")
                            elif identifier.startswith("ip:"):
                                parsed_ids["ip"] = identifier.replace("ip:", "")
                    
                    players_parsed.append({
                        "id": player.get("id"),
                        "name": player.get("name", "Unknown"),
                        "ping": player.get("ping", 0),
                        "endpoint": player.get("endpoint", ""),
                        "identifiers_raw": identifiers,
                        **parsed_ids
                    })
                
                players_parsed.sort(key=lambda x: x.get("id", 0))
                
                return {
                    "server_id": server_id,
                    "server_name": server_data.get("hostname", "Unknown"),
                    "total_players": len(players_parsed),
                    "max_players": server_data.get("sv_maxclients", 0) or server_data.get("svMaxclients", 0),
                    "players": players_parsed
                }
            elif response.status_code == 404:
                raise HTTPException(status_code=404, detail="Server not found on FiveM network")
            else:
                raise HTTPException(status_code=response.status_code, detail=f"FiveM API error: {response.status_code}")
                
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="Connection to FiveM API timed out")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error fetching players for {server_id}: {str(e)}")
            raise HTTPException(status_code=502, detail="Failed to fetch player data from FiveM API")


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
    
    results = []
    servers_scanned = 0
    servers_with_identifiers = 0
    
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        for server in servers:
            server_id = server.get("server_id")
            if not server_id:
                continue
                
            try:
                url = f"{FIVEM_API_BASE}/{server_id}"
                response = await http_client.get(url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                    "Referer": "https://servers.fivem.net/"
                })
                
                servers_scanned += 1
                
                if response.status_code != 200:
                    continue
                    
                raw_data = response.json()
                server_data = raw_data.get("Data", {})
                players_raw = server_data.get("players", [])
                
                server_name = server_data.get("hostname", server.get("name", "Unknown"))
                server_name_clean = re.sub(r'\^[0-9]', '', server_name)
                
                has_identifiers = False
                
                for player in players_raw:
                    identifiers = player.get("identifiers", [])
                    player_name = player.get("name", "Unknown")
                    
                    if identifiers:
                        has_identifiers = True
                    
                    player_ids = {
                        "discord": None,
                        "license": None,
                        "license2": None,
                        "fivem": None,
                        "live": None,
                        "xbl": None,
                        "steam": None,
                        "ip": None
                    }
                    
                    for identifier in identifiers:
                        if isinstance(identifier, str):
                            if identifier.startswith("discord:"):
                                player_ids["discord"] = identifier.replace("discord:", "")
                            elif identifier.startswith("license2:"):
                                player_ids["license2"] = identifier.replace("license2:", "")
                            elif identifier.startswith("license:"):
                                player_ids["license"] = identifier.replace("license:", "")
                            elif identifier.startswith("fivem:"):
                                player_ids["fivem"] = identifier.replace("fivem:", "")
                            elif identifier.startswith("live:"):
                                player_ids["live"] = identifier.replace("live:", "")
                            elif identifier.startswith("xbl:"):
                                player_ids["xbl"] = identifier.replace("xbl:", "")
                            elif identifier.startswith("steam:"):
                                player_ids["steam"] = identifier.replace("steam:", "")
                            elif identifier.startswith("ip:"):
                                player_ids["ip"] = identifier.replace("ip:", "")
                    
                    match = False
                    matched_fields = []
                    
                    if query.discord and player_ids["discord"]:
                        if query.discord.lower() in player_ids["discord"].lower():
                            match = True
                            matched_fields.append("discord")
                    
                    if query.xbox and (player_ids["xbl"] or player_ids["live"]):
                        xbox_val = player_ids["xbl"] or player_ids["live"]
                        if query.xbox.lower() in xbox_val.lower():
                            match = True
                            matched_fields.append("xbox/live")
                    
                    if query.steam and player_ids["steam"]:
                        if query.steam.lower() in player_ids["steam"].lower():
                            match = True
                            matched_fields.append("steam")
                    
                    # Steam name search
                    if query.steam_name and player_name:
                        if query.steam_name.lower() in player_name.lower():
                            match = True
                            matched_fields.append("steam_name")
                    
                    if query.license and (player_ids["license"] or player_ids["license2"]):
                        license_val = player_ids["license"] or player_ids["license2"]
                        if query.license.lower() in license_val.lower():
                            match = True
                            matched_fields.append("license")
                    
                    if query.fivem and player_ids["fivem"]:
                        if query.fivem.lower() in player_ids["fivem"].lower():
                            match = True
                            matched_fields.append("fivem")
                    
                    if query.hwid and player_ids["license2"]:
                        if query.hwid.lower() in player_ids["license2"].lower():
                            match = True
                            matched_fields.append("hwid/license2")
                    
                    if match:
                        results.append({
                            "server_id": server_id,
                            "server_name": server_name_clean,
                            "player_id": player.get("id"),
                            "player_name": player_name,
                            "ping": player.get("ping", 0),
                            "matched_fields": matched_fields,
                            "identifiers": {
                                "discord": player_ids["discord"],
                                "steam": player_ids["steam"],
                                "license": player_ids["license"],
                                "license2": player_ids["license2"],
                                "fivem": player_ids["fivem"],
                                "xbl": player_ids["xbl"],
                                "live": player_ids["live"]
                            }
                        })
                
                if has_identifiers:
                    servers_with_identifiers += 1
                    
            except Exception as e:
                logger.error(f"Error searching server {server_id}: {str(e)}")
                continue
            
            await asyncio.sleep(0.2)
    
    return {
        "query": query.model_dump(),
        "total_servers_scanned": servers_scanned,
        "servers_with_identifiers": servers_with_identifiers,
        "total_matches": len(results),
        "results": results
    }

@api_router.get("/servers/{server_id}/full")
async def get_server_full_data(server_id: str, request: Request):
    """Get FULL detailed data for a server from FiveM API"""
    await get_current_user(request)
    validate_server_id(server_id)
    
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        try:
            url = f"{FIVEM_API_BASE}/{server_id}"
            response = await http_client.get(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Referer": "https://servers.fivem.net/"
            })
            
            if response.status_code == 200:
                raw_data = response.json()
                full_data = extract_full_server_data(raw_data)
                
                return {
                    "server_id": server_id,
                    "status": "online",
                    "extracted_data": full_data,
                    "raw_api_response": raw_data
                }
            elif response.status_code == 404:
                raise HTTPException(status_code=404, detail="Server not found on FiveM network")
            else:
                raise HTTPException(status_code=response.status_code, detail=f"FiveM API error: {response.status_code}")
                
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="Connection to FiveM API timed out")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error fetching full data for {server_id}: {str(e)}")
            raise HTTPException(status_code=502, detail="Failed to fetch server data from FiveM API")

@api_router.get("/servers/{server_id}/history", response_model=List[SnapshotResponse])
async def get_server_history(server_id: str, request: Request, limit: int = Query(100, ge=1, le=1000)):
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
# Origins come from the environment only: credentialed requests must never be
# allowed from an origin that is not explicitly configured for the deployment.
allowed_origins = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "").split(",")
    if origin.strip() and origin.strip() != "*"
]
frontend_url = os.environ.get("FRONTEND_URL", "").strip()
if frontend_url and frontend_url not in allowed_origins:
    allowed_origins.append(frontend_url)
if not allowed_origins:
    logger.warning("No CORS origins configured: set CORS_ORIGINS or FRONTEND_URL")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
