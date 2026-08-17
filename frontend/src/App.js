import { useState, useEffect, useCallback, createContext, useContext } from "react";
import "@/App.css";
import axios from "axios";
import { 
  Terminal, Skull, Activity, Database, Trash2, RefreshCw, Plus, Users, Server, Clock,
  Eye, X, Code, Globe, Shield, Cpu, Tag, Image, List, ChevronDown, ChevronUp, Copy, Check,
  UserCircle, Hash, Signal, Search, Gamepad2, Key, Monitor, Fingerprint, LogIn, LogOut, User, Mail, Lock, Settings, UserPlus
} from "lucide-react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { Toaster, toast } from "sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

axios.defaults.withCredentials = true;

function formatApiErrorDetail(detail) {
  if (detail == null) return "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e))).filter(Boolean).join(" ");
  if (detail && typeof detail.msg === "string") return detail.msg;
  return String(detail);
}

// Builds a user-facing message for a failed request while keeping the cause in the console
function describeRequestError(error, fallback) {
  console.error(fallback, error);
  const detail = error?.response?.data?.detail;
  if (detail != null) return `${fallback}: ${formatApiErrorDetail(detail)}`;
  if (error?.response?.status) return `${fallback}: HTTP ${error.response.status}`;
  if (error?.message) return `${fallback}: ${error.message}`;
  return fallback;
}

// Auth Context
const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const checkAuth = useCallback(async () => {
    if (window.location.hash?.includes('session_id=')) {
      setLoading(false);
      return;
    }
    try {
      const response = await axios.get(`${API}/auth/me`);
      setUser(response.data);
    } catch (error) {
      setUser(null);
      const status = error?.response?.status;
      // A 401 simply means "not logged in"; anything else is a real failure worth surfacing
      if (status !== 401) {
        toast.error(describeRequestError(error, "Could not verify your session"));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { checkAuth(); }, [checkAuth]);

  const login = async (email, password) => {
    const response = await axios.post(`${API}/auth/login`, { email, password });
    setUser(response.data);
    return response.data;
  };

  const logout = async () => {
    try {
      await axios.post(`${API}/auth/logout`);
    } catch (error) {
      toast.error(describeRequestError(error, "Logout failed on the server, clearing local session"));
    } finally {
      setUser(null);
    }
  };

  const googleLogin = () => {
    const redirectUrl = window.location.origin + '/auth/callback';
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  const handleGoogleCallback = async (sessionId) => {
    const response = await axios.post(`${API}/auth/google/callback`, { session_id: sessionId });
    setUser(response.data);
    return response.data;
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, googleLogin, handleGoogleCallback, checkAuth }}>
      {children}
    </AuthContext.Provider>
  );
};

// Auth Callback Component
const AuthCallback = () => {
  const { handleGoogleCallback } = useAuth();

  useEffect(() => {
    const processCallback = async () => {
      const hash = window.location.hash;
      const sessionIdMatch = hash.match(/session_id=([^&]+)/);
      
      if (sessionIdMatch) {
        try {
          await handleGoogleCallback(sessionIdMatch[1]);
          window.location.href = '/';
        } catch (error) {
          toast.error(describeRequestError(error, 'Authentication failed'));
          setTimeout(() => { window.location.href = '/'; }, 2000);
        }
      } else {
        window.location.href = '/';
      }
    };
    processCallback();
  }, [handleGoogleCallback]);

  return (
    <div className="min-h-screen bg-[#050505] flex items-center justify-center">
      <div className="scanlines-overlay"></div>
      <div className="wh40k-card text-center">
        <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
        <p className="mt-4 text-[#A37000]">PROCESSING AUTHENTICATION...</p>
      </div>
    </div>
  );
};

// Login Page Component (No registration - admin only)
const LoginPage = () => {
  const { login, googleLogin } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      await login(email, password);
      toast.success("Login successful!");
    } catch (err) {
      setError(describeRequestError(err, "Login failed"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#050505] flex items-center justify-center p-4">
      <div className="scanlines-overlay"></div>
      
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Skull className="w-16 h-16 mx-auto text-[#FFB000] mb-4" />
          <h1 className="text-3xl font-terminal text-glow-strong uppercase">COGITATOR TERMINAL</h1>
          <p className="text-sm text-[#A37000] tracking-[0.2em] mt-2">FIVEM UPLINK AUTHENTICATION</p>
        </div>

        <div className="wh40k-card">
          <h2 className="text-xl font-terminal text-glow text-center mb-6 uppercase">ACCESS TERMINAL</h2>

          {error && (
            <div className="mb-4 p-3 bg-[#D32F2F]/20 border border-[#D32F2F] text-[#D32F2F] text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="form-label block mb-1">
                <Mail className="w-4 h-4 inline mr-2" />EMAIL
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
                <Lock className="w-4 h-4 inline mr-2" />PASSWORD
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
                <><RefreshCw className="w-5 h-5 animate-spin" />PROCESSING...</>
              ) : (
                <><LogIn className="w-5 h-5" />ACCESS TERMINAL</>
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

          <p className="text-center text-xs text-[#4A3300] mt-6">
            Contact an administrator to create an account
          </p>
        </div>
      </div>
    </div>
  );
};

// Admin Panel Modal
const AdminPanelModal = ({ onClose }) => {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newUser, setNewUser] = useState({ email: "", name: "", password: "", role: "user", auth_provider: "email" });
  const [creating, setCreating] = useState(false);

  const fetchUsers = async () => {
    try {
      const response = await axios.get(`${API}/admin/users`);
      setUsers(response.data);
    } catch (error) {
      toast.error(describeRequestError(error, "Failed to fetch users"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchUsers(); }, []);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setCreating(true);
    try {
      await axios.post(`${API}/admin/users`, newUser);
      toast.success("User created successfully!");
      setNewUser({ email: "", name: "", password: "", role: "user", auth_provider: "email" });
      setShowCreateForm(false);
      fetchUsers();
    } catch (error) {
      toast.error(describeRequestError(error, "Failed to create user"));
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteUser = async (userId, email) => {
    if (!window.confirm(`Delete user ${email}?`)) return;
    try {
      await axios.delete(`${API}/admin/users/${userId}`);
      toast.success("User deleted");
      fetchUsers();
    } catch (error) {
      toast.error(describeRequestError(error, "Failed to delete user"));
    }
  };

  const handleChangeRole = async (userId, newRole) => {
    try {
      await axios.put(`${API}/admin/users/${userId}/role?role=${newRole}`);
      toast.success("Role updated");
      fetchUsers();
    } catch (error) {
      toast.error(describeRequestError(error, "Failed to update role"));
    }
  };

  return (
    <div className="fixed inset-0 bg-black/95 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-4xl mx-auto">
          <div className="wh40k-card mb-6">
            <div className="flex justify-between items-center">
              <div className="flex items-center gap-3">
                <Settings className="w-8 h-8 text-[#FFB000]" />
                <div>
                  <h2 className="text-2xl font-terminal text-glow uppercase">ADMIN PANEL</h2>
                  <p className="text-xs text-[#A37000]">Manage users and permissions</p>
                </div>
              </div>
              <button onClick={onClose} className="wh40k-button p-2" data-testid="close-admin-modal">
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Create User Form */}
          <div className="wh40k-card mb-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-terminal text-glow uppercase flex items-center gap-2">
                <UserPlus className="w-5 h-5" />CREATE NEW USER
              </h3>
              <button
                onClick={() => setShowCreateForm(!showCreateForm)}
                className="wh40k-button text-xs"
              >
                {showCreateForm ? 'CANCEL' : 'NEW USER'}
              </button>
            </div>

            {showCreateForm && (
              <form onSubmit={handleCreateUser} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="form-label block mb-1">EMAIL</label>
                    <input
                      type="email"
                      value={newUser.email}
                      onChange={(e) => setNewUser(prev => ({ ...prev, email: e.target.value }))}
                      className="wh40k-input w-full"
                      required
                    />
                  </div>
                  <div>
                    <label className="form-label block mb-1">NAME</label>
                    <input
                      type="text"
                      value={newUser.name}
                      onChange={(e) => setNewUser(prev => ({ ...prev, name: e.target.value }))}
                      className="wh40k-input w-full"
                      required
                    />
                  </div>
                  <div>
                    <label className="form-label block mb-1">AUTH TYPE</label>
                    <select
                      value={newUser.auth_provider}
                      onChange={(e) => setNewUser(prev => ({ ...prev, auth_provider: e.target.value }))}
                      className="wh40k-input w-full bg-[#050505]"
                    >
                      <option value="email">Email + Password</option>
                      <option value="google">Google OAuth</option>
                    </select>
                  </div>
                  {newUser.auth_provider === "email" && (
                    <div>
                      <label className="form-label block mb-1">PASSWORD</label>
                      <input
                        type="password"
                        value={newUser.password}
                        onChange={(e) => setNewUser(prev => ({ ...prev, password: e.target.value }))}
                        className="wh40k-input w-full"
                        required={newUser.auth_provider === "email"}
                      />
                    </div>
                  )}
                  <div>
                    <label className="form-label block mb-1">ROLE</label>
                    <select
                      value={newUser.role}
                      onChange={(e) => setNewUser(prev => ({ ...prev, role: e.target.value }))}
                      className="wh40k-input w-full bg-[#050505]"
                    >
                      <option value="user">User</option>
                      <option value="admin">Admin</option>
                    </select>
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={creating}
                  className="wh40k-button flex items-center gap-2"
                >
                  {creating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <UserPlus className="w-4 h-4" />}
                  {creating ? 'CREATING...' : 'CREATE USER'}
                </button>
              </form>
            )}
          </div>

          {/* Users List */}
          <div className="wh40k-card">
            <h3 className="text-lg font-terminal text-glow uppercase mb-4 flex items-center gap-2">
              <Users className="w-5 h-5" />REGISTERED USERS [{users.length}]
            </h3>

            {loading ? (
              <div className="text-center py-8">
                <RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="wh40k-table w-full">
                  <thead>
                    <tr>
                      <th>EMAIL</th>
                      <th>NAME</th>
                      <th>ROLE</th>
                      <th>AUTH</th>
                      <th>CREATED</th>
                      <th>ACTIONS</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((user) => (
                      <tr key={user.id}>
                        <td className="text-[#FFB000]">{user.email}</td>
                        <td className="text-[#A37000]">{user.name}</td>
                        <td>
                          <select
                            value={user.role}
                            onChange={(e) => handleChangeRole(user.id, e.target.value)}
                            className="bg-transparent border border-[rgba(255,176,0,0.3)] text-[#FFB000] text-xs px-2 py-1"
                          >
                            <option value="user">user</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>
                        <td className="text-xs text-[#A37000]">{user.auth_provider || 'email'}</td>
                        <td className="text-xs text-[#4A3300]">
                          {user.created_at ? new Date(user.created_at).toLocaleDateString() : '-'}
                        </td>
                        <td>
                          <button
                            onClick={() => handleDeleteUser(user.id, user.email)}
                            className="wh40k-button-danger p-1"
                            title="Delete user"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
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
const Header = ({ systemStatus, lastRefresh, onOpenSearch, onOpenAdmin, user, onLogout }) => {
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
            <div className="sm:hidden"><Skull className="w-8 h-8 text-[#FFB000]" /></div>
            <div>
              <h1 className="text-2xl sm:text-4xl text-glow-strong font-terminal">COGITATOR TERMINAL</h1>
              <p className="text-xs sm:text-sm text-[#A37000] tracking-[0.2em] uppercase">v.40.000 // FIVEM UPLINK</p>
            </div>
          </div>
          <div className="flex flex-col items-end gap-1">
            <div className="flex items-center gap-2">
              <button onClick={onOpenSearch} className="wh40k-button flex items-center gap-2 text-xs" data-testid="open-search-btn">
                <Search className="w-4 h-4" />CERCA
              </button>
              {user?.role === 'admin' && (
                <button onClick={onOpenAdmin} className="wh40k-button flex items-center gap-2 text-xs" data-testid="open-admin-btn">
                  <Settings className="w-4 h-4" />ADMIN
                </button>
              )}
              <button onClick={onLogout} className="wh40k-button-danger flex items-center gap-2 text-xs" data-testid="logout-btn">
                <LogOut className="w-4 h-4" />
              </button>
            </div>
            <div className="flex items-center gap-2 text-xs text-[#A37000] mt-2">
              <UserCircle className="w-4 h-4" />
              <span>{user?.name || user?.email}</span>
              {user?.role === 'admin' && <span className="bg-[#FFB000] text-[#050505] px-1 text-[10px] uppercase">ADMIN</span>}
            </div>
            <div className="flex items-center gap-2 text-xs text-[#A37000]">
              <Terminal className="w-4 h-4" />
              <span className="font-code">{time.toLocaleTimeString()}</span>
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
    if (serverId.trim()) { onAddServer(serverId.trim()); setServerId(""); }
  };

  return (
    <div className="wh40k-card">
      <div className="flex items-center gap-2 mb-4">
        <Plus className="w-5 h-5 text-[#FFB000]" />
        <h3 className="text-lg font-terminal text-glow uppercase">ADD SERVER</h3>
      </div>
      <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-4">
        <div className="flex-1">
          <input type="text" value={serverId} onChange={(e) => setServerId(e.target.value)} placeholder="Server ID (e.g., p4dray)" className="wh40k-input w-full" disabled={isLoading} />
        </div>
        <button type="submit" className="wh40k-button flex items-center justify-center gap-2" disabled={isLoading || !serverId.trim()}>
          {isLoading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Terminal className="w-4 h-4" />}
          {isLoading ? 'PROCESSING...' : 'EXECUTE'}
        </button>
      </form>
    </div>
  );
};

// Player Search Modal
const PlayerSearchModal = ({ onClose }) => {
  const [searchParams, setSearchParams] = useState({ discord: "", xbox: "", steam: "", steam_name: "", license: "", fivem: "", hwid: "" });
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState(null);

  const handleSearch = async () => {
    const hasQuery = Object.values(searchParams).some(v => v.trim() !== "");
    if (!hasQuery) { toast.error("Inserisci almeno un identificatore"); return; }
    setSearching(true); setResults(null);
    try {
      const response = await axios.post(`${API}/search/players`, searchParams);
      setResults(response.data);
      if (response.data.total_matches === 0) toast.info(`Nessun risultato su ${response.data.total_servers_scanned} server`);
      else toast.success(`Trovati ${response.data.total_matches} risultati!`);
      const failed = response.data.failed_servers || [];
      if (failed.length > 0) toast.warning(`${failed.length} server non interrogabili: ${failed.map(f => f.server_id).join(", ")}`);
    } catch (error) { toast.error(describeRequestError(error, "Errore durante la ricerca")); }
    finally { setSearching(false); }
  };

  const SearchField = ({ icon: Icon, field, placeholder }) => (
    <div className="flex items-center gap-3 bg-[#050505] border border-[rgba(255,176,0,0.3)] p-3">
      <Icon className="w-5 h-5 text-[#FFB000] flex-shrink-0" />
      <input type="text" value={searchParams[field]} onChange={(e) => setSearchParams(prev => ({ ...prev, [field]: e.target.value }))} placeholder={placeholder} className="bg-transparent border-none outline-none text-[#FFB000] w-full placeholder-[#4A3300]" />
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
                <h2 className="text-2xl font-terminal text-glow uppercase">RICERCA PLAYER</h2>
              </div>
              <button onClick={onClose} className="wh40k-button p-2"><X className="w-5 h-5" /></button>
            </div>
          </div>

          <div className="wh40k-card mb-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <SearchField icon={Hash} field="discord" placeholder="Discord ID" />
              <SearchField icon={Gamepad2} field="xbox" placeholder="Xbox/Live" />
              <SearchField icon={Monitor} field="steam" placeholder="Steam Hex" />
              <SearchField icon={User} field="steam_name" placeholder="Steam Name" />
              <SearchField icon={Key} field="license" placeholder="License" />
              <SearchField icon={UserCircle} field="fivem" placeholder="FiveM ID" />
              <SearchField icon={Cpu} field="hwid" placeholder="HWID" />
            </div>
            <div className="flex gap-4 mt-6">
              <button onClick={handleSearch} disabled={searching} className="wh40k-button flex-1 py-3 flex items-center justify-center gap-2">
                {searching ? <RefreshCw className="w-5 h-5 animate-spin" /> : <Search className="w-5 h-5" />}
                {searching ? 'SCANNING...' : 'CERCA'}
              </button>
              <button onClick={() => { setSearchParams({ discord: "", xbox: "", steam: "", steam_name: "", license: "", fivem: "", hwid: "" }); setResults(null); }} className="wh40k-button-danger px-6">
                <Trash2 className="w-5 h-5" />
              </button>
            </div>
          </div>

          {results && (
            <div className="wh40k-card">
              <h3 className="text-lg font-terminal text-glow uppercase mb-4">RISULTATI [{results.total_matches}]</h3>
              {results.total_matches === 0 ? (
                <div className="text-center py-8 text-[#4A3300]">NESSUN RISULTATO</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="wh40k-table w-full">
                    <thead><tr><th>SERVER</th><th>PLAYER</th><th>ID</th><th>PING</th><th>MATCH</th></tr></thead>
                    <tbody>
                      {results.results.map((r, i) => (
                        <tr key={i}>
                          <td><div className="text-[#FFB000] truncate max-w-[150px]">{r.server_name}</div><div className="text-xs text-[#4A3300]">{r.server_id}</div></td>
                          <td className="text-glow">{r.player_name}</td>
                          <td className="text-[#A37000]">{r.player_id}</td>
                          <td className={r.ping < 80 ? 'status-online' : 'status-warning'}>{r.ping}ms</td>
                          <td><div className="flex flex-wrap gap-1">{r.matched_fields.map((f, j) => <span key={j} className="bg-[#39FF14]/20 text-[#39FF14] text-xs px-1">{f}</span>)}</div></td>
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
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");

  useEffect(() => {
    axios.get(`${API}/servers/${serverId}/players`)
      .then(r => setData(r.data))
      .catch(e => toast.error(describeRequestError(e, "Failed to load players")))
      .finally(() => setLoading(false));
  }, [serverId]);

  if (loading) return <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center"><div className="wh40k-card"><RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" /></div></div>;

  const players = (data?.players || []).filter(p => p.name?.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="fixed inset-0 bg-black/95 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-[1800px] mx-auto">
          <div className="wh40k-card mb-4">
            <div className="flex justify-between items-start">
              <div><h2 className="text-2xl font-terminal text-glow uppercase flex items-center gap-3"><Users className="w-8 h-8" />PLAYERS</h2><p className="text-xs text-[#A37000]">{serverId}</p></div>
              <button onClick={onClose} className="wh40k-button p-2"><X className="w-5 h-5" /></button>
            </div>
            <input type="text" value={search} onChange={e => setSearch(e.target.value)} placeholder="Search..." className="wh40k-input w-full mt-4" />
          </div>
          <div className="wh40k-card">
            <table className="wh40k-table w-full">
              <thead><tr><th>ID</th><th>NAME</th><th>PING</th><th>DISCORD</th><th>STEAM</th><th>LICENSE</th></tr></thead>
              <tbody>
                {players.map((p, i) => (
                  <tr key={i}>
                    <td className="text-[#FFB000]">{p.id}</td>
                    <td className="text-glow">{p.name}</td>
                    <td className={p.ping < 80 ? 'status-online' : 'status-warning'}><Signal className="w-3 h-3 inline" /> {p.ping}ms</td>
                    <td className="text-xs">{p.discord || '-'}</td>
                    <td className="text-xs">{p.steam || '-'}</td>
                    <td className="text-xs">{p.license || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

// Server Detail Modal
const ServerDetailModal = ({ serverId, onClose }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showRaw, setShowRaw] = useState(false);
  const [sections, setSections] = useState({ basic: true, identifiers: true, project: true, technical: true, resources: false });

  useEffect(() => {
    axios.get(`${API}/servers/${serverId}/full`)
      .then(r => setData(r.data))
      .catch(e => toast.error(describeRequestError(e, "Failed to load server details")))
      .finally(() => setLoading(false));
  }, [serverId]);

  if (loading) return <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center"><div className="wh40k-card"><RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" /></div></div>;

  const d = data?.extracted_data || {};
  const raw = data?.raw_api_response || {};
  const toggle = (s) => setSections(p => ({ ...p, [s]: !p[s] }));
  const Section = ({ title, icon: I, id, children }) => (
    <div className="wh40k-card">
      <button onClick={() => toggle(id)} className="flex items-center justify-between w-full py-2 border-b border-[rgba(255,176,0,0.3)]">
        <div className="flex items-center gap-2"><I className="w-4 h-4 text-[#FFB000]" /><span className="text-sm font-terminal text-glow uppercase">{title}</span></div>
        {sections[id] ? <ChevronUp className="w-4 h-4 text-[#A37000]" /> : <ChevronDown className="w-4 h-4 text-[#A37000]" />}
      </button>
      {sections[id] && <div className="pt-2">{children}</div>}
    </div>
  );
  const Row = ({ l, v }) => <div className="flex justify-between py-1 border-b border-[rgba(255,176,0,0.1)]"><span className="text-xs text-[#A37000] uppercase">{l}</span><span className="text-xs text-[#FFB000]">{v || 'N/A'}</span></div>;

  return (
    <div className="fixed inset-0 bg-black/90 z-50 overflow-y-auto">
      <div className="min-h-screen p-4 sm:p-8">
        <div className="max-w-4xl mx-auto">
          <div className="wh40k-card mb-4">
            <div className="flex justify-between items-start">
              <div><h2 className="text-2xl font-terminal text-glow uppercase">{d.hostname_clean || serverId}</h2><p className="text-xs text-[#A37000]">{serverId}</p></div>
              <button onClick={onClose} className="wh40k-button p-2"><X className="w-5 h-5" /></button>
            </div>
            <div className="grid grid-cols-4 gap-4 mt-4">
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]"><div className="text-2xl font-terminal text-[#39FF14]">{d.clients || 0}</div><div className="text-xs text-[#A37000]">ONLINE</div></div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]"><div className="text-2xl font-terminal text-[#FFB000]">{d.sv_maxclients || 0}</div><div className="text-xs text-[#A37000]">MAX</div></div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]"><div className="text-2xl font-terminal text-[#FFB000]">{d.resources_count || 0}</div><div className="text-xs text-[#A37000]">RESOURCES</div></div>
              <div className="text-center p-3 bg-[#050505] border border-[rgba(255,176,0,0.3)]"><div className="text-lg font-terminal text-[#FFB000]">{d.onesync_enabled === 'true' ? 'ON' : 'OFF'}</div><div className="text-xs text-[#A37000]">ONESYNC</div></div>
            </div>
          </div>
          <div className="flex gap-2 mb-4">
            <button onClick={() => setShowRaw(false)} className={`wh40k-button flex-1 ${!showRaw ? 'bg-[#FFB000] text-[#050505]' : ''}`}><Eye className="w-4 h-4 inline mr-2" />FORMATTED</button>
            <button onClick={() => setShowRaw(true)} className={`wh40k-button flex-1 ${showRaw ? 'bg-[#FFB000] text-[#050505]' : ''}`}><Code className="w-4 h-4 inline mr-2" />RAW</button>
          </div>
          {showRaw ? (
            <div className="wh40k-card"><pre className="bg-[#050505] p-4 overflow-auto text-xs text-[#A37000] max-h-[600px]">{JSON.stringify(raw, null, 2)}</pre></div>
          ) : (
            <div className="space-y-4">
              <Section title="Basic" icon={Server} id="basic"><Row l="Hostname" v={d.hostname_clean} /><Row l="Endpoint" v={d.endpoint} /><Row l="Game Type" v={d.gametype} /><Row l="Map" v={d.mapname} /></Section>
              <Section title="Identifiers" icon={Shield} id="identifiers"><Row l="Discord" v={d.discord} /><Row l="License" v={d.license_id} /><Row l="XBL" v={d.xbl} /></Section>
              <Section title="Project" icon={Globe} id="project"><Row l="Name" v={d.project_name} /><Row l="Description" v={d.project_desc} /><Row l="Tags" v={d.tags} /></Section>
              <Section title="Technical" icon={Cpu} id="technical"><Row l="OneSync" v={d.onesync_enabled} /><Row l="Build" v={d.sv_enforceGameBuild} /><Row l="txAdmin" v={d.txAdmin_version} /></Section>
              <Section title={`Resources (${d.resources_count || 0})`} icon={List} id="resources">
                <div className="flex flex-wrap gap-1 max-h-[200px] overflow-y-auto">{(d.resources || []).map((r, i) => <span key={i} className="text-xs bg-[#050505] border border-[rgba(255,176,0,0.3)] px-2 py-1 text-[#A37000]">{r}</span>)}</div>
              </Section>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// Server Table
const ServerTable = ({ servers, onDelete, onRefresh, onSelectServer, onViewDetails, onViewPlayers, selectedServerId, isRefreshing }) => {
  if (servers.length === 0) return <div className="empty-state"><Database className="w-12 h-12 mx-auto mb-4 text-[#4A3300]" /><p className="text-[#A37000]">NO SERVERS</p></div>;

  return (
    <div className="wh40k-card">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-terminal text-glow uppercase flex items-center gap-2"><Server className="w-5 h-5" />SERVERS [{servers.length}]</h3>
        <button onClick={onRefresh} className="wh40k-button flex items-center gap-2 text-xs" disabled={isRefreshing}>
          <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />{isRefreshing ? 'UPLINKING...' : 'REFRESH'}
        </button>
      </div>
      <div className="overflow-x-auto">
        <table className="wh40k-table">
          <thead><tr><th>NAME</th><th>DISCORD</th><th>LICENSE</th><th>PLAYERS</th><th>MAX</th><th>STATUS</th><th>ACTIONS</th></tr></thead>
          <tbody>
            {servers.map(s => (
              <tr key={s.id} className={`cursor-pointer ${selectedServerId === s.server_id ? 'bg-[#111]' : ''}`} onClick={() => onSelectServer(s.server_id)}>
                <td className="text-glow font-terminal max-w-[200px] truncate">{s.name || 'N/A'}</td>
                <td className="text-[#A37000] max-w-[100px] truncate">{s.discord || 'N/A'}</td>
                <td className="text-[#A37000] text-xs max-w-[80px] truncate">{s.license_id || 'N/A'}</td>
                <td className={s.players > 0 ? 'status-online' : 'text-[#A37000]'}><Users className="w-3 h-3 inline" /> {s.players || 0}</td>
                <td className="text-[#A37000]">{s.max_players || 0}</td>
                <td><span className={`text-xs ${s.status === 'online' ? 'status-online' : 'status-warning'}`}>{s.status || 'UNKNOWN'}</span></td>
                <td>
                  <div className="flex gap-1">
                    <button onClick={e => { e.stopPropagation(); onViewPlayers(s.server_id); }} className="wh40k-button p-1"><Users className="w-4 h-4" /></button>
                    <button onClick={e => { e.stopPropagation(); onViewDetails(s.server_id); }} className="wh40k-button p-1"><Eye className="w-4 h-4" /></button>
                    <button onClick={e => { e.stopPropagation(); onDelete(s.server_id); }} className="wh40k-button-danger p-1"><Trash2 className="w-4 h-4" /></button>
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
  if (!serverId || history.length === 0) return (
    <div className="wh40k-card">
      <h3 className="text-lg font-terminal text-glow uppercase flex items-center gap-2 mb-4"><Activity className="w-5 h-5" />TREND</h3>
      <div className="h-[200px] flex items-center justify-center text-[#4A3300]">{!serverId ? 'SELECT A SERVER' : 'NO DATA'}</div>
    </div>
  );

  const chartData = history.map(s => ({ time: new Date(s.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }), players: s.players }));

  return (
    <div className="wh40k-card">
      <h3 className="text-lg font-terminal text-glow uppercase flex items-center gap-2 mb-4"><Activity className="w-5 h-5" />POPULATION TREND <span className="text-xs text-[#4A3300]">{serverId}</span></h3>
      <div className="h-[250px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,176,0,0.1)" />
            <XAxis dataKey="time" stroke="#A37000" tick={{ fill: '#A37000', fontSize: 10 }} />
            <YAxis stroke="#A37000" tick={{ fill: '#A37000', fontSize: 10 }} />
            <Tooltip contentStyle={{ background: '#0A0A0A', border: '1px solid rgba(255,176,0,0.6)' }} />
            <Line type="monotone" dataKey="players" stroke="#FFB000" strokeWidth={2} dot={{ fill: '#FFB000', r: 3 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

// Auto Refresh
const AutoRefreshIndicator = ({ nextRefresh }) => {
  const [countdown, setCountdown] = useState(300);
  useEffect(() => {
    const t = setInterval(() => setCountdown(Math.max(0, Math.floor((nextRefresh - Date.now()) / 1000))), 1000);
    return () => clearInterval(t);
  }, [nextRefresh]);
  return (
    <div className="flex items-center gap-2 text-xs text-[#A37000]">
      <Clock className="w-4 h-4" />AUTO-UPLINK: <span className="font-code text-[#FFB000]">{String(Math.floor(countdown / 60)).padStart(2, '0')}:{String(countdown % 60).padStart(2, '0')}</span>
      <span className="cursor-blink text-[#39FF14]">█</span>
    </div>
  );
};

// Dashboard
const Dashboard = () => {
  const { user, logout } = useAuth();
  const [servers, setServers] = useState([]);
  const [systemStatus, setSystemStatus] = useState(null);
  const [selectedServerId, setSelectedServerId] = useState(null);
  const [detailServerId, setDetailServerId] = useState(null);
  const [playersServerId, setPlayersServerId] = useState(null);
  const [showSearch, setShowSearch] = useState(false);
  const [showAdmin, setShowAdmin] = useState(false);
  const [history, setHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [nextRefresh, setNextRefresh] = useState(Date.now() + 300000);

  const fetchServers = useCallback(async () => {
    try { const r = await axios.get(`${API}/servers`); setServers(r.data); } catch (e) { if (e.response?.status !== 401) toast.error(describeRequestError(e, "Failed to fetch servers")); }
  }, []);

  const fetchStatus = useCallback(async () => {
    try { const r = await axios.get(`${API}/system/status`); setSystemStatus(r.data); }
    catch (e) { if (e.response?.status !== 401) toast.error(describeRequestError(e, "Failed to fetch system status")); }
  }, []);

  const fetchHistory = useCallback(async (id) => {
    if (!id) return;
    try { const r = await axios.get(`${API}/servers/${id}/history`); setHistory(r.data); }
    catch (e) { if (e.response?.status !== 401) toast.error(describeRequestError(e, "Failed to fetch server history")); }
  }, []);

  useEffect(() => { fetchServers(); fetchStatus(); }, [fetchServers, fetchStatus]);
  useEffect(() => { if (selectedServerId) fetchHistory(selectedServerId); }, [selectedServerId, fetchHistory]);
  useEffect(() => {
    const i = setInterval(() => { fetchServers(); if (selectedServerId) fetchHistory(selectedServerId); setNextRefresh(Date.now() + 300000); }, 300000);
    return () => clearInterval(i);
  }, [fetchServers, fetchHistory, selectedServerId]);

  const handleAdd = async (id) => {
    setIsLoading(true);
    try { await axios.post(`${API}/servers`, { server_id: id }); toast.success("Server added!"); fetchServers(); setSelectedServerId(id); }
    catch (e) { toast.error(describeRequestError(e, "Failed to add server")); }
    finally { setIsLoading(false); }
  };

  const handleDelete = async (id) => {
    try { await axios.delete(`${API}/servers/${id}`); toast.success("Removed"); fetchServers(); if (selectedServerId === id) { setSelectedServerId(null); setHistory([]); } }
    catch (e) { toast.error(describeRequestError(e, "Failed to remove server")); }
  };

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      const r = await axios.post(`${API}/servers/refresh-all`);
      fetchServers();
      if (selectedServerId) fetchHistory(selectedServerId);
      setNextRefresh(Date.now() + 300000);
      const failed = r.data?.failed_servers || [];
      if (failed.length > 0) toast.warning(`Refreshed, ${failed.length} server(s) failed: ${failed.join(", ")}`);
      else toast.success("Refreshed");
    }
    catch (e) { toast.error(describeRequestError(e, "Failed to refresh servers")); }
    finally { setIsRefreshing(false); }
  };

  return (
    <div className="app-container min-h-screen">
      <div className="scanlines-overlay"></div>
      {showSearch && <PlayerSearchModal onClose={() => setShowSearch(false)} />}
      {showAdmin && <AdminPanelModal onClose={() => setShowAdmin(false)} />}
      {playersServerId && <PlayersListModal serverId={playersServerId} onClose={() => setPlayersServerId(null)} />}
      {detailServerId && <ServerDetailModal serverId={detailServerId} onClose={() => setDetailServerId(null)} />}
      
      <Header systemStatus={systemStatus} onOpenSearch={() => setShowSearch(true)} onOpenAdmin={() => setShowAdmin(true)} user={user} onLogout={logout} />
      
      <main className="max-w-[1600px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <div className="flex justify-end"><AutoRefreshIndicator nextRefresh={nextRefresh} /></div>
        <ServerAddForm onAddServer={handleAdd} isLoading={isLoading} />
        <ServerTable servers={servers} onDelete={handleDelete} onRefresh={handleRefresh} onSelectServer={setSelectedServerId} onViewDetails={setDetailServerId} onViewPlayers={setPlayersServerId} selectedServerId={selectedServerId} isRefreshing={isRefreshing} />
        <HistoryChart serverId={selectedServerId} history={history} />
        <footer className="wh40k-card text-center text-xs text-[#4A3300]">"THE EMPEROR PROTECTS" | SERVERS: {systemStatus?.servers_monitored || 0} | SNAPSHOTS: {systemStatus?.total_snapshots || 0}</footer>
      </main>
    </div>
  );
};

// App Router
const AppRouter = () => {
  const { user, loading } = useAuth();
  if (window.location.hash?.includes('session_id=') || window.location.pathname === '/auth/callback') return <AuthCallback />;
  if (loading) return <div className="min-h-screen bg-[#050505] flex items-center justify-center"><div className="scanlines-overlay"></div><div className="wh40k-card"><RefreshCw className="w-8 h-8 animate-spin mx-auto text-[#FFB000]" /><p className="mt-4 text-[#A37000]">INITIALIZING...</p></div></div>;
  if (!user) return <LoginPage />;
  return <Dashboard />;
};

function App() {
  return (
    <AuthProvider>
      {/* Mounted at the root so errors raised before/outside the dashboard are still shown */}
      <Toaster theme="dark" toastOptions={{ style: { background: '#0A0A0A', border: '1px solid rgba(255, 176, 0, 0.6)', color: '#FFB000', borderRadius: '0' } }} />
      <AppRouter />
    </AuthProvider>
  );
}

export default App;
