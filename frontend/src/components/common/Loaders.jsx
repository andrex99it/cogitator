import { RefreshCw } from "lucide-react";

export const Spinner = ({ className = "w-8 h-8" }) => (
  <RefreshCw className={`${className} animate-spin mx-auto text-[#FFB000]`} />
);

// Spinner card centered over the current view, used while a modal loads its data.
export const LoadingOverlay = () => (
  <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center">
    <div className="wh40k-card"><Spinner /></div>
  </div>
);

// Full page spinner card with an optional status line, used before the app renders.
export const LoadingScreen = ({ message }) => (
  <div className="min-h-screen bg-[#050505] flex items-center justify-center">
    <div className="scanlines-overlay"></div>
    <div className="wh40k-card text-center">
      <Spinner />
      {message && <p className="mt-4 text-[#A37000]">{message}</p>}
    </div>
  </div>
);
