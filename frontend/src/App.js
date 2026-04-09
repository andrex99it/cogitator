import { useState, useEffect, useCallback, createContext, useContext } from "react";
import "@/App.css";
import axios from "axios";
import { 
  Terminal, Skull, Activity, Database, Trash2, RefreshCw, Plus, Users, Server, Clock,
  Eye, X, Code, Globe, Shield, Cpu, Tag, Image, List, ChevronDown, ChevronUp, Copy, Check,
  UserCircle, Hash, Signal, Search, Gamepad2, Key, Monitor, Fingerprint, LogIn, LogOut, User, Mail, Lock
} from "lucide-react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { Toaster, toast } from "sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Configure axios to send cookies
axios.defaults.withCredentials = true;

// Format API error detail
function formatApiErrorDetail(detail) {
  if (detail == null) return "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail))
    return detail.map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e))).filter(Boolean).join(" ");
  if (detail && typeof detail.msg === "string") return detail.msg;
  return String(detail);
}

// Auth Context
const AuthContext = createContext(null);

export const useAuth = () => useContext(AuthContext);

const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const checkAuth = useCallback(async () => {
    // CRITICAL: If returning from OAuth callback, skip the /me check
    if (window.location.hash?.includes('session_id=')) {
      setLoading(false);
      return;
    }
    
    try {
      const response = await axios.get(`${API}/auth/me`);
      setUser(response.data);
    } catch (error) {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const login = async (email, password) => {
    const response = await axios.post(`${API}/auth/login`, { email, password });
    setUser(response.data);
    return response.data;
  };

  const register = async (email, password, name) => {
    const response = await axios.post(`${API}/auth/register`, { email, password, name });
    setUser(response.data);
    return response.data;
  };

  const logout = async () => {
    await axios.post(`${API}/auth/logout`);
    setUser(null);
  };

  const googleLogin = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + '/auth/callback';
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  const handleGoogleCallback = async (sessionId) => {
    const response = await axios.post(`${API}/auth/google/callback`, { session_id: sessionId });
    setUser(response.data);
    return response.data;
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, googleLogin, handleGoogleCallback, checkAuth }}>
      {children}
    </AuthContext.Provider>
  );
};

// Auth Callback Component
const AuthCallback = () => {
  const { handleGoogleCallback } = useAuth();
  const [processing, setProcessing] = useState(true);

  useEffect(() => {
    const processCallback = async () => {
      const hash = window.location.hash;
      const sessionIdMatch = hash.match(/session_id=([^&]+)/);
      
      if (sessionIdMatch) {
        try {
          await handleGoogleCallback(sessionIdMatch[1]);
          window.location.href = '/';
        } catch (error) {
          console.error('Google auth error:', error);
          toast.error('Authentication failed');
          window.location.href = '/login';
        }
      } else {
        window.location.href = '/login';
      }
    };

    processCallback();
  }, [handleGoogleCallback]);

  return (
    <div className="min-h-screen bg-[#050505] flex items-center justify-center">
      <div className="wh40k-card text-center">
        <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
        <p className="mt-4 text-[#A37000]">PROCESSING AUTHENTICATION...</p>
      </div>
    </div>
  );
};

// Login Page Component
const LoginPage = () => {
  const { login, register, googleLogin } = useAuth();
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (isLogin) {
        await login(email, password);
      } else {
        if (!name.trim()) {
          setError("Name is required");
          setLoading(false);
          return;
        }
        await register(email, password, name);
      }
      toast.success(isLogin ? "Login successful!" : "Registration successful!");
    } catch (err) {
      setError(formatApiErrorDetail(err.response?.data?.detail) || err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#050505] flex items-center justify-center p-4">
      <div className="scanlines-overlay"></div>
      
      <div className="w-full max-w-md">
        {/* Header */}
        <div className="text-center mb-8">
          <Skull className="w-16 h-16 mx-auto text-[#FFB000] mb-4" />
          <h1 className="text-3xl font-terminal text-glow-strong uppercase">COGITATOR TERMINAL</h1>
          <p className="text-sm text-[#A37000] tracking-[0.2em] mt-2">FIVEM UPLINK AUTHENTICATION</p>
        </div>

        {/* Login Card */}
        <div className="wh40k-card">
          <div className="flex mb-6">
            <button
              onClick={() => setIsLogin(true)}
              className={`flex-1 py-2 text-center font-terminal uppercase tracking-wider ${
                isLogin ? 'bg-[#FFB000] text-[#050505]' : 'text-[#A37000]'
              }`}
            >
              LOGIN
            </button>
            <button
              onClick={() => setIsLogin(false)}
              className={`flex-1 py-2 text-center font-terminal uppercase tracking-wider ${
                !isLogin ? 'bg-[#FFB000] text-[#050505]' : 'text-[#A37000]'
              }`}
            >
              REGISTER
            </button>
          </div>

          {error && (
            <div className="mb-4 p-3 bg-[#D32F2F]/20 border border-[#D32F2F] text-[#D32F2F] text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {!isLogin && (
              <div>
                <label className="form-label block mb-1">
                  <User className="w-4 h-4 inline mr-2" />
                  NAME
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Enter your name"
                  className="wh40k-input w-full"
                  data-testid="register-name-input"
                />
              </div>
            )}

            <div>
              <label className="form-label block mb-1">
                <Mail className="w-4 h-4 inline mr-2" />
                EMAIL
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Enter your email"
                className="wh40k-input w-full"
                required
                data-testid="email-input"
              />
            </div>

            <div>
              <label className="form-label block mb-1">
                <Lock className="w-4 h-4 inline mr-2" />
                PASSWORD
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="wh40k-input w-full"
                required
                data-testid="password-input"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="wh40k-button w-full py-3 flex items-center justify-center gap-2"
              data-testid="submit-btn"
            >
              {loading ? (
                <>
                  <RefreshCw className="w-5 h-5 animate-spin" />
                  PROCESSING...
                </>
              ) : (
                <>
                  <LogIn className="w-5 h-5" />
                  {isLogin ? 'ACCESS TERMINAL' : 'CREATE ACCOUNT'}
                </>
              )}
            </button>
          </form>

          <div className="mt-6">
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-[rgba(255,176,0,0.3)]"></div>
              </div>
              <div className="relative flex justify-center text-xs">
                <span className="bg-[#0A0A0A] px-4 text-[#A37000]">OR</span>
              </div>
            </div>

            <button
              onClick={googleLogin}
              className="wh40k-button w-full py-3 mt-4 flex items-center justify-center gap-2"
              data-testid="google-login-btn"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24">
                <path fill="#FFB000" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                <path fill="#FFB000" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                <path fill="#FFB000" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
                <path fill="#FFB000" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
              </svg>
              SIGN IN WITH GOOGLE
            </button>
          </div>
        </div>

        <p className="text-center text-xs text-[#4A3300] mt-6">
          "THOUGHT FOR THE DAY: AN OPEN MIND IS LIKE A FORTRESS WITH ITS GATES UNBARRED AND UNGUARDED"
        </p>
      </div>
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
const Header = ({ systemStatus, lastRefresh, onOpenSearch, user, onLogout }) => {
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
              <button
                onClick={onLogout}
                className="wh40k-button-danger flex items-center gap-2 text-xs"
                data-testid="logout-btn"
              >
                <LogOut className="w-4 h-4" />
                LOGOUT
              </button>
            </div>
            <div className="flex items-center gap-2 text-xs text-[#A37000] mt-2">
              <UserCircle className="w-4 h-4" />
              <span>{user?.name || user?.email}</span>
              {user?.role === 'admin' && (
                <span className="bg-[#FFB000] text-[#050505] px-1 text-[10px] uppercase">ADMIN</span>
              )}
            </div>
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

// Player Search Modal
const PlayerSearchModal = ({ onClose }) => {
  const [searchParams, setSearchParams] = useState({
    discord: "",
    xbox: "",
    steam: "",
    steam_name: "",
    license: "",
    fivem: "",
    hwid: ""
  });
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState(null);

  const handleSearch = async () => {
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
      steam_name: "",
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

          <div className="wh40k-card mb-6">
            <h3 className="text-lg font-terminal text-glow uppercase mb-4 flex items-center gap-2">
              <Fingerprint className="w-5 h-5" />
              INSERISCI IDENTIFICATORI
            </h3>
            
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <SearchField icon={Hash} field="discord" placeholder="Inserisci l'ID Discord" />
              <SearchField icon={Gamepad2} field="xbox" placeholder="Inserisci il valore Xbox/Live" />
              <SearchField icon={Monitor} field="steam" placeholder="Inserisci lo Steam Hex" />
              <SearchField icon={User} field="steam_name" placeholder="Inserisci lo Steam Name" />
              <SearchField icon={Key} field="license" placeholder="Inserisci la License" />
              <SearchField icon={UserCircle} field="fivem" placeholder="Inserisci l'ID FiveM" />
              <SearchField icon={Cpu} field="hwid" placeholder="Inserisci l'HWID" />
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

          {results && (
            <div className="wh40k-card">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-terminal text-glow uppercase flex items-center gap-2">
                  <Database className="w-5 h-5" />
                  RISULTATI RICERCA
                </h3>
                <div className="flex gap-4 text-xs text-[#A37000]">
                  <span>Server: <span className="text-[#FFB000]">{results.total_servers_scanned}</span></span>
                  <span>Con IDs: <span className="text-[#FFB000]">{results.servers_with_identifiers}</span></span>
                  <span>Trovati: <span className="text-[#39FF14]">{results.total_matches}</span></span>
                </div>
              </div>

              {results.total_matches === 0 ? (
                <div className="empty-state py-8">
                  <Search className="w-12 h-12 mx-auto mb-4 text-[#4A3300]" />
                  <p className="text-[#A37000]">NESSUN RISULTATO TROVATO</p>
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
                        <th>XBL</th>
                        <th>FIVEM</th>
                      </tr>
                    </thead>
                    <tbody>
                      {results.results.map((result, idx) => (
                        <tr key={idx}>
                          <td className="max-w-[150px]">
                            <div className="truncate text-[#FFB000]" title={result.server_name}>
                              {result.server_name}
                            </div>
                            <div className="text-xs text-[#4A3300]">{result.server_id}</div>
                          </td>
                          <td className="text-glow font-terminal">{result.player_name}</td>
                          <td className="text-[#A37000] font-code">{result.player_id}</td>
                          <td className={result.ping < 80 ? 'status-online' : result.ping < 150 ? 'status-warning' : 'status-offline'}>
                            {result.ping}ms
                          </td>
                          <td>
                            <div className="flex flex-wrap gap-1">
                              {result.matched_fields.map((field, i) => (
                                <span key={i} className="bg-[#39FF14]/20 text-[#39FF14] text-xs px-1">{field}</span>
                              ))}
                            </div>
                          </td>
                          <td className="text-xs font-code">
                            {result.identifiers.discord ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]">{result.identifiers.discord}</span>
                                <CopyButton text={result.identifiers.discord} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {result.identifiers.steam ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]">{result.identifiers.steam}</span>
                                <CopyButton text={result.identifiers.steam} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {(result.identifiers.license || result.identifiers.license2) ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]">{result.identifiers.license || result.identifiers.license2}</span>
                                <CopyButton text={result.identifiers.license || result.identifiers.license2} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {(result.identifiers.xbl || result.identifiers.live) ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]">{result.identifiers.xbl || result.identifiers.live}</span>
                                <CopyButton text={result.identifiers.xbl || result.identifiers.live} />
                              </div>
                            ) : <span className="text-[#4A3300]">-</span>}
                          </td>
                          <td className="text-xs font-code">
                            {result.identifiers.fivem ? (
                              <div className="flex items-center gap-1">
                                <span className="truncate max-w-[80px]">{result.identifiers.fivem}</span>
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

  const filteredPlayers = () => {
    if (!playersData?.players) return [];
    return playersData.players.filter(player => 
      player.name?.toLowerCase().includes(searchTerm.toLowerCase())
    );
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

  const players = filteredPlayers();

  return (
    <div className="fixed inset-0 bg-black/95 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-[1800px] mx-auto">
          <div className="wh40k-card mb-4">
            <div className="flex justify-between items-start">
              <div>
                <div className="flex items-center gap-3">
                  <Users className="w-8 h-8 text-[#FFB000]" />
                  <h2 className="text-2xl font-terminal text-glow uppercase">PLAYER MANIFEST</h2>
                </div>
                <p className="text-xs text-[#A37000] mt-1">SERVER: {serverId}</p>
              </div>
              <button onClick={onClose} className="wh40k-button p-2">
                <X className="w-5 h-5" />
              </button>
            </div>
            
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 mt-4">
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Users className="w-6 h-6 mx-auto text-[#39FF14]" />
                <div className="text-2xl font-terminal text-[#39FF14] mt-1">{playersData?.total_players || 0}</div>
                <div className="text-xs text-[#A37000]">CONNECTED</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Users className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-2xl font-terminal text-[#FFB000] mt-1">{playersData?.max_players || 0}</div>
                <div className="text-xs text-[#A37000]">MAX</div>
              </div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]">
                <Hash className="w-6 h-6 mx-auto text-[#FFB000]" />
                <div className="text-2xl font-terminal text-[#FFB000] mt-1">{players.length}</div>
                <div className="text-xs text-[#A37000]">FILTERED</div>
              </div>
            </div>

            <div className="mt-4">
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search by name..."
                className="wh40k-input w-full"
              />
            </div>
          </div>

          <div className="wh40k-card">
            <div className="overflow-x-auto">
              <table className="wh40k-table w-full">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>NAME</th>
                    <th>PING</th>
                    <th>DISCORD</th>
                    <th>LICENSE</th>
                    <th>FIVEM</th>
                    <th>STEAM</th>
                    <th>XBL</th>
                  </tr>
                </thead>
                <tbody>
                  {players.map((player, idx) => (
                    <tr key={idx}>
                      <td className="text-[#FFB000] font-code">{player.id}</td>
                      <td className="text-glow">{player.name}</td>
                      <td className={player.ping < 80 ? 'status-online' : player.ping < 150 ? 'status-warning' : 'status-offline'}>
                        <div className="flex items-center gap-1">
                          <Signal className="w-3 h-3" />
                          {player.ping}ms
                        </div>
                      </td>
                      <td className="text-xs font-code">{player.discord || <span className="text-[#4A3300]">-</span>}</td>
                      <td className="text-xs font-code">{player.license || <span className="text-[#4A3300]">-</span>}</td>
                      <td className="text-xs font-code">{player.fivem || <span className="text-[#4A3300]">-</span>}</td>
                      <td className="text-xs font-code">{player.steam || <span className="text-[#4A3300]">-</span>}</td>
                      <td className="text-xs font-code">{player.xbl || <span className="text-[#4A3300]">-</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
    basic: true, identifiers: true, project: true, technical: true, banners: false, resources: false, allVars: false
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

  const toggleSection = (section) => setExpandedSections(prev => ({ ...prev, [section]: !prev[section] }));

  const SectionHeader = ({ title, icon: Icon, section }) => (
    <button onClick={() => toggleSection(section)} className="flex items-center justify-between w-full py-2 border-b border-[rgba(255,176,0,0.3)]">
      <div className="flex items-center gap-2">
        <Icon className="w-4 h-4 text-[#FFB000]" />
        <span className="text-sm font-terminal text-glow uppercase">{title}</span>
      </div>
      {expandedSections[section] ? <ChevronUp className="w-4 h-4 text-[#A37000]" /> : <ChevronDown className="w-4 h-4 text-[#A37000]" />}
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

  if (loading) return (
    <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center">
      <div className="wh40k-card w-full max-w-md text-center">
        <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
        <p className="mt-4 text-[#A37000]">ACCESSING COGITATOR DATABASE...</p>
      </div>
    </div>
  );

  if (error) return (
    <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4">
      <div className="wh40k-card w-full max-w-md">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-terminal text-[#D32F2F]">UPLINK ERROR</h3>
          <button onClick={onClose} className="p-1 hover:bg-[#D32F2F]/20"><X className="w-5 h-5 text-[#D32F2F]" /></button>
        </div>
        <p className="text-[#A37000]">{error}</p>
      </div>
    </div>
  );

  const data = fullData?.extracted_data || {};
  const rawData = fullData?.raw_api_response || {};

  return (
    <div className="fixed inset-0 bg-black/90 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-4xl mx-auto">
          <div className="wh40k-card mb-4">
            <div className="flex justify-between items-start">
              <div>
                <h2 className="text-2xl font-terminal text-glow uppercase">{data.hostname_clean || data.hostname || serverId}</h2>
                <p className="text-xs text-[#A37000] mt-1">SERVER ID: {serverId}</p>
              </div>
              <button onClick={onClose} className="wh40k-button p-2"><X className="w-5 h-5" /></button>
            </div>
            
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

          <div className="flex gap-2 mb-4">
            <button onClick={() => setShowRaw(false)} className={`wh40k-button flex-1 ${!showRaw ? 'bg-[#FFB000] text-[#050505]' : ''}`}>
              <Eye className="w-4 h-4 inline mr-2" />FORMATTED
            </button>
            <button onClick={() => setShowRaw(true)} className={`wh40k-button flex-1 ${showRaw ? 'bg-[#FFB000] text-[#050505]' : ''}`}>
              <Code className="w-4 h-4 inline mr-2" />RAW DATA
            </button>
          </div>

          {showRaw ? (
            <div className="wh40k-card">
              <pre className="bg-[#050505] p-4 overflow-auto text-xs text-[#A37000] font-code max-h-[600px]">
                {JSON.stringify(rawData, null, 2)}
              </pre>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="wh40k-card">
                <SectionHeader title="Basic Information" icon={Server} section="basic" />
                {expandedSections.basic && (
                  <div className="pt-2">
                    <DataRow label="Hostname" value={data.hostname_clean} copyable />
                    <DataRow label="Endpoint" value={data.endpoint} copyable />
                    <DataRow label="Game Type" value={data.gametype} />
                    <DataRow label="Map" value={data.mapname} />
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
                <SectionHeader title="Project" icon={Globe} section="project" />
                {expandedSections.project && (
                  <div className="pt-2">
                    <DataRow label="Name" value={data.project_name} />
                    <DataRow label="Description" value={data.project_desc} />
                    <DataRow label="Tags" value={data.tags} />
                  </div>
                )}
              </div>
              <div className="wh40k-card">
                <SectionHeader title="Technical" icon={Cpu} section="technical" />
                {expandedSections.technical && (
                  <div className="pt-2">
                    <DataRow label="OneSync" value={data.onesync_enabled} />
                    <DataRow label="Game Build" value={data.sv_enforceGameBuild} />
                    <DataRow label="txAdmin" value={data.txAdmin_version} />
                  </div>
                )}
              </div>
              <div className="wh40k-card">
                <SectionHeader title="Banners" icon={Image} section="banners" />
                {expandedSections.banners && (
                  <div className="pt-2">
                    <DataRow label="Banner" value={data.banner_detail} copyable />
                    {data.banner_detail && <img src={data.banner_detail} alt="Banner" className="mt-2 max-w-full border border-[rgba(255,176,0,0.3)]" onError={(e) => e.target.style.display = 'none'} />}
                  </div>
                )}
              </div>
              <div className="wh40k-card">
                <SectionHeader title={`Resources (${data.resources_count || 0})`} icon={List} section="resources" />
                {expandedSections.resources && (
                  <div className="pt-2 max-h-[300px] overflow-y-auto">
                    <div className="flex flex-wrap gap-1">
                      {(data.resources || []).map((r, i) => (
                        <span key={i} className="text-xs bg-[#050505] border border-[rgba(255,176,0,0.3)] px-2 py-1 text-[#A37000]">{r}</span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
              <div className="wh40k-card">
                <SectionHeader title="All Variables" icon={Tag} section="allVars" />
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
        <button onClick={onRefresh} className="wh40k-button flex items-center gap-2 text-xs" disabled={isRefreshing}>
          <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
          {isRefreshing ? 'UPLINKING...' : 'REFRESH ALL'}
        </button>
      </div>
      <div className="overflow-x-auto">
        <table className="wh40k-table">
          <thead>
            <tr>
              <th>NAME</th>
              <th>DISCORD</th>
              <th>LICENSE</th>
              <th>XBL</th>
              <th>PLAYERS</th>
              <th>MAX</th>
              <th>TYPE</th>
              <th>STATUS</th>
              <th>ACTIONS</th>
            </tr>
          </thead>
          <tbody>
            {servers.map((server) => (
              <tr key={server.id} className={`cursor-pointer ${selectedServerId === server.server_id ? 'bg-[#111]' : ''}`} onClick={() => onSelectServer(server.server_id)}>
                <td className="text-glow font-terminal max-w-[200px] truncate">{server.name || 'N/A'}</td>
                <td className="text-[#A37000] max-w-[120px] truncate">{server.discord || 'N/A'}</td>
                <td className="text-[#A37000] font-code text-xs max-w-[100px] truncate">{server.license_id || 'N/A'}</td>
                <td className="text-[#A37000] max-w-[100px] truncate">{server.xbl || 'N/A'}</td>
                <td className={server.players > 0 ? 'status-online' : 'text-[#A37000]'}>
                  <div className="flex items-center gap-1"><Users className="w-3 h-3" />{server.players || 0}</div>
                </td>
                <td className="text-[#A37000]">{server.max_players || 0}</td>
                <td className="text-[#A37000] max-w-[100px] truncate">{server.game_type || 'N/A'}</td>
                <td>
                  <span className={`uppercase text-xs ${server.status === 'online' ? 'status-online' : server.status === 'offline' ? 'status-offline' : 'status-warning'}`}>
                    {server.status || 'UNKNOWN'}
                  </span>
                </td>
                <td>
                  <div className="flex gap-1">
                    <button onClick={(e) => { e.stopPropagation(); onViewPlayers(server.server_id); }} className="wh40k-button p-1" title="View players">
                      <Users className="w-4 h-4" />
                    </button>
                    <button onClick={(e) => { e.stopPropagation(); onViewDetails(server.server_id); }} className="wh40k-button p-1" title="View details">
                      <Eye className="w-4 h-4" />
                    </button>
                    <button onClick={(e) => { e.stopPropagation(); onDelete(server.server_id); }} className="wh40k-button-danger p-1" title="Remove">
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
          <h3 className="text-lg font-terminal text-glow uppercase">POPULATION TREND</h3>
        </div>
        <div className="empty-state h-[200px] flex items-center justify-center">
          <p className="text-[#4A3300] uppercase">{!serverId ? 'SELECT A SERVER' : 'NO DATA'}</p>
        </div>
      </div>
    );
  }

  const chartData = history.map((s) => ({
    time: new Date(s.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    players: s.players
  }));

  return (
    <div className="wh40k-card">
      <div className="flex items-center gap-2 mb-4">
        <Activity className="w-5 h-5 text-[#FFB000]" />
        <h3 className="text-lg font-terminal text-glow uppercase">POPULATION TREND</h3>
        <span className="text-xs text-[#4A3300] ml-2">SERVER: {serverId}</span>
      </div>
      <div className="h-[250px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,176,0,0.1)" />
            <XAxis dataKey="time" stroke="#A37000" tick={{ fill: '#A37000', fontSize: 10 }} />
            <YAxis stroke="#A37000" tick={{ fill: '#A37000', fontSize: 10 }} />
            <Tooltip contentStyle={{ background: '#0A0A0A', border: '1px solid rgba(255,176,0,0.6)' }} />
            <Line type="monotone" dataKey="players" stroke="#FFB000" strokeWidth={2} dot={{ fill: '#FFB000', r: 3 }} name="Players" />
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
      const remaining = Math.max(0, Math.floor((nextRefresh - Date.now()) / 1000));
      setCountdown(remaining);
    }, 1000);
    return () => clearInterval(timer);
  }, [nextRefresh]);

  const minutes = Math.floor(countdown / 60);
  const seconds = countdown % 60;

  return (
    <div className="flex items-center gap-2 text-xs text-[#A37000]">
      <Clock className="w-4 h-4" />
      <span>AUTO-UPLINK: </span>
      <span className="font-code text-[#FFB000]">{String(minutes).padStart(2, '0')}:{String(seconds).padStart(2, '0')}</span>
      <span className="cursor-blink text-[#39FF14]">█</span>
    </div>
  );
};

// Main Dashboard Component
const Dashboard = () => {
  const { user, logout } = useAuth();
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
      if (error.response?.status === 401) return;
      toast.error("Failed to fetch servers");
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
      toast.success("Server added!");
      await fetchServers();
      setSelectedServerId(serverId);
    } catch (error) {
      toast.error(error.response?.data?.detail || "Failed to add server");
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteServer = async (serverId) => {
    try {
      await axios.delete(`${API}/servers/${serverId}`);
      toast.success("Server removed");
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
      if (selectedServerId) await fetchHistory(selectedServerId);
      setNextRefresh(Date.now() + 300000);
      toast.success("All servers refreshed");
    } catch (error) {
      toast.error("Failed to refresh");
    } finally {
      setIsRefreshing(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    toast.success("Logged out");
  };

  useEffect(() => {
    fetchServers();
    fetchSystemStatus();
  }, [fetchServers, fetchSystemStatus]);

  useEffect(() => {
    if (selectedServerId) fetchHistory(selectedServerId);
  }, [selectedServerId, fetchHistory]);

  useEffect(() => {
    const interval = setInterval(() => {
      fetchServers();
      if (selectedServerId) fetchHistory(selectedServerId);
      setNextRefresh(Date.now() + 300000);
    }, 300000);
    return () => clearInterval(interval);
  }, [fetchServers, fetchHistory, selectedServerId]);

  return (
    <div className="app-container min-h-screen">
      <div className="scanlines-overlay"></div>
      <Toaster theme="dark" toastOptions={{ style: { background: '#0A0A0A', border: '1px solid rgba(255, 176, 0, 0.6)', color: '#FFB000', borderRadius: '0' } }} />

      {showSearch && <PlayerSearchModal onClose={() => setShowSearch(false)} />}
      {playersServerId && <PlayersListModal serverId={playersServerId} onClose={() => setPlayersServerId(null)} />}
      {detailServerId && <ServerDetailModal serverId={detailServerId} onClose={() => setDetailServerId(null)} />}
      
      <Header systemStatus={systemStatus} lastRefresh={lastRefresh} onOpenSearch={() => setShowSearch(true)} user={user} onLogout={handleLogout} />
      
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
          <p>"THE EMPEROR PROTECTS"</p>
          <p className="text-[#A37000]">
            SERVERS: {systemStatus?.servers_monitored || 0} | SNAPSHOTS: {systemStatus?.total_snapshots || 0} | UPDATE: 5 MIN
          </p>
        </footer>
      </main>
    </div>
  );
};

// Main App Component
function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}

// App Router
const AppRouter = () => {
  const { user, loading } = useAuth();

  // Check for OAuth callback
  if (window.location.hash?.includes('session_id=')) {
    return <AuthCallback />;
  }
  
  // Check for /auth/callback path
  if (window.location.pathname === '/auth/callback') {
    return <AuthCallback />;
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-[#050505] flex items-center justify-center">
        <div className="scanlines-overlay"></div>
        <div className="wh40k-card text-center">
          <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
          <p className="mt-4 text-[#A37000]">INITIALIZING COGITATOR...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return <Dashboard />;
};

export default App;
