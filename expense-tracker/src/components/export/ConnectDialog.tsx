"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useExport } from "@/context/ExportContext";
import { useToast } from "@/context/ToastContext";
import { DEST_BY_ID, defaultTarget } from "@/lib/export/destinations";
import type { DestinationId } from "@/lib/export/types";
import { DemoBadge, ServiceTile, Spinner } from "./primitives";

/** Simulated OAuth consent screen. Nothing leaves the browser; the "connection" is stored locally. */
export default function ConnectDialog({ id, onClose, onConnected }: { id: DestinationId; onClose: () => void; onConnected?: () => void }) {
  const d = DEST_BY_ID[id];
  const { connect } = useExport();
  const { toast } = useToast();
  const [account, setAccount] = useState("you@example.com");
  const [folder, setFolder] = useState(defaultTarget(id));
  const [phase, setPhase] = useState<"consent" | "authorizing">("consent");
  const valid = /^\S+@\S+\.\S+$/.test(account);

  const allow = async () => {
    setPhase("authorizing");
    await new Promise((r) => setTimeout(r, 1100));
    connect(id, account.trim(), d.kind === "storage" ? folder.trim() || defaultTarget(id) : undefined);
    toast(`${d.name} connected as ${account.trim()}`);
    onConnected?.();
    onClose();
  };

  return (
    <Modal title={`Connect ${d.name}`} onClose={phase === "authorizing" ? () => {} : onClose} size="sm">
      <div className="flex items-center justify-center gap-3 py-2">
        <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-500 text-lg font-bold text-white">S</span>
        <span className="flex gap-1 text-slate-300" aria-hidden>
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current [animation-delay:150ms]" />
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current [animation-delay:300ms]" />
        </span>
        <ServiceTile id={id} size={44} />
      </div>

      {phase === "authorizing" ? (
        <div className="flex flex-col items-center gap-3 py-8 text-sm text-slate-600" role="status">
          <Spinner className="h-6 w-6 text-brand-500" />
          Waiting for {d.name} to confirm…
        </div>
      ) : (
        <>
          <p className="mt-3 text-center text-sm text-slate-600">
            <b className="text-slate-900">Spendwise</b> wants to access your {d.name} account
          </p>
          <ul className="mt-4 space-y-2 rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
            {(d.scopes ?? []).map((s) => (
              <li key={s} className="flex gap-2">
                <span className="text-emerald-600" aria-hidden>
                  ✓
                </span>
                {s}
              </li>
            ))}
          </ul>

          <label className="mt-4 block text-xs font-medium text-slate-600">
            Account
            <input value={account} onChange={(e) => setAccount(e.target.value)} className={`input mt-1 ${valid ? "" : "input-error"}`} type="email" />
          </label>
          {d.kind === "storage" && (
            <label className="mt-3 block text-xs font-medium text-slate-600">
              Save exports to folder
              <input value={folder} onChange={(e) => setFolder(e.target.value)} className="input mt-1 font-mono" />
            </label>
          )}

          <div className="mt-4 flex items-start gap-2 rounded-lg bg-amber-50 p-2.5 text-xs text-amber-900">
            <DemoBadge />
            <span>Simulated sign-in. No credentials are requested and no data is sent to {d.name}.</span>
          </div>

          <div className="mt-5 flex gap-2">
            <button onClick={onClose} className="btn-secondary flex-1">
              Cancel
            </button>
            <button onClick={allow} disabled={!valid} className="btn-primary flex-1">
              Allow access
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}
