# FiveM Server Monitor - PRD

## Original Problem Statement
Crea un applicazione che di basi su i dati raccolti su questa pagina:
https://servers-frontend.fivem.net/api/servers/single/

Dividendo in colonne diverse i seguenti identifier:
- Name, Discord, License, XBL

Facendo selezionare all'utente che server verificare inserendo da sè il codice identificativo del server.
Fai oltretutto che i dati vengano salvati su tabelle e raccolti in automatico ogni 5 minuti.
Usare come base lo stile retro di WarHammer 40k.

**Update**: Mostra in una pagina tutti i dati visibili dall'API FiveM.

## User Choices
- Accesso pubblico senza autenticazione
- Visualizzare anche: players online, max players, ping, game type
- Storico completo con grafici temporali (trend giocatori)
- Salvare e monitorare più server contemporaneamente
- Stile Warhammer 40k retro confermato

## Architecture

### Backend (FastAPI + MongoDB)
- **server.py**: Main API with endpoints for server management
- **Collections**: 
  - `servers` - Tracked servers with current data
  - `server_snapshots` - Historical data points

### Frontend (React + Recharts)
- **App.js**: Main dashboard + Server Detail Modal
- **Warhammer 40k Theme**: CRT amber terminal style, scanlines, VT323 font

### External API
- FiveM API: `https://servers-frontend.fivem.net/api/servers/single/{server_id}`

## What's Been Implemented ✓
**Date: 2026-04-09**

1. **Backend API Endpoints**:
   - POST /api/servers - Add server to monitor
   - GET /api/servers - List all servers
   - DELETE /api/servers/{server_id} - Remove server
   - GET /api/servers/{server_id}/history - Get historical snapshots
   - GET /api/servers/{server_id}/full - **NEW** Full server data with all API fields
   - POST /api/servers/{server_id}/refresh - Manual refresh single server
   - POST /api/servers/refresh-all - Manual refresh all servers
   - GET /api/system/status - System status

2. **Frontend Features**:
   - Terminal-style header with ASCII art
   - Server add form (command prompt style)
   - Server table with columns (Name, Discord, License, XBL, Population, Max, Protocol, Status, Actions)
   - **NEW** Server Detail Modal with ALL API data:
     - Basic Information (hostname, gametype, map, locale, server version)
     - Identifiers (Discord, License, XBL)
     - Project Information (name, description, tags, premium)
     - Technical Settings (onesync, game build, pure level, etc.)
     - Banner Images with preview
     - Resources list (scripts running)
     - All Server Variables
     - Raw API JSON view with copy button
   - Line chart for population trends (Recharts)
   - Auto-refresh countdown (5 minutes)
   - Toast notifications

3. **Background Tasks**:
   - Auto-update every 5 minutes
   - Snapshot creation for historical data

4. **Warhammer 40k Design**:
   - Amber (#FFB000) on black CRT style
   - Scanlines overlay
   - VT323 terminal font
   - Text glow effects
   - Brutalist UI (no rounded corners)

## Prioritized Backlog

### P0 (Critical) - None remaining

### P1 (High Priority)
- Add search/filter for servers by name
- Export data to CSV
- Add players list view in detail modal

### P2 (Medium Priority)
- Dark/light theme toggle
- Player count alerts (notify when population drops/rises)

### P3 (Low Priority)
- Multi-language support
- Keyboard shortcuts

## Next Tasks
1. Test with more real FiveM server IDs from servers.fivem.net
2. Add players list in detail modal
3. Consider data export functionality
