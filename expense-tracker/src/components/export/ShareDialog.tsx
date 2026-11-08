"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useExport } from "@/context/ExportContext";
import { useToast } from "@/context/ToastContext";
import { EXPIRY_OPTIONS, QR_MAX_CHARS } from "@/lib/export/share";
import { TEMPLATE_BY_ID } from "@/lib/export/templates";
import type { ExportScope, TemplateId } from "@/lib/export/types";
import { RedactToggle } from "./ScopeControls";
import { LiveBadge, QRCode, Spinner, copyText } from "./primitives";

interface Props {
  template: TemplateId;
  scope: ExportScope;
  periodLabel: string;
  onClose: () => void;
}

export default function ShareDialog({ template, scope, periodLabel, onClose }: Props) {
  const { run } = useExport();
  const { toast } = useToast();
  const def = TEMPLATE_BY_ID[template];
  const [expiry, setExpiry] = useState<string>("7d");
  // Default to hiding descriptions when sharing: the safer choice for a link that can't be revoked.
  const [redact, setRedact] = useState(scope.redact ?? def.hasDescriptions);
  const [busy, setBusy] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [showQR, setShowQR] = useState(false);
  const expiryOpt = EXPIRY_OPTIONS.find((o) => o.id === expiry)!;

  const create = async () => {
    setBusy(true);
    const res = await run({ ...scope, redact, template, format: "html", destination: "link", trigger: "manual", expiry });
    setBusy(false);
    if (res?.url) setUrl(res.url);
  };

  const copy = async () => {
    if (url && (await copyText(url))) toast("Link copied to clipboard");
    else toast("Couldn't access the clipboard. Select the link and copy it manually.", { kind: "error" });
  };

  const nativeShare = async () => {
    try {
      await navigator.share({ title: `Spendwise · ${def.name}`, url: url! });
    } catch {
      /* user cancelled */
    }
  };

  return (
    <Modal title="Share a snapshot" description={`${def.name} · ${periodLabel}`} onClose={onClose} size="md">
      {!url ? (
        <div className="space-y-5">
          <fieldset>
            <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Show as expired after</legend>
            <div className="grid grid-cols-4 gap-2">
              {EXPIRY_OPTIONS.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  aria-pressed={expiry === o.id}
                  onClick={() => setExpiry(o.id)}
                  className={`rounded-lg border px-2 py-2 text-xs font-medium transition ${
                    expiry === o.id ? "border-brand-500 bg-brand-50 text-brand-700" : "border-slate-200 text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {o.label}
                </button>
              ))}
            </div>
          </fieldset>

          {def.hasDescriptions && <RedactToggle value={redact} onChange={setRedact} />}

          <div className="space-y-1.5 rounded-xl bg-slate-50 p-3 text-xs leading-relaxed text-slate-600">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <LiveBadge /> How this link works
            </div>
            <p>
              The report is compressed into the link itself, after the <code>#</code>. Browsers never send that part to a server, so nothing
              is uploaded. The snapshot doesn&apos;t change if you edit expenses later.
            </p>
            <p className="text-slate-700">
              <b>Treat it like a file you&apos;ve sent:</b> anyone you give it to can keep it, and it can&apos;t be revoked. Expiry tells the
              viewer page to stop showing it, but it isn&apos;t a lock.
            </p>
          </div>

          <div className="flex gap-2">
            <button onClick={onClose} className="btn-secondary flex-1">
              Cancel
            </button>
            <button onClick={create} disabled={busy} className="btn-primary flex-1">
              {busy ? (
                <>
                  <Spinner /> Creating link…
                </>
              ) : (
                "Create link"
              )}
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex gap-2">
            <input readOnly value={url} onFocus={(e) => e.target.select()} className="input font-mono text-xs" aria-label="Share link" />
            <button onClick={copy} className="btn-primary shrink-0">
              Copy
            </button>
          </div>
          <p className="text-xs text-slate-500">
            {url.length.toLocaleString("en-US")} characters · {expiryOpt.ms ? `shows as expired after ${expiryOpt.label}` : "no expiry"}
            {redact && def.hasDescriptions && " · descriptions hidden"}
          </p>

          <div className="flex flex-wrap gap-2">
            <a href={url} target="_blank" rel="noreferrer" className="btn-secondary">
              Open preview ↗
            </a>
            <button onClick={() => setShowQR((s) => !s)} className="btn-secondary" aria-expanded={showQR}>
              {showQR ? "Hide QR code" : "Show QR code"}
            </button>
            {typeof navigator !== "undefined" && "share" in navigator && (
              <button onClick={nativeShare} className="btn-secondary">
                Share…
              </button>
            )}
          </div>

          {showQR && (
            <div className="flex flex-col items-center gap-2 rounded-xl border border-slate-200 p-4">
              {url.length <= QR_MAX_CHARS ? (
                <>
                  <QRCode text={url} size={220} />
                  <p className="text-xs text-slate-500">Scan with a phone camera to open the snapshot.</p>
                </>
              ) : (
                <p className="py-6 text-center text-sm text-slate-500">
                  This snapshot is too large for a QR code ({url.length.toLocaleString("en-US")} of {QR_MAX_CHARS.toLocaleString("en-US")} characters
                  max). Try a summary template or a shorter period.
                </p>
              )}
            </div>
          )}

          <div className="flex justify-end">
            <button onClick={onClose} className="btn-secondary">
              Done
            </button>
          </div>
        </div>
      )}
    </Modal>
  );
}
