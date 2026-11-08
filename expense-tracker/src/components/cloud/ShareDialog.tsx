"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useCloud } from "@/context/CloudContext";
import { useToast } from "@/context/ToastContext";
import { EXPIRY_OPTIONS, QR_MAX_CHARS } from "@/lib/cloud/share";
import { TEMPLATE_BY_ID } from "@/lib/cloud/templates";
import type { PeriodId, TemplateId } from "@/lib/cloud/types";
import { LiveBadge, QRCode, Spinner, Toggle, copyText } from "./primitives";

interface Props {
  template: TemplateId;
  period: PeriodId;
  periodLabel: string;
  onClose: () => void;
}

export default function ShareDialog({ template, period, periodLabel, onClose }: Props) {
  const { run } = useCloud();
  const { toast } = useToast();
  const [expiry, setExpiry] = useState<string>("7d");
  const [redact, setRedact] = useState(template === "ledger" || template === "tax");
  const [busy, setBusy] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [showQR, setShowQR] = useState(false);
  const hasDescriptions = template === "ledger" || template === "tax";

  const create = async () => {
    setBusy(true);
    const res = await run({ template, period, format: "html", destination: "link", trigger: "manual", redact, expiry });
    setBusy(false);
    if (res?.url) setUrl(res.url);
  };

  const copy = async () => {
    if (url && (await copyText(url))) toast("Link copied to clipboard");
    else toast("Couldn't access the clipboard - select the link and copy it manually.", { kind: "error" });
  };

  const nativeShare = async () => {
    try {
      await navigator.share({ title: `Spendwise · ${TEMPLATE_BY_ID[template].name}`, url: url! });
    } catch {
      /* user cancelled */
    }
  };

  return (
    <Modal
      title="Share a live snapshot"
      description={`${TEMPLATE_BY_ID[template].name} · ${periodLabel}`}
      onClose={onClose}
      size="md"
    >
      {!url ? (
        <div className="space-y-5">
          <fieldset>
            <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Link expires after</legend>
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

          {hasDescriptions && (
            <div className="flex items-center justify-between gap-4 rounded-xl border border-slate-200 p-3">
              <div>
                <p className="text-sm font-medium text-slate-800">Hide descriptions</p>
                <p className="text-xs text-slate-500">Recipients see dates, categories and amounts only.</p>
              </div>
              <Toggle checked={redact} onChange={setRedact} label="Hide descriptions" />
            </div>
          )}

          <div className="rounded-xl bg-slate-50 p-3 text-xs leading-relaxed text-slate-600">
            <div className="mb-1 flex items-center gap-2 font-semibold text-slate-800">
              <LiveBadge /> How this link works
            </div>
            The report is compressed into the link itself, after the <code>#</code>. Browsers never send that part to a server, so no
            data is uploaded anywhere. Anyone with the link can view this snapshot until it expires. It won&apos;t change if you edit
            expenses later.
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
            {url.length.toLocaleString("en-US")} characters ·{" "}
            {EXPIRY_OPTIONS.find((o) => o.id === expiry)!.ms ? `expires in ${EXPIRY_OPTIONS.find((o) => o.id === expiry)!.label}` : "never expires"}
            {redact && " · descriptions hidden"}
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
            <a
              className="btn-secondary"
              href={`mailto:?subject=${encodeURIComponent(`Spendwise · ${TEMPLATE_BY_ID[template].name} (${periodLabel})`)}&body=${encodeURIComponent(
                `Here's a read-only snapshot of my ${TEMPLATE_BY_ID[template].name.toLowerCase()}:\n\n${url}`,
              )}`}
            >
              Email link
            </a>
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
                  This snapshot is too large for a QR code ({url.length.toLocaleString("en-US")} of {QR_MAX_CHARS.toLocaleString("en-US")}{" "}
                  characters max). Try a summary template or a shorter period.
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
