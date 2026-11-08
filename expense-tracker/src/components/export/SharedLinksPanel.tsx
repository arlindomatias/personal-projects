"use client";

import { useState } from "react";
import { useExport } from "@/context/ExportContext";
import { useToast } from "@/context/ToastContext";
import { relativeTime } from "@/lib/export/schedule";
import { QR_MAX_CHARS } from "@/lib/export/share";
import { TEMPLATE_BY_ID } from "@/lib/export/templates";
import { LiveBadge, QRCode, copyText, useNow } from "./primitives";

export default function SharedLinksPanel({ onCreate }: { onCreate: () => void }) {
  const { shares, forgetShare } = useExport();
  const { toast } = useToast();
  const [qrFor, setQrFor] = useState<string | null>(null);
  const now = useNow();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-gradient-to-r from-brand-50 to-violet-50 px-4 py-3">
        <p className="flex items-center gap-2 text-sm text-slate-700">
          <LiveBadge /> Each link carries its own snapshot in the URL fragment. Nothing is uploaded anywhere.
        </p>
        <button onClick={onCreate} className="btn-primary px-3 py-1.5 text-xs">
          + New link
        </button>
      </div>

      {shares.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
          No shared links yet. Pick <b>Share link</b> as a destination to create one.
        </div>
      ) : (
        <ul className="space-y-2">
          {shares.map((s) => {
            const expired = s.expiresAt !== null && new Date(s.expiresAt) < now;
            return (
              <li key={s.id} className="card p-4">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-xl" aria-hidden>
                    {TEMPLATE_BY_ID[s.template].icon}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">{s.title}</p>
                    <p className="text-xs text-slate-500">
                      Created {relativeTime(s.createdAt, now)} ·{" "}
                      {expired ? (
                        <span className="font-medium text-red-600">Expired</span>
                      ) : s.expiresAt ? (
                        <span>expires {relativeTime(s.expiresAt, now)}</span>
                      ) : (
                        "never expires"
                      )}
                      {s.redacted && " · descriptions hidden"}
                    </p>
                  </div>
                  <div className="flex gap-1">
                    <button
                      onClick={async () => toast((await copyText(s.url)) ? "Link copied" : "Clipboard unavailable")}
                      disabled={expired}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      Copy
                    </button>
                    <a href={s.url} target="_blank" rel="noreferrer" className="btn-secondary px-2.5 py-1.5 text-xs">
                      Open ↗
                    </a>
                    <button onClick={() => setQrFor(qrFor === s.id ? null : s.id)} className="btn-secondary px-2.5 py-1.5 text-xs" aria-expanded={qrFor === s.id}>
                      QR
                    </button>
                    <button onClick={() => forgetShare(s.id)} className="icon-btn hover:text-red-600" aria-label="Remove from list" title="Remove from this list">
                      ×
                    </button>
                  </div>
                </div>
                {qrFor === s.id && (
                  <div className="mt-3 flex justify-center border-t border-slate-100 pt-3">
                    {s.url.length <= QR_MAX_CHARS ? (
                      <QRCode text={s.url} size={180} />
                    ) : (
                      <p className="py-4 text-xs text-slate-500">This snapshot is too large for a QR code.</p>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-xs text-slate-400">
        Removing a link here only forgets it on this device. Because the data lives inside the link, it can&apos;t be revoked: anyone who has it keeps a
        copy. Expiry only tells the viewer page to stop showing it.
      </p>
    </div>
  );
}
