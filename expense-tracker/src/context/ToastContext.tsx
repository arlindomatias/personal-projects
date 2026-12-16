"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";

type ToastKind = "success" | "error" | "info";
interface Toast {
  id: number;
  kind: ToastKind;
  message: string;
  action?: { label: string; onClick: () => void };
}

interface ToastApi {
  toast: (message: string, opts?: { kind?: ToastKind; action?: Toast["action"]; duration?: number }) => void;
}

const ToastCtx = createContext<ToastApi | null>(null);

const STYLES: Record<ToastKind, { ring: string; icon: string; label: string }> = {
  success: { ring: "border-l-emerald-600", icon: "✓", label: "Success" },
  error: { ring: "border-l-red-600", icon: "!", label: "Error" },
  info: { ring: "border-l-brand-500", icon: "i", label: "Info" },
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);
  const timers = useRef(new Map<number, ReturnType<typeof setTimeout>>());

  const dismiss = useCallback((id: number) => {
    setToasts((t) => t.filter((x) => x.id !== id));
    const timer = timers.current.get(id);
    if (timer) clearTimeout(timer);
    timers.current.delete(id);
  }, []);

  const toast = useCallback<ToastApi["toast"]>(
    (message, opts = {}) => {
      const id = nextId.current++;
      setToasts((t) => [...t.slice(-3), { id, message, kind: opts.kind ?? "success", action: opts.action }]);
      timers.current.set(id, setTimeout(() => dismiss(id), opts.duration ?? (opts.action ? 6000 : 3500)));
    },
    [dismiss],
  );

  useEffect(() => {
    const map = timers.current;
    return () => map.forEach(clearTimeout);
  }, []);

  return (
    <ToastCtx.Provider value={{ toast }}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-4 z-[60] flex flex-col items-center gap-2 px-4 sm:bottom-6 sm:right-6 sm:left-auto sm:items-end"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            role={t.kind === "error" ? "alert" : "status"}
            className={`pointer-events-auto flex w-full max-w-sm animate-slide-up items-center gap-3 rounded-lg border border-l-4 border-slate-200 bg-white px-4 py-3 shadow-lg ${STYLES[t.kind].ring}`}
          >
            <span
              aria-label={STYLES[t.kind].label}
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-bold text-slate-700"
            >
              {STYLES[t.kind].icon}
            </span>
            <p className="flex-1 text-sm text-slate-800">{t.message}</p>
            {t.action && (
              <button
                onClick={() => {
                  t.action!.onClick();
                  dismiss(t.id);
                }}
                className="rounded-md px-2 py-1 text-sm font-semibold text-brand-600 hover:bg-brand-50"
              >
                {t.action.label}
              </button>
            )}
            <button onClick={() => dismiss(t.id)} aria-label="Dismiss" className="text-slate-400 hover:text-slate-600">
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastCtx);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}
