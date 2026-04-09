from fastapi import FastAPI, APIRouter, HTTPException, BackgroundTasks
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import httpx
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# FiveM API base URL
FIVEM_API_BASE = "https://servers-frontend.fivem.net/api/servers/single"

# Define Models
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

# Helper function to extract identifiers from FiveM data
def extract_identifiers(data: Dict[str, Any]) -> Dict[str, Optional[str]]:
    """Extract Discord, License, XBL identifiers from server data"""
    identifiers = {
        "discord": None,
        "license_id": None,
        "xbl": None
    }
    
    # Check in ownerProfile or vars
    if "Data" in data:
        server_data = data.get("Data", {})
        
        # Get owner identifiers if available
        owner_profile = server_data.get("ownerProfile", {})
        if owner_profile:
            identifiers["discord"] = owner_profile.get("discord")
            identifiers["license_id"] = owner_profile.get("license")
            identifiers["xbl"] = owner_profile.get("xbl")
        
        # Check vars for additional info
        vars_data = server_data.get("vars", {})
        if vars_data:
            # Discord from vars
            if not identifiers["discord"]:
                identifiers["discord"] = vars_data.get("Discord") or vars_data.get("discord")
            
            # Try to get identifiers from owner array if available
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

async def fetch_server_data(server_id: str) -> Dict[str, Any]:
    """Fetch server data from FiveM API"""
    async with httpx.AsyncClient(timeout=15.0) as http_client:
        try:
            url = f"{FIVEM_API_BASE}/{server_id}"
            response = await http_client.get(url, headers={
                "User-Agent": "FiveM-Monitor/1.0"
            })
            
            if response.status_code == 200:
                data = response.json()
                server_data = data.get("Data", {})
                identifiers = extract_identifiers(data)
                
                # Extract variables
                vars_data = server_data.get("vars", {})
                
                return {
                    "status": "online",
                    "name": server_data.get("hostname") or server_data.get("name", "Unknown"),
                    "discord": identifiers["discord"] or vars_data.get("Discord", "N/A"),
                    "license_id": identifiers["license_id"] or "N/A",
                    "xbl": identifiers["xbl"] or "N/A",
                    "players": server_data.get("clients", 0) or 0,
                    "max_players": server_data.get("sv_maxclients", 0) or server_data.get("maxClients", 0) or 0,
                    "ping": server_data.get("ping", 0) or 0,
                    "game_type": server_data.get("gametype") or vars_data.get("gametype", "Unknown")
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
        # Find the server
        server = await db.servers.find_one({"server_id": server_id}, {"_id": 0})
        if not server:
            return
        
        # Fetch fresh data
        data = await fetch_server_data(server_id)
        
        now = datetime.now(timezone.utc)
        
        # Update server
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
        
        await db.servers.update_one(
            {"server_id": server_id},
            {"$set": update_data}
        )
        
        # Save snapshot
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
        await asyncio.sleep(0.5)  # Small delay between requests

# Background task runner
background_task_running = False

async def background_update_loop():
    """Background loop to update servers every 5 minutes"""
    global background_task_running
    background_task_running = True
    
    while True:
        try:
            await asyncio.sleep(300)  # 5 minutes
            logger.info("Running scheduled server update...")
            await update_all_servers()
        except Exception as e:
            logger.error(f"Background update error: {str(e)}")

@app.on_event("startup")
async def startup_event():
    """Start background task on app startup"""
    asyncio.create_task(background_update_loop())
    logger.info("Background update task started")

# API Routes
@api_router.get("/")
async def root():
    return {"message": "FiveM Server Monitor API - COGITATOR ONLINE"}

@api_router.post("/servers", response_model=ServerResponse)
async def add_server(input: ServerCreate):
    """Add a server to monitor"""
    # Check if already exists
    existing = await db.servers.find_one({"server_id": input.server_id}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Server already being monitored")
    
    # Fetch initial data
    data = await fetch_server_data(input.server_id)
    
    # Allow adding server even if not found - it might come online later
    # Only reject if there's a critical error (not 404)
    
    now = datetime.now(timezone.utc)
    
    # Create server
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
    
    # Create initial snapshot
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
async def get_servers():
    """Get all monitored servers"""
    servers = await db.servers.find({}, {"_id": 0}).to_list(1000)
    return servers

@api_router.delete("/servers/{server_id}")
async def delete_server(server_id: str):
    """Remove a server from monitoring"""
    result = await db.servers.delete_one({"server_id": server_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Server not found")
    
    # Also delete snapshots
    await db.server_snapshots.delete_many({"server_id": server_id})
    
    return {"message": "Server removed from monitoring"}

@api_router.get("/servers/{server_id}/history", response_model=List[SnapshotResponse])
async def get_server_history(server_id: str, limit: int = 100):
    """Get historical snapshots for a server"""
    snapshots = await db.server_snapshots.find(
        {"server_id": server_id},
        {"_id": 0}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    
    # Reverse to get chronological order
    snapshots.reverse()
    
    return snapshots

@api_router.post("/servers/{server_id}/refresh")
async def refresh_server(server_id: str):
    """Manually refresh a server's data"""
    server = await db.servers.find_one({"server_id": server_id}, {"_id": 0})
    if not server:
        raise HTTPException(status_code=404, detail="Server not being monitored")
    
    await update_server_data(server_id)
    
    # Return updated server
    updated = await db.servers.find_one({"server_id": server_id}, {"_id": 0})
    return updated

@api_router.post("/servers/refresh-all")
async def refresh_all_servers():
    """Manually refresh all servers"""
    await update_all_servers()
    return {"message": "All servers refreshed"}

@api_router.get("/system/status")
async def system_status():
    """Get system status"""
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

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
