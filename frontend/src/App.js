import { useState, useEffect, useCallback } from "react";
import "@/App.css";
import axios from "axios";
import { Terminal, Skull, Activity, Wifi, Database, Trash2, RefreshCw, Plus, Users, Server, Clock } from "lucide-react";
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
const Header = ({ systemStatus, lastRefresh }) => {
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
            <div className="flex items-center gap-2 text-xs text-[#A37000]">
              <Terminal className="w-4 h-4" />
              <span className="font-code">{time.toLocaleTimeString()}</span>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className={systemStatus?.status === "OPERATIONAL" ? "status-online" : "status-offline"}>
                {systemStatus?.status || "INITIALIZING"}
              </span>
              <span className="cursor-blink text-[#FFB000]">█</span>
            </div>
            {lastRefresh && (
              <div className="text-xs text-[#4A3300]">
                LAST UPLINK: {new Date(lastRefresh).toLocaleTimeString()}
              </div>
            )}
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
            placeholder="e.g., bkr5xz, 123.45.67.89:30120"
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

// Server Table
const ServerTable = ({ servers, onDelete, onRefresh, onSelectServer, selectedServerId, isRefreshing }) => {
  if (servers.length === 0) {
    return (
      <div className="empty-state">
        <Database className="w-12 h-12 mx-auto mb-4 text-[#4A3300]" />
        <p className="text-[#A37000] uppercase tracking-wider">NO SERVERS IN COGITATOR DATABASE</p>
        <p className="text-sm text-[#4A3300] mt-2">Add a server ID to begin monitoring</p>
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
              <th>LATENCY</th>
              <th>PROTOCOL</th>
              <th>STATUS</th>
              <th>ACTION</th>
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
                <td className={server.ping < 100 ? 'status-online' : server.ping < 200 ? 'status-warning' : 'status-offline'}>
                  <div className="flex items-center gap-1">
                    <Wifi className="w-3 h-3" />
                    {server.ping || 0}ms
                  </div>
                </td>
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
                  <button
                    onClick={(e) => { e.stopPropagation(); onDelete(server.server_id); }}
                    className="wh40k-button-danger p-1"
                    title="Remove from monitoring"
                    data-testid={`remove-server-btn-${server.server_id}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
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
    players: snapshot.players,
    ping: snapshot.ping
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
            <Line 
              type="monotone" 
              dataKey="ping" 
              stroke="#39FF14" 
              strokeWidth={1}
              dot={false}
              name="Ping"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="flex gap-4 mt-2 text-xs">
        <div className="flex items-center gap-2">
          <div className="w-3 h-0.5 bg-[#FFB000]"></div>
          <span className="text-[#A37000]">PLAYERS</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-0.5 bg-[#39FF14]"></div>
          <span className="text-[#A37000]">PING (ms)</span>
        </div>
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
      <span>NEXT AUTO-UPLINK IN: </span>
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
  const [history, setHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lastRefresh, setLastRefresh] = useState(null);
  const [nextRefresh, setNextRefresh] = useState(Date.now() + 300000);

  // Fetch servers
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

  // Fetch system status
  const fetchSystemStatus = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/system/status`);
      setSystemStatus(response.data);
    } catch (error) {
      console.error("Error fetching system status:", error);
    }
  }, []);

  // Fetch history for selected server
  const fetchHistory = useCallback(async (serverId) => {
    if (!serverId) return;
    try {
      const response = await axios.get(`${API}/servers/${serverId}/history`);
      setHistory(response.data);
    } catch (error) {
      console.error("Error fetching history:", error);
    }
  }, []);

  // Add server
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

  // Delete server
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

  // Refresh all servers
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

  // Select server
  const handleSelectServer = (serverId) => {
    setSelectedServerId(serverId);
  };

  // Initial load
  useEffect(() => {
    fetchServers();
    fetchSystemStatus();
  }, [fetchServers, fetchSystemStatus]);

  // Fetch history when server selected
  useEffect(() => {
    if (selectedServerId) {
      fetchHistory(selectedServerId);
    }
  }, [selectedServerId, fetchHistory]);

  // Auto refresh every 5 minutes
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
      {/* Scanlines Overlay */}
      <div className="scanlines-overlay"></div>
      
      {/* Toast Notifications */}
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
      
      {/* Header */}
      <Header systemStatus={systemStatus} lastRefresh={lastRefresh} />
      
      {/* Main Content */}
      <main className="max-w-[1600px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        {/* Auto Refresh Indicator */}
        <div className="flex justify-end">
          <AutoRefreshIndicator nextRefresh={nextRefresh} />
        </div>
        
        {/* Add Server Form */}
        <ServerAddForm onAddServer={handleAddServer} isLoading={isLoading} />
        
        {/* Server Table */}
        <ServerTable 
          servers={servers} 
          onDelete={handleDeleteServer}
          onRefresh={handleRefreshAll}
          onSelectServer={handleSelectServer}
          selectedServerId={selectedServerId}
          isRefreshing={isRefreshing}
        />
        
        {/* History Chart */}
        <HistoryChart serverId={selectedServerId} history={history} />
        
        {/* System Info Footer */}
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
