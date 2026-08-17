import { X } from "lucide-react";

// Scrollable full screen modal wrapper shared by the dashboard modals.
export const ModalShell = ({ maxWidth = "max-w-4xl", overlayClassName = "bg-black/95", children }) => (
  <div className={`fixed inset-0 ${overlayClassName} z-50 overflow-y-auto`}>
    <div className="min-h-screen p-4 sm:p-8">
      <div className={`${maxWidth} mx-auto`}>{children}</div>
    </div>
  </div>
);

export const ModalCloseButton = ({ onClose, testId }) => (
  <button onClick={onClose} className="wh40k-button p-2" data-testid={testId}>
    <X className="w-5 h-5" />
  </button>
);
