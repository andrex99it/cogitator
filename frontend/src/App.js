import { useState, useEffect, useCallback } from "react";
import "@/App.css";
import axios from "axios";
import { 
  Terminal, Skull, Activity, Wifi, Database, Trash2, RefreshCw, Plus, Users, Server, Clock,
  Eye, X, Code, Globe, MapPin, Shield, Cpu, Tag, Image, List, ChevronDown, ChevronUp, Copy, Check,
  UserCircle, Hash, Signal, Search, Gamepad2, Key, Monitor, Fingerprint
} from "lucide-react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { Toaster, toast } from "sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// ASCII Art Logo
const AsciiLogo = () => (
  <pre className="ascii-art hidden sm:block">
{`    _____ _____  __  __  ______          __ 
   / ____|_   _|/ _|/ _||  ____|        / _|
  | |      | | | |_| |_ | |__   _ __ | |_ 
  | |      | | |  _|  _||  __| | '_ \\|  _|
  | |____ _| |_| | | |  | |____| | | | |  
   \\_____|_____|_| |_|  |______|_| |_|_|  `}
  </pre>
);

// Header Component
const Header = ({ systemStatus, lastRefresh, onOpenSearch }) => {
  const [time, setTime] = useState(new Date());

  useEffect(() => {
    const timer = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <header className="terminal-header">
      <div className="max-w-[1600px] mx-auto">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
          <div className="flex items-center gap-4">
            <AsciiLogo />
            <div className="sm:hidden">
              <Skull className="w-8 h-8 text-[#FFB000]" />
            </div>
            <div>
              <h1 className="text-2xl sm:text-4xl text-glow-strong font-terminal">COGITATOR TERMINAL</h1>
              <p className="text-xs sm:text-sm text-[#A37000] tracking-[0.2em] uppercase">
                v.40.000 // FIVEM UPLINK SECURE
              </p>
            </div>
          </div>
          <div className="flex flex-col items-end gap-1">
            <div className="flex items-center gap-2">
              <button
                onClick={onOpenSearch}
                className="wh40k-button flex items-center gap-2 text-xs"
                data-testid="open-search-btn"
              >
                <Search className="w-4 h-4" />
                CERCA PLAYER
              </button>
            </div>
            <div className="flex items-center gap-2 text-xs text-[#A37000] mt-2">
              <Terminal className="w-4 h-4" />
              <span className="font-code">{time.toLocaleTimeString()}</span>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className={systemStatus?.status === "OPERATIONAL" ? "status-online" : "status-offline"}>
                {systemStatus?.status || "INITIALIZING"}
              </span>
              <span className="cursor-blink text-[#FFB000]">█</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
};

// Server Add Form
const ServerAddForm = ({ onAddServer, isLoading }) => {
  const [serverId, setServerId] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (serverId.trim()) {
      onAddServer(serverId.trim());
      setServerId("");
    }
  };

  return (
    <div className="wh40k-card">
      <div className="flex items-center gap-2 mb-4">
        <Plus className="w-5 h-5 text-[#FFB000]" />
        <h3 className="text-lg font-terminal text-glow uppercase">ADD SERVER TO MONITOR</h3>
      </div>
      <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-4">
        <div className="flex-1">
          <label className="form-label mb-1 block">&gt; INPUT SERVER ID:</label>
          <input
            type="text"
            value={serverId}
            onChange={(e) => setServerId(e.target.value)}
            placeholder="e.g., p4dray, 5dg4mr, lpke45"
            className="wh40k-input w-full"
            data-testid="add-server-input"
            disabled={isLoading}
          />
        </div>
        <button
          type="submit"
          className="wh40k-button flex items-center justify-center gap-2 self-end"
          disabled={isLoading || !serverId.trim()}
          data-testid="execute-button"
        >
          {isLoading ? (
            <>
              <RefreshCw className="w-4 h-4 animate-spin" />
              PROCESSING...
            </>
          ) : (
            <>
              <Terminal className="w-4 h-4" />
              EXECUTE
            </>
          )}
        </button>
      </form>
    </div>
  );
};

// Copy Button Component
const CopyButton = ({ text }) => {
  const [copied, setCopied] = useState(false);
  
  const handleCopy = () => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
  
  return (
    <button onClick={handleCopy} className="p-1 hover:bg-[#FFB000]/20 transition-colors">
      {copied ? <Check className="w-3 h-3 text-[#39FF14]" /> : <Copy className="w-3 h-3 text-[#A37000]" />}
    </button>
  );
};

// Player Search Modal (NEW)
const PlayerSearchModal = ({ onClose }) => {
  const [searchParams, setSearchParams] = useState({
    discord: "",
    xbox: "",
    steam: "",
    license: "",
    fivem: "",
    hwid: ""
  });
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState(null);

  const handleSearch = async () => {
    // Check if at least one field is filled
    const hasQuery = Object.values(searchParams).some(v => v.trim() !== "");
    if (!hasQuery) {
      toast.error("Inserisci almeno un identificatore da cercare");
      return;
    }

    setSearching(true);
    setResults(null);

    try {
      const response = await axios.post(`${API}/search/players`, searchParams);
      setResults(response.data);
      
      if (response.data.total_matches === 0) {
        toast.info(`Nessun risultato trovato su ${response.data.total_servers_scanned} server`);
      } else {
        toast.success(`Trovati ${response.data.total_matches} risultati!`);
      }
    } catch (error) {
      toast.error("Errore durante la ricerca");
      console.error(error);
    } finally {
      setSearching(false);
    }
  };

  const clearSearch = () => {
    setSearchParams({
      discord: "",
      xbox: "",
      steam: "",
      license: "",
      fivem: "",
      hwid: ""
    });
    setResults(null);
  };

  const SearchField = ({ icon: Icon, label, field, placeholder }) => (
    <div className="flex items-center gap-3 bg-[#050505] border border-[rgba(255,176,0,0.3)] p-3">
      <Icon className="w-5 h-5 text-[#FFB000] flex-shrink-0" />
      <input
        type="text"
        value={searchParams[field]}
        onChange={(e) => setSearchParams(prev => ({ ...prev, [field]: e.target.value }))}
        placeholder={placeholder}
        className="bg-transparent border-none outline-none text-[#FFB000] w-full placeholder-[#4A3300]"
        data-testid={`search-${field}-input`}
      />
    </div>
  );

  return (
    <div className="fixed inset-0 bg-black/95 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-4xl mx-auto">
          {/* Header */}
          <div className="wh40k-card mb-6">
            <div className="flex justify-between items-center">
              <div className="flex items-center gap-3">
                <Search className="w-8 h-8 text-[#FFB000]" />
                <div>
                  <h2 className="text-2xl font-terminal text-glow uppercase">RICERCA PLAYER</h2>
                  <p className="text-xs text-[#A37000]">Cerca un giocatore su tutti i server monitorati</p>
                </div>
              </div>
              <button onClick={onClose} className="wh40k-button p-2" data-testid="close-search-modal">
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Search Form */}
          <div className="wh40k-card mb-6">
            <h3 className="text-lg font-terminal text-glow uppercase mb-4 flex items-center gap-2">
              <Fingerprint className="w-5 h-5" />
              INSERISCI IDENTIFICATORI
            </h3>
            
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <SearchField 
                icon={Hash} 
                label="Discord" 
                field="discord" 
                placeholder="Inserisci l'ID Discord" 
              />
              <SearchField 
                icon={Gamepad2} 
                label="Xbox" 
                field="xbox" 
                placeholder="Inserisci il valore Xbox/Live" 
              />
              <SearchField 
                icon={Monitor} 
                label="Steam" 
                field="steam" 
                placeholder="Inserisci lo Steam Hex" 
              />
              <SearchField 
                icon={Key} 
                label="License" 
                field="license" 
                placeholder="Inserisci la License" 
              />
              <SearchField 
                icon={UserCircle} 
                label="FiveM" 
                field="fivem" 
                placeholder="Inserisci l'ID FiveM" 
              />
              <SearchField 
                icon={Cpu} 
                label="HWID" 
                field="hwid" 
                placeholder="Inserisci l'HWID" 
              />
            </div>

            <div className="flex gap-4 mt-6">
              <button
                onClick={handleSearch}
                disabled={searching}
                className="wh40k-button flex-1 flex items-center justify-center gap-2 py-3"
                data-testid="search-execute-btn"
              >
                {searching ? (
                  <>
                    <RefreshCw className="w-5 h-5 animate-spin" />
                    SCANSIONE IN CORSO...
                  </>
                ) : (
                  <>
                    <Search className="w-5 h-5" />
                    CERCA
                  </>
                )}
              </button>
              <button
                onClick={clearSearch}
                className="wh40k-button-danger flex items-center justify-center gap-2 px-6"
                data-testid="search-clear-btn"
              >
                <Trash2 className="w-5 h-5" />
                RESET
              </button>
            </div>
          </div>

          {/* Results */}
          {results && (
            <div className="wh40k-card">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-terminal text-glow uppercase flex items-center gap-2">
                  <Database className="w-5 h-5" />
                  RISULTATI RICERCA
                </h3>
                <div className="flex gap-4 text-xs text-[#A37000]">
                  <span>Server Scansionati: <span className="text-[#FFB000]">{results.total_servers_scanned}</span></span>
                  <span>Con Identifiers: <span className="text-[#FFB000]">{results.servers_with_identifiers}</span></span>
                  <span>Trovati: <span className="text-[#39FF14]">{results.total_matches}</span></span>
                </div>
              </div>

              {results.total_matches === 0 ? (
                <div className="empty-state py-8">
                  <Search className="w-12 h-12 mx-auto mb-4 text-[#4A3300]" />
                  <p className="text-[#A37000]">NESSUN RISULTATO TROVATO</p>
                  <p className="text-xs text-[#4A3300] mt-2">
                    Il giocatore potrebbe non essere online o il server potrebbe avere gli identificatori nascosti
                  </p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="wh40k-table w-full" data-testid="search-results-table">
                    <thead>
                      <tr>
                        <th>SERVER</th>
                        <th>PLAYER NAME</th>
                        <th>ID</th>
                        <th>PING</th>
                        <th>MATCH</th>
                        <th>DISCORD</th>
                        <th>STEAM</th>
                        <th>LICENSE</th>
                        <th>XBL/LIVE</th>
                        <th>FIVEM</th>
                      </tr>
                    </thead>
                    <tbody>
                      {results.results.map((result, idx) => (
                        <tr key={idx} data-testid={`search-result-row-${idx}`}>
                          <td className="max-w-[150px]">
                            <div className="truncate text-[#FFB000]" title={result.server_name}>
                              {result.server_name}
                            </div>
                            <div className="text-xs text-[#4A3300]">{result.server_id}</div>
                          </td>
                          <td className="text-glow font-terminal">{result.player_name}</td>
                          <td className="text-[#A37000] font-code">{result.player_id}</td>
                          <td className={
                            result.ping < 80 ? 'status-online' : 
                            result.ping < 150 ? 'status-warning' : 'status-offline'
                          }>
                            {result.ping}ms
                          </td>
                          <td>
                            <div className="flex flex-wrap gap-1">
                              {result.matched_fields.map((field, i) => (
                                <span key={i} className="bg-[#39FF14]/20 text-[#39FF14] text-xs px-1">
                                  {field}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td className="text-xs font-code">
                            {result.identifiers.discord ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]" title={result.identifiers.discord}>
                                  {result.identifiers.discord}
                                </span>
                                <CopyButton text={result.identifiers.discord} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {result.identifiers.steam ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]" title={result.identifiers.steam}>
                                  {result.identifiers.steam}
                                </span>
                                <CopyButton text={result.identifiers.steam} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {(result.identifiers.license || result.identifiers.license2) ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]" title={result.identifiers.license || result.identifiers.license2}>
                                  {result.identifiers.license || result.identifiers.license2}
                                </span>
                                <CopyButton text={result.identifiers.license || result.identifiers.license2} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {(result.identifiers.xbl || result.identifiers.live) ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]" title={result.identifiers.xbl || result.identifiers.live}>
                                  {result.identifiers.xbl || result.identifiers.live}
                                </span>
                                <CopyButton text={result.identifiers.xbl || result.identifiers.live} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {result.identifiers.fivem ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]" title={result.identifiers.fivem}>
                                  {result.identifiers.fivem}
                                </span>
                                <CopyButton text={result.identifiers.fivem} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {results.servers_with_identifiers === 0 && results.total_servers_scanned > 0 && (
                <div className="mt-4 p-3 bg-[#050505] border border-[#A37000]">
                  <div className="flex items-start gap-3">
                    <Shield className="w-5 h-5 text-[#A37000] flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-sm text-[#FFB000]">NOTA: IDENTIFICATORI PROTETTI</p>
                      <p className="text-xs text-[#A37000] mt-1">
                        Nessuno dei server scansionati espone gli identificatori dei giocatori. 
                        Questa è una misura di sicurezza standard su FiveM.
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// Players List Modal
const PlayersListModal = ({ serverId, onClose }) => {
  const [playersData, setPlayersData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [sortBy, setSortBy] = useState("id");
  const [sortOrder, setSortOrder] = useState("asc");

  useEffect(() => {
    const fetchPlayers = async () => {
      try {
        setLoading(true);
        const response = await axios.get(`${API}/servers/${serverId}/players`);
        setPlayersData(response.data);
      } catch (err) {
        setError(err.response?.data?.detail || "Failed to fetch players data");
      } finally {
        setLoading(false);
      }
    };
    fetchPlayers();
  }, [serverId]);

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder(sortOrder === "asc" ? "desc" : "asc");
    } else {
      setSortBy(field);
      setSortOrder("asc");
    }
  };

  const filteredAndSortedPlayers = () => {
    if (!playersData?.players) return [];
    
    let filtered = playersData.players.filter(player => 
      player.name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      player.discord?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      player.license?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      player.fivem?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      player.steam?.toLowerCase().includes(searchTerm.toLowerCase())
    );

    return filtered.sort((a, b) => {
      let aVal = a[sortBy] || "";
      let bVal = b[sortBy] || "";
      
      if (typeof aVal === "number" && typeof bVal === "number") {
        return sortOrder === "asc" ? aVal - bVal : bVal - aVal;
      }
      
      aVal = String(aVal).toLowerCase();
      bVal = String(bVal).toLowerCase();
      
      if (sortOrder === "asc") {
        return aVal.localeCompare(bVal);
      }
      return bVal.localeCompare(aVal);
    });
  };

  if (loading) {
    return (
      <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center">
        <div className="wh40k-card w-full max-w-md text-center">
          <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
          <p className="mt-4 text-[#A37000]">SCANNING PLAYER MANIFESTS...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4">
        <div className="wh40k-card w-full max-w-md">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg font-terminal text-[#D32F2F]">UPLINK ERROR</h3>
            <button onClick={onClose} className="p-1 hover:bg-[#D32F2F]/20">
              <X className="w-5 h-5 text-[#D32F2F]" />
            </button>
          </div>
          <p className="text-[#A37000]">{error}</p>
        </div>
      </div>
    );
  }

  const players = filteredAndSortedPlayers();
  const hasIdentifiers = players.some(p => 
    p.discord || p.license || p.fivem || p.live || p.xbl || p.steam
  );

  return (
    <div className="fixed inset-0 bg-black/95 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-[1800px] mx-auto">
          {/* Header */}
          <div className="wh40k-card mb-4">
            <div className="flex justify-between items-start flex-wrap gap-4">
              <div>
                <div className="flex items-center gap-3">
                  <Users className="w-8 h-8 text-[#FFB000]" />
                  <h2 className="text-2xl font-terminal text-glow uppercase">PLAYER MANIFEST</h2>
                </div>
                <p className="text-xs text-[#A37000] mt-1">SERVER: {serverId}</p>
              </div>
              <button onClick={onClose} className="wh40k-button p-2" data-testid="close-players-modal">
                <X className="w-5 h-5" />
              </button>
            </div>
            
            {/* Stats */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-4">
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Users className="w-6 h-6 mx-auto text-[#39FF14]" />
                <div className="text-2xl font-terminal text-[#39FF14] mt-1">{playersData?.total_players || 0}</div>
                <div className="text-xs text-[#A37000]">CONNECTED</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Users className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-2xl font-terminal text-[#FFB000] mt-1">{playersData?.max_players || 0}</div>
                <div className="text-xs text-[#A37000]">MAX CAPACITY</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Shield className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-lg font-terminal text-[#FFB000] mt-1">{hasIdentifiers ? "EXPOSED" : "HIDDEN"}</div>
                <div className="text-xs text-[#A37000]">IDENTIFIERS</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Hash className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-2xl font-terminal text-[#FFB000] mt-1">{players.length}</div>
                <div className="text-xs text-[#A37000]">FILTERED</div>
              </div>
            </div>

            {/* Search */}
            <div className="mt-4">
              <label className="form-label mb-1 block">&gt; SEARCH PLAYER DATABASE:</label>
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search by name, discord, license, fivem, steam..."
                className="wh40k-input w-full"
                data-testid="player-search-input"
              />
            </div>
          </div>

          {/* Info Banner */}
          {!hasIdentifiers && (
            <div className="wh40k-card mb-4 border-[#A37000]">
              <div className="flex items-start gap-3">
                <Shield className="w-5 h-5 text-[#A37000] flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm text-[#FFB000]">IDENTIFIERS PROTECTED</p>
                  <p className="text-xs text-[#A37000] mt-1">
                    This server has player identifiers hidden for privacy. Server owners can enable them with 
                    <code className="bg-[#050505] px-1 mx-1">sv_exposePlayerIdentifiersInHttpEndpoint true</code> 
                    in server.cfg
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Players Table */}
          <div className="wh40k-card">
            <div className="flex items-center gap-2 mb-4">
              <UserCircle className="w-5 h-5 text-[#FFB000]" />
              <h3 className="text-lg font-terminal text-glow uppercase">
                CONNECTED PLAYERS [{players.length}]
              </h3>
            </div>

            {players.length === 0 ? (
              <div className="empty-state py-8">
                <Users className="w-12 h-12 mx-auto mb-4 text-[#4A3300]" />
                <p className="text-[#A37000]">
                  {searchTerm ? "NO PLAYERS MATCH SEARCH CRITERIA" : "NO PLAYERS CONNECTED"}
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="wh40k-table w-full" data-testid="players-table">
                  <thead>
                    <tr>
                      <th 
                        className="cursor-pointer hover:bg-[#111]"
                        onClick={() => handleSort("id")}
                      >
                        <div className="flex items-center gap-1">
                          ID {sortBy === "id" && (sortOrder === "asc" ? "▲" : "▼")}
                        </div>
                      </th>
                      <th 
                        className="cursor-pointer hover:bg-[#111]"
                        onClick={() => handleSort("name")}
                      >
                        <div className="flex items-center gap-1">
                          NAME {sortBy === "name" && (sortOrder === "asc" ? "▲" : "▼")}
                        </div>
                      </th>
                      <th 
                        className="cursor-pointer hover:bg-[#111]"
                        onClick={() => handleSort("ping")}
                      >
                        <div className="flex items-center gap-1">
                          PING {sortBy === "ping" && (sortOrder === "asc" ? "▲" : "▼")}
                        </div>
                      </th>
                      <th>DISCORD</th>
                      <th>LICENSE</th>
                      <th>FIVEM</th>
                      <th>LIVE</th>
                      <th>XBL</th>
                      <th>STEAM</th>
                    </tr>
                  </thead>
                  <tbody>
                    {players.map((player, idx) => (
                      <tr key={idx} data-testid={`player-row-${player.id}`}>
                        <td className="text-[#FFB000] font-code">{player.id}</td>
                        <td className="text-glow max-w-[200px] truncate" title={player.name}>
                          {player.name}
                        </td>
                        <td className={
                          player.ping < 80 ? 'status-online' : 
                          player.ping < 150 ? 'status-warning' : 'status-offline'
                        }>
                          <div className="flex items-center gap-1">
                            <Signal className="w-3 h-3" />
                            {player.ping}ms
                          </div>
                        </td>
                        <td className="text-[#A37000] font-code text-xs">
                          {player.discord ? (
                            <div className="flex items-center gap-1">
                              <span className="truncate max-w-[100px]" title={player.discord}>{player.discord}</span>
                              <CopyButton text={player.discord} />
                            </div>
                          ) : (
                            <span className="text-[#4A3300]">-</span>
                          )}
                        </td>
                        <td className="text-[#A37000] font-code text-xs">
                          {player.license ? (
                            <div className="flex items-center gap-1">
                              <span className="truncate max-w-[100px]" title={player.license}>{player.license}</span>
                              <CopyButton text={player.license} />
                            </div>
                          ) : (
                            <span className="text-[#4A3300]">-</span>
                          )}
                        </td>
                        <td className="text-[#A37000] font-code text-xs">
                          {player.fivem ? (
                            <div className="flex items-center gap-1">
                              <span className="truncate max-w-[100px]" title={player.fivem}>{player.fivem}</span>
                              <CopyButton text={player.fivem} />
                            </div>
                          ) : (
                            <span className="text-[#4A3300]">-</span>
                          )}
                        </td>
                        <td className="text-[#A37000] font-code text-xs">
                          {player.live ? (
                            <div className="flex items-center gap-1">
                              <span className="truncate max-w-[100px]" title={player.live}>{player.live}</span>
                              <CopyButton text={player.live} />
                            </div>
                          ) : (
                            <span className="text-[#4A3300]">-</span>
                          )}
                        </td>
                        <td className="text-[#A37000] font-code text-xs">
                          {player.xbl ? (
                            <div className="flex items-center gap-1">
                              <span className="truncate max-w-[100px]" title={player.xbl}>{player.xbl}</span>
                              <CopyButton text={player.xbl} />
                            </div>
                          ) : (
                            <span className="text-[#4A3300]">-</span>
                          )}
                        </td>
                        <td className="text-[#A37000] font-code text-xs">
                          {player.steam ? (
                            <div className="flex items-center gap-1">
                              <span className="truncate max-w-[100px]" title={player.steam}>{player.steam}</span>
                              <CopyButton text={player.steam} />
                            </div>
                          ) : (
                            <span className="text-[#4A3300]">-</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

// Server Detail Modal
const ServerDetailModal = ({ serverId, onClose }) => {
  const [fullData, setFullData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showRaw, setShowRaw] = useState(false);
  const [expandedSections, setExpandedSections] = useState({
    basic: true,
    identifiers: true,
    project: true,
    technical: true,
    banners: false,
    resources: false,
    allVars: false
  });

  useEffect(() => {
    const fetchFullData = async () => {
      try {
        setLoading(true);
        const response = await axios.get(`${API}/servers/${serverId}/full`);
        setFullData(response.data);
      } catch (err) {
        setError(err.response?.data?.detail || "Failed to fetch server data");
      } finally {
        setLoading(false);
      }
    };
    fetchFullData();
  }, [serverId]);

  const toggleSection = (section) => {
    setExpandedSections(prev => ({ ...prev, [section]: !prev[section] }));
  };

  const SectionHeader = ({ title, icon: Icon, section }) => (
    <button 
      onClick={() => toggleSection(section)}
      className="flex items-center justify-between w-full py-2 border-b border-[rgba(255,176,0,0.3)]"
    >
      <div className="flex items-center gap-2">
        <Icon className="w-4 h-4 text-[#FFB000]" />
        <span className="text-sm font-terminal text-glow uppercase">{title}</span>
      </div>
      {expandedSections[section] ? 
        <ChevronUp className="w-4 h-4 text-[#A37000]" /> : 
        <ChevronDown className="w-4 h-4 text-[#A37000]" />
      }
    </button>
  );

  const DataRow = ({ label, value, copyable = false }) => (
    <div className="flex justify-between items-start py-1 border-b border-[rgba(255,176,0,0.1)]">
      <span className="text-xs text-[#A37000] uppercase tracking-wider">{label}</span>
      <div className="flex items-center gap-1 max-w-[60%]">
        <span className="text-xs text-[#FFB000] text-right break-all">{value || "N/A"}</span>
        {copyable && value && <CopyButton text={value} />}
      </div>
    </div>
  );

  if (loading) {
    return (
      <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center">
        <div className="wh40k-card w-full max-w-md text-center">
          <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
          <p className="mt-4 text-[#A37000]">ACCESSING COGITATOR DATABASE...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4">
        <div className="wh40k-card w-full max-w-md">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg font-terminal text-[#D32F2F]">UPLINK ERROR</h3>
            <button onClick={onClose} className="p-1 hover:bg-[#D32F2F]/20">
              <X className="w-5 h-5 text-[#D32F2F]" />
            </button>
          </div>
          <p className="text-[#A37000]">{error}</p>
        </div>
      </div>
    );
  }

  const data = fullData?.extracted_data || {};
  const rawData = fullData?.raw_api_response || {};

  return (
    <div className="fixed inset-0 bg-black/90 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-4xl mx-auto">
          {/* Header */}
          <div className="wh40k-card mb-4">
            <div className="flex justify-between items-start">
              <div>
                <h2 className="text-2xl font-terminal text-glow uppercase">
                  {data.hostname_clean || data.hostname || serverId}
                </h2>
                <p className="text-xs text-[#A37000] mt-1">SERVER ID: {serverId}</p>
              </div>
              <button onClick={onClose} className="wh40k-button p-2" data-testid="close-detail-modal">
                <X className="w-5 h-5" />
              </button>
            </div>
            
            {/* Quick Stats */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-4">
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Users className="w-6 h-6 mx-auto text-[#39FF14]" />
                <div className="text-2xl font-terminal text-[#39FF14] mt-1">{data.clients || 0}</div>
                <div className="text-xs text-[#A37000]">ONLINE</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Users className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-2xl font-terminal text-[#FFB000] mt-1">{data.sv_maxclients || 0}</div>
                <div className="text-xs text-[#A37000]">MAX</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Cpu className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-2xl font-terminal text-[#FFB000] mt-1">{data.resources_count || 0}</div>
                <div className="text-xs text-[#A37000]">RESOURCES</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Shield className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-lg font-terminal text-[#FFB000] mt-1">{data.onesync_enabled === "true" ? "ON" : "OFF"}</div>
                <div className="text-xs text-[#A37000]">ONESYNC</div>
              </div>
            </div>
          </div>

          {/* Toggle Raw/Formatted View */}
          <div className="flex gap-2 mb-4">
            <button 
              onClick={() => setShowRaw(false)}
              className={`wh40k-button flex-1 ${!showRaw ? 'bg-[#FFB000] text-[#050505]' : ''}`}
            >
              <Eye className="w-4 h-4 inline mr-2" />
              FORMATTED VIEW
            </button>
            <button 
              onClick={() => setShowRaw(true)}
              className={`wh40k-button flex-1 ${showRaw ? 'bg-[#FFB000] text-[#050505]' : ''}`}
            >
              <Code className="w-4 h-4 inline mr-2" />
              RAW API DATA
            </button>
          </div>

          {showRaw ? (
            <div className="wh40k-card">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-terminal text-glow uppercase">RAW API RESPONSE</h3>
                <CopyButton text={JSON.stringify(rawData, null, 2)} />
              </div>
              <pre className="bg-[#050505] p-4 overflow-x-auto text-xs text-[#A37000] font-code max-h-[600px] overflow-y-auto">
                {JSON.stringify(rawData, null, 2)}
              </pre>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="wh40k-card">
                <SectionHeader title="Basic Information" icon={Server} section="basic" />
                {expandedSections.basic && (
                  <div className="pt-2">
                    <DataRow label="Hostname (Raw)" value={data.hostname} copyable />
                    <DataRow label="Hostname (Clean)" value={data.hostname_clean} copyable />
                    <DataRow label="Endpoint" value={data.endpoint} copyable />
                    <DataRow label="Game Type" value={data.gametype} />
                    <DataRow label="Map Name" value={data.mapname} />
                    <DataRow label="Game" value={data.gamename} />
                    <DataRow label="Locale" value={data.locale} />
                    <DataRow label="Server Version" value={data.server_version} />
                  </div>
                )}
              </div>

              <div className="wh40k-card">
                <SectionHeader title="Identifiers" icon={Shield} section="identifiers" />
                {expandedSections.identifiers && (
                  <div className="pt-2">
                    <DataRow label="Discord" value={data.discord} copyable />
                    <DataRow label="License" value={data.license_id} copyable />
                    <DataRow label="XBL" value={data.xbl} copyable />
                  </div>
                )}
              </div>

              <div className="wh40k-card">
                <SectionHeader title="Project Information" icon={Globe} section="project" />
                {expandedSections.project && (
                  <div className="pt-2">
                    <DataRow label="Project Name" value={data.project_name} />
                    <DataRow label="Description" value={data.project_desc} />
                    <DataRow label="Tags" value={data.tags} />
                    <DataRow label="Premium" value={data.premium} />
                  </div>
                )}
              </div>

              <div className="wh40k-card">
                <SectionHeader title="Technical Settings" icon={Cpu} section="technical" />
                {expandedSections.technical && (
                  <div className="pt-2">
                    <DataRow label="OneSync Enabled" value={data.onesync_enabled} />
                    <DataRow label="Game Build" value={data.sv_enforceGameBuild} />
                    <DataRow label="Pure Level" value={data.sv_pureLevel} />
                    <DataRow label="Script Hook Allowed" value={data.sv_scriptHookAllowed} />
                    <DataRow label="LAN Mode" value={data.sv_lan} />
                    <DataRow label="txAdmin Version" value={data.txAdmin_version} />
                  </div>
                )}
              </div>

              <div className="wh40k-card">
                <SectionHeader title="Banner Images" icon={Image} section="banners" />
                {expandedSections.banners && (
                  <div className="pt-2 space-y-4">
                    <DataRow label="Banner Connecting" value={data.banner_connecting} copyable />
                    <DataRow label="Banner Detail" value={data.banner_detail} copyable />
                    {data.banner_detail && (
                      <div className="mt-2">
                        <p className="text-xs text-[#A37000] mb-2">PREVIEW:</p>
                        <img 
                          src={data.banner_detail} 
                          alt="Server Banner" 
                          className="max-w-full h-auto border border-[rgba(255,176,0,0.3)]"
                          onError={(e) => e.target.style.display = 'none'}
                        />
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="wh40k-card">
                <SectionHeader title={`Resources (${data.resources_count || 0})`} icon={List} section="resources" />
                {expandedSections.resources && (
                  <div className="pt-2">
                    <div className="max-h-[300px] overflow-y-auto">
                      <div className="flex flex-wrap gap-1">
                        {(data.resources || []).map((resource, idx) => (
                          <span 
                            key={idx} 
                            className="text-xs bg-[#050505] border border-[rgba(255,176,0,0.3)] px-2 py-1 text-[#A37000]"
                          >
                            {resource}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="wh40k-card">
                <SectionHeader title="All Server Variables" icon={Tag} section="allVars" />
                {expandedSections.allVars && (
                  <div className="pt-2 max-h-[400px] overflow-y-auto">
                    {Object.entries(data.all_vars || {}).map(([key, value]) => (
                      <DataRow key={key} label={key} value={String(value)} copyable />
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// Server Table
const ServerTable = ({ servers, onDelete, onRefresh, onSelectServer, onViewDetails, onViewPlayers, selectedServerId, isRefreshing }) => {
  if (servers.length === 0) {
    return (
      <div className="empty-state">
        <Database className="w-12 h-12 mx-auto mb-4 text-[#4A3300]" />
        <p className="text-[#A37000] uppercase tracking-wider">NO SERVERS IN COGITATOR DATABASE</p>
        <p className="text-sm text-[#4A3300] mt-2">Add a server ID to begin monitoring (e.g., p4dray, 5dg4mr)</p>
      </div>
    );
  }

  return (
    <div className="wh40k-card">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Server className="w-5 h-5 text-[#FFB000]" />
          <h3 className="text-lg font-terminal text-glow uppercase">MONITORED SERVERS [{servers.length}]</h3>
        </div>
        <button
          onClick={onRefresh}
          className="wh40k-button flex items-center gap-2 text-xs"
          disabled={isRefreshing}
          data-testid="refresh-all-btn"
        >
          <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
          {isRefreshing ? 'UPLINKING...' : 'REFRESH ALL'}
        </button>
      </div>
      <div className="table-container">
        <table className="wh40k-table" data-testid="server-table">
          <thead>
            <tr>
              <th>SYS.NAME</th>
              <th>COMMS (Discord)</th>
              <th>AUTH (License)</th>
              <th>XBL</th>
              <th>POPULATION</th>
              <th>MAX</th>
              <th>PROTOCOL</th>
              <th>STATUS</th>
              <th>ACTIONS</th>
            </tr>
          </thead>
          <tbody>
            {servers.map((server) => (
              <tr 
                key={server.id} 
                className={`cursor-pointer ${selectedServerId === server.server_id ? 'bg-[#111111]' : ''}`}
                onClick={() => onSelectServer(server.server_id)}
                data-testid={`server-row-${server.server_id}`}
              >
                <td className="text-glow font-terminal max-w-[200px] truncate" title={server.name}>
                  {server.name || 'N/A'}
                </td>
                <td className="text-[#A37000] max-w-[120px] truncate" title={server.discord}>
                  {server.discord || 'N/A'}
                </td>
                <td className="text-[#A37000] font-code text-xs max-w-[100px] truncate" title={server.license_id}>
                  {server.license_id || 'N/A'}
                </td>
                <td className="text-[#A37000] max-w-[100px] truncate" title={server.xbl}>
                  {server.xbl || 'N/A'}
                </td>
                <td className={server.players > 0 ? 'status-online' : 'text-[#A37000]'}>
                  <div className="flex items-center gap-1">
                    <Users className="w-3 h-3" />
                    {server.players || 0}
                  </div>
                </td>
                <td className="text-[#A37000]">{server.max_players || 0}</td>
                <td className="text-[#A37000] max-w-[100px] truncate" title={server.game_type}>
                  {server.game_type || 'N/A'}
                </td>
                <td>
                  <span className={`uppercase text-xs ${
                    server.status === 'online' ? 'status-online' : 
                    server.status === 'offline' ? 'status-offline' : 'status-warning'
                  }`}>
                    {server.status || 'UNKNOWN'}
                  </span>
                </td>
                <td>
                  <div className="flex gap-1">
                    <button
                      onClick={(e) => { e.stopPropagation(); onViewPlayers(server.server_id); }}
                      className="wh40k-button p-1"
                      title="View connected players"
                      data-testid={`view-players-btn-${server.server_id}`}
                    >
                      <Users className="w-4 h-4" />
                    </button>
                    <button
                      onClick={(e) => { e.stopPropagation(); onViewDetails(server.server_id); }}
                      className="wh40k-button p-1"
                      title="View full details"
                      data-testid={`view-details-btn-${server.server_id}`}
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                    <button
                      onClick={(e) => { e.stopPropagation(); onDelete(server.server_id); }}
                      className="wh40k-button-danger p-1"
                      title="Remove from monitoring"
                      data-testid={`remove-server-btn-${server.server_id}`}
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

// History Chart
const HistoryChart = ({ serverId, history }) => {
  if (!serverId || history.length === 0) {
    return (
      <div className="wh40k-card">
        <div className="flex items-center gap-2 mb-4">
          <Activity className="w-5 h-5 text-[#FFB000]" />
          <h3 className="text-lg font-terminal text-glow uppercase">POPULATION TREND ANALYSIS</h3>
        </div>
        <div className="empty-state h-[200px] flex items-center justify-center">
          <p className="text-[#4A3300] uppercase">
            {!serverId ? 'SELECT A SERVER TO VIEW TRENDS' : 'NO HISTORICAL DATA AVAILABLE'}
          </p>
        </div>
      </div>
    );
  }

  const chartData = history.map((snapshot) => ({
    time: new Date(snapshot.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    players: snapshot.players
  }));

  const CustomTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-[#0A0A0A] border border-[rgba(255,176,0,0.6)] p-2">
          <p className="text-[#FFB000] text-xs font-code">{label}</p>
          {payload.map((entry, index) => (
            <p key={index} className="text-[#A37000] text-xs">
              {entry.name}: {entry.value}
            </p>
          ))}
        </div>
      );
    }
    return null;
  };

  return (
    <div className="wh40k-card">
      <div className="flex items-center gap-2 mb-4">
        <Activity className="w-5 h-5 text-[#FFB000]" />
        <h3 className="text-lg font-terminal text-glow uppercase">POPULATION TREND ANALYSIS</h3>
        <span className="text-xs text-[#4A3300] ml-2">SERVER: {serverId}</span>
      </div>
      <div className="h-[250px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,176,0,0.1)" />
            <XAxis 
              dataKey="time" 
              stroke="#A37000" 
              tick={{ fill: '#A37000', fontSize: 10 }}
              tickLine={{ stroke: '#A37000' }}
            />
            <YAxis 
              stroke="#A37000" 
              tick={{ fill: '#A37000', fontSize: 10 }}
              tickLine={{ stroke: '#A37000' }}
            />
            <Tooltip content={<CustomTooltip />} />
            <Line 
              type="monotone" 
              dataKey="players" 
              stroke="#FFB000" 
              strokeWidth={2}
              dot={{ fill: '#FFB000', strokeWidth: 0, r: 3 }}
              activeDot={{ fill: '#FFB000', strokeWidth: 0, r: 5 }}
              name="Players"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

// Auto Refresh Indicator
const AutoRefreshIndicator = ({ nextRefresh }) => {
  const [countdown, setCountdown] = useState(300);

  useEffect(() => {
    const timer = setInterval(() => {
      const now = Date.now();
      const remaining = Math.max(0, Math.floor((nextRefresh - now) / 1000));
      setCountdown(remaining);
    }, 1000);
    return () => clearInterval(timer);
  }, [nextRefresh]);

  const minutes = Math.floor(countdown / 60);
  const seconds = countdown % 60;

  return (
    <div className="flex items-center gap-2 text-xs text-[#A37000]" data-testid="auto-refresh-indicator">
      <Clock className="w-4 h-4" />
      <span>NEXT AUTO-UPLINK: </span>
      <span className="font-code text-[#FFB000]">
        {String(minutes).padStart(2, '0')}:{String(seconds).padStart(2, '0')}
      </span>
      <span className="cursor-blink text-[#39FF14]">█</span>
    </div>
  );
};

// Main App Component
function App() {
  const [servers, setServers] = useState([]);
  const [systemStatus, setSystemStatus] = useState(null);
  const [selectedServerId, setSelectedServerId] = useState(null);
  const [detailServerId, setDetailServerId] = useState(null);
  const [playersServerId, setPlayersServerId] = useState(null);
  const [showSearch, setShowSearch] = useState(false);
  const [history, setHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lastRefresh, setLastRefresh] = useState(null);
  const [nextRefresh, setNextRefresh] = useState(Date.now() + 300000);

  const fetchServers = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/servers`);
      setServers(response.data);
      setLastRefresh(new Date().toISOString());
    } catch (error) {
      console.error("Error fetching servers:", error);
      toast.error("Failed to fetch servers from Cogitator");
    }
  }, []);

  const fetchSystemStatus = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/system/status`);
      setSystemStatus(response.data);
    } catch (error) {
      console.error("Error fetching system status:", error);
    }
  }, []);

  const fetchHistory = useCallback(async (serverId) => {
    if (!serverId) return;
    try {
      const response = await axios.get(`${API}/servers/${serverId}/history`);
      setHistory(response.data);
    } catch (error) {
      console.error("Error fetching history:", error);
    }
  }, []);

  const handleAddServer = async (serverId) => {
    setIsLoading(true);
    try {
      await axios.post(`${API}/servers`, { server_id: serverId });
      toast.success("Server added to Cogitator database");
      await fetchServers();
      setSelectedServerId(serverId);
    } catch (error) {
      const message = error.response?.data?.detail || "Failed to add server";
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteServer = async (serverId) => {
    try {
      await axios.delete(`${API}/servers/${serverId}`);
      toast.success("Server removed from monitoring");
      await fetchServers();
      if (selectedServerId === serverId) {
        setSelectedServerId(null);
        setHistory([]);
      }
    } catch (error) {
      toast.error("Failed to remove server");
    }
  };

  const handleRefreshAll = async () => {
    setIsRefreshing(true);
    try {
      await axios.post(`${API}/servers/refresh-all`);
      await fetchServers();
      if (selectedServerId) {
        await fetchHistory(selectedServerId);
      }
      setNextRefresh(Date.now() + 300000);
      toast.success("All servers refreshed");
    } catch (error) {
      toast.error("Failed to refresh servers");
    } finally {
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    fetchServers();
    fetchSystemStatus();
  }, [fetchServers, fetchSystemStatus]);

  useEffect(() => {
    if (selectedServerId) {
      fetchHistory(selectedServerId);
    }
  }, [selectedServerId, fetchHistory]);

  useEffect(() => {
    const interval = setInterval(() => {
      fetchServers();
      if (selectedServerId) {
        fetchHistory(selectedServerId);
      }
      setNextRefresh(Date.now() + 300000);
    }, 300000);

    return () => clearInterval(interval);
  }, [fetchServers, fetchHistory, selectedServerId]);

  return (
    <div className="app-container min-h-screen" data-testid="fivem-monitor-app">
      <div className="scanlines-overlay"></div>
      
      <Toaster 
        theme="dark"
        toastOptions={{
          style: {
            background: '#0A0A0A',
            border: '1px solid rgba(255, 176, 0, 0.6)',
            color: '#FFB000',
            borderRadius: '0',
          },
        }}
      />

      {showSearch && (
        <PlayerSearchModal onClose={() => setShowSearch(false)} />
      )}

      {playersServerId && (
        <PlayersListModal 
          serverId={playersServerId} 
          onClose={() => setPlayersServerId(null)} 
        />
      )}

      {detailServerId && (
        <ServerDetailModal 
          serverId={detailServerId} 
          onClose={() => setDetailServerId(null)} 
        />
      )}
      
      <Header 
        systemStatus={systemStatus} 
        lastRefresh={lastRefresh} 
        onOpenSearch={() => setShowSearch(true)}
      />
      
      <main className="max-w-[1600px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <div className="flex justify-end">
          <AutoRefreshIndicator nextRefresh={nextRefresh} />
        </div>
        
        <ServerAddForm onAddServer={handleAddServer} isLoading={isLoading} />
        
        <ServerTable 
          servers={servers} 
          onDelete={handleDeleteServer}
          onRefresh={handleRefreshAll}
          onSelectServer={setSelectedServerId}
          onViewDetails={setDetailServerId}
          onViewPlayers={setPlayersServerId}
          selectedServerId={selectedServerId}
          isRefreshing={isRefreshing}
        />
        
        <HistoryChart serverId={selectedServerId} history={history} />
        
        <footer className="wh40k-card text-center text-xs text-[#4A3300] space-y-1">
          <p>THOUGHT FOR THE DAY: "THE EMPEROR PROTECTS"</p>
          <p className="text-[#A37000]">
            SERVERS MONITORED: {systemStatus?.servers_monitored || 0} | 
            TOTAL SNAPSHOTS: {systemStatus?.total_snapshots || 0} | 
            UPDATE INTERVAL: {systemStatus?.update_interval || '5 MINUTES'}
          </p>
        </footer>
      </main>
    </div>
  );
}

export default App;
