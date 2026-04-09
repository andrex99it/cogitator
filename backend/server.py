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
        
        # ownerProfile is a URL string, not a dict - skip it
        # Check vars for Discord info
        vars_data = server_data.get("vars", {})
        if vars_data and isinstance(vars_data, dict):
            # Discord from vars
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
    
    return identifiers

def extract_full_server_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract ALL available data from FiveM API response"""
    if "Data" not in data:
        return {"status": "error", "error": "Invalid response structure"}
    
    server_data = data.get("Data", {})
    vars_data = server_data.get("vars", {})
    identifiers = extract_identifiers(data)
    
    # Clean hostname from color codes (^1, ^2, etc.)
    import re
    hostname = server_data.get("hostname", "Unknown")
    clean_hostname = re.sub(r'\^[0-9]', '', hostname)
    
    # Extract all vars as a flat dict
    all_vars = {}
    for key, value in vars_data.items():
        all_vars[key] = value
    
    return {
        "status": "online",
        "endpoint": data.get("EndPoint", ""),
        
        # Basic Info
        "hostname": hostname,
        "hostname_clean": clean_hostname,
        "gametype": server_data.get("gametype", "Unknown"),
        "mapname": server_data.get("mapname", "Unknown"),
        
        # Players
        "clients": server_data.get("clients", 0),
        "sv_maxclients": server_data.get("sv_maxclients", 0) or server_data.get("svMaxclients", 0),
        
        # Server Info
        "server_version": server_data.get("server", ""),
        "enhanced_host_support": server_data.get("enhancedHostSupport", False),
        
        # Identifiers
        "discord": identifiers["discord"] or vars_data.get("Discord", "N/A"),
        "license_id": identifiers["license_id"] or "N/A",
        "xbl": identifiers["xbl"] or "N/A",
        
        # Project Info from vars
        "project_name": vars_data.get("sv_projectName", ""),
        "project_desc": vars_data.get("sv_projectDesc", ""),
        "locale": vars_data.get("locale", ""),
        "gamename": vars_data.get("gamename", ""),
        "tags": vars_data.get("tags", ""),
        "premium": vars_data.get("premium", ""),
        
        # Technical vars
        "onesync_enabled": vars_data.get("onesync_enabled", "false"),
        "sv_enforceGameBuild": vars_data.get("sv_enforceGameBuild", ""),
        "sv_pureLevel": vars_data.get("sv_pureLevel", ""),
        "sv_scriptHookAllowed": vars_data.get("sv_scriptHookAllowed", "false"),
        "sv_lan": vars_data.get("sv_lan", "false"),
        "txAdmin_version": vars_data.get("txAdmin-version", ""),
        
        # Banners
        "banner_connecting": vars_data.get("banner_connecting", ""),
        "banner_detail": vars_data.get("banner_detail", ""),
        
        # Resources (scripts running)
        "resources": server_data.get("resources", []),
        "resources_count": len(server_data.get("resources", [])),
        
        # All vars for reference
        "all_vars": all_vars
    }

async def fetch_server_data(server_id: str) -> Dict[str, Any]:
    """Fetch server data from FiveM API"""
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
                
                # Return simplified version for list view
                return {
                    "status": "online",
                    "name": full_data.get("hostname_clean") or full_data.get("hostname", "Unknown"),
                    "discord": full_data.get("discord", "N/A"),
                    "license_id": full_data.get("license_id", "N/A"),
                    "xbl": full_data.get("xbl", "N/A"),
                    "players": full_data.get("clients", 0),
                    "max_players": full_data.get("sv_maxclients", 0),
                    "ping": 0,  # Not available in this API
                    "game_type": full_data.get("gametype", "Unknown"),
                    "full_data": full_data  # Include full data for detail view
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

@api_router.get("/servers/{server_id}/players")
async def get_server_players(server_id: str):
    """Get players list with identifiers for a server from FiveM API"""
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
                
                # Parse players and extract identifiers
                players_parsed = []
                for player in players_raw:
                    identifiers = player.get("identifiers", [])
                    
                    # Parse identifiers into separate fields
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
                
                # Sort by player ID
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
            raise HTTPException(status_code=500, detail=str(e))


class SearchQuery(BaseModel):
    discord: Optional[str] = None
    xbox: Optional[str] = None
    steam: Optional[str] = None
    license: Optional[str] = None
    fivem: Optional[str] = None
    hwid: Optional[str] = None

@api_router.post("/search/players")
async def search_players_across_servers(query: SearchQuery):
    """Search for a player by identifier across ALL monitored servers"""
    # Get all monitored servers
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
                
                # Clean server name
                import re
                server_name = server_data.get("hostname", server.get("name", "Unknown"))
                server_name_clean = re.sub(r'\^[0-9]', '', server_name)
                
                # Check if server has identifiers exposed
                has_identifiers = False
                
                for player in players_raw:
                    identifiers = player.get("identifiers", [])
                    
                    if identifiers:
                        has_identifiers = True
                    
                    # Parse identifiers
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
                    
                    # Check if player matches any search criteria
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
                    
                    if query.license and (player_ids["license"] or player_ids["license2"]):
                        license_val = player_ids["license"] or player_ids["license2"]
                        if query.license.lower() in license_val.lower():
                            match = True
                            matched_fields.append("license")
                    
                    if query.fivem and player_ids["fivem"]:
                        if query.fivem.lower() in player_ids["fivem"].lower():
                            match = True
                            matched_fields.append("fivem")
                    
                    # HWID is typically stored in license2 in FiveM
                    if query.hwid and player_ids["license2"]:
                        if query.hwid.lower() in player_ids["license2"].lower():
                            match = True
                            matched_fields.append("hwid/license2")
                    
                    if match:
                        results.append({
                            "server_id": server_id,
                            "server_name": server_name_clean,
                            "player_id": player.get("id"),
                            "player_name": player.get("name", "Unknown"),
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
            
            # Small delay between requests
            await asyncio.sleep(0.2)
    
    return {
        "query": query.model_dump(),
        "total_servers_scanned": servers_scanned,
        "servers_with_identifiers": servers_with_identifiers,
        "total_matches": len(results),
        "results": results
    }

@api_router.get("/servers/{server_id}/full")
async def get_server_full_data(server_id: str):
    """Get FULL detailed data for a server from FiveM API"""
    # Fetch fresh data from FiveM API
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
            raise HTTPException(status_code=500, detail=str(e))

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
