import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, AlertOctagon } from 'lucide-react';
import { cn } from '@/lib/cn';

export type ToastTone = 'info' | 'success' | 'warning' | 'error';

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  tone?: ToastTone;
}

interface ToastContextValue {
  pushToast: (toast: Omit<ToastItem, 'id'>) => void;
  dismissToast: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error('useToast must be used within ToastProvider');
  }
  return ctx;
}

const toneStyles: Record<ToastTone, string> = {
  info: 'border-[#BCD7F0] bg-[#E7F1FA] text-[#142B29]',
  success: 'border-[#BBE0BE] bg-[#E8F5E9] text-[#1E5622]',
  warning: 'border-[#F3D7A4] bg-[#FFF4E0] text-[#7D4A00]',
  error: 'border-[#F5C2BF] bg-[#FDECEA] text-[#9E1C1C]',
};

const toneIcons: Record<ToastTone, ReactNode> = {
  info: <Info className="h-4 w-4 text-[#1F6FB2] shrink-0" aria-hidden="true" />,
  success: <CheckCircle2 className="h-4 w-4 text-[#2E7D32] shrink-0" aria-hidden="true" />,
  warning: <AlertTriangle className="h-4 w-4 text-[#B26A00] shrink-0" aria-hidden="true" />,
  error: <AlertOctagon className="h-4 w-4 text-[#C62828] shrink-0" aria-hidden="true" />,
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback(
    (toast: Omit<ToastItem, 'id'>) => {
      const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { ...toast, id }]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id));
      }, 4500);
    },
    []
  );

  return (
    <ToastContext.Provider value={{ pushToast, dismissToast }}>
      {children}
      <div
        aria-live="polite"
        aria-label="Notifications"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2"
      >
        {toasts.map((toast) => {
          const tone = toast.tone ?? 'info';
          return (
            <div
              key={toast.id}
              role="status"
              className={cn(
                'pointer-events-auto flex items-start gap-2.5 rounded-lg border px-3.5 py-3 shadow-md',
                toneStyles[tone]
              )}
            >
              <div className="mt-0.5">{toneIcons[tone]}</div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold">{toast.title}</p>
                {toast.description ? (
                  <p className="mt-0.5 text-xs opacity-90">{toast.description}</p>
                ) : null}
              </div>
              <button
                type="button"
                onClick={() => dismissToast(toast.id)}
                aria-label="Dismiss notification"
                className="rounded p-0.5 opacity-70 hover:opacity-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29] cursor-pointer"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
