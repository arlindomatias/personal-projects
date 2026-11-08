"use client";

import { useState, type KeyboardEvent } from "react";
import Modal from "@/components/Modal";
import { useExport } from "@/context/ExportContext";
import { useToast } from "@/context/ToastContext";
import { DEST_BY_ID } from "@/lib/export/destinations";
import { FORMAT_META } from "@/lib/export/render";
import { TEMPLATE_BY_ID } from "@/lib/export/templates";
import type { ExportScope, FormatId, TemplateId } from "@/lib/export/types";
import { RedactToggle } from "./ScopeControls";
import { LiveBadge, Spinner, Toggle, copyText } from "./primitives";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
/** Many mail clients truncate mailto: URLs beyond ~2,000 characters. */
const MAILTO_SAFE_LENGTH = 1900;

interface Props {
  template: TemplateId;
  scope: ExportScope;
  periodLabel: string;
  onClose: () => void;
}

/**
 * Real email flow without a mail server: drafts the message in the user's own
 * mail app (mailto:), with a share link in the body and/or the report
 * downloaded so it can be attached.
 */
export default function EmailDialog({ template, scope, periodLabel, onClose }: Props) {
  const { run } = useExport();
  const { toast } = useToast();
  const def = TEMPLATE_BY_ID[template];
  const [recipients, setRecipients] = useState<string[]>([]);
  const [draft, setDraft] = useState("");
  const [subject, setSubject] = useState(`${def.name} · ${periodLabel}`);
  const [message, setMessage] = useState(`Hi,\n\nHere's my ${def.name.toLowerCase()} for ${periodLabel}.\n\nThanks!`);
  const [includeLink, setIncludeLink] = useState(true);
  const [attach, setAttach] = useState(false);
  const [format, setFormat] = useState<FormatId>("pdf");
  const [redact, setRedact] = useState(scope.redact ?? def.hasDescriptions);
  const [busy, setBusy] = useState(false);

  const commit = () => {
    const parts = draft.split(/[\s,;]+/).filter(Boolean);
    const good = parts.filter((p) => EMAIL.test(p));
    if (good.length) setRecipients((r) => [...new Set([...r, ...good])]);
    setDraft(parts.filter((p) => !EMAIL.test(p)).join(" "));
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (["Enter", ",", " "].includes(e.key) && draft.trim()) {
      e.preventDefault();
      commit();
    }
    if (e.key === "Backspace" && !draft) setRecipients((r) => r.slice(0, -1));
  };
  const draftInvalid = draft.trim() !== "" && !EMAIL.test(draft.trim());

  const open = async () => {
    setBusy(true);
    let link: string | undefined;
    if (includeLink) {
      const res = await run({ ...scope, redact, template, format: "html", destination: "link", trigger: "manual", expiry: "30d" });
      if (!res?.url) return setBusy(false);
      link = res.url;
    }
    const res = await run({ ...scope, redact, template, format, destination: "email", attach, target: recipients.join(", "), trigger: "manual" });
    setBusy(false);
    if (!res) return;

    const body = [message, link && `View the report: ${link}`, attach && `(Attached: ${res.job.filename})`].filter(Boolean).join("\n\n");
    const mailto = `mailto:${recipients.map(encodeURIComponent).join(",")}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    if (mailto.length > MAILTO_SAFE_LENGTH && link) {
      // Too long for many mail apps: open a short draft and put the link on the clipboard instead.
      const ok = await copyText(link);
      const shortBody = [message, ok ? "View the report: [paste the link from your clipboard here]" : "", attach ? `(Attached: ${res.job.filename})` : ""].filter(Boolean).join("\n\n");
      window.location.href = `mailto:${recipients.map(encodeURIComponent).join(",")}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(shortBody)}`;
      toast(ok ? "The link is too long for some mail apps, so it's on your clipboard. Paste it into the email." : "The link is too long for a mailto: draft. Copy it from Shared links.", { kind: "info", duration: 8000 });
    } else {
      window.location.href = mailto;
      toast(attach ? `Downloaded ${res.job.filename}. Attach it to the draft.` : "Draft opened in your mail app");
    }
    onClose();
  };

  return (
    <Modal title="Email this report" description={DEST_BY_ID.email.blurb} onClose={busy ? () => {} : onClose} size="md">
      <fieldset disabled={busy} className="space-y-3">
        <div>
          <label htmlFor="email-to" className="mb-1 block text-xs font-medium text-slate-600">
            To <span className="font-normal text-slate-400">(optional, you can add people in your mail app)</span>
          </label>
          <div className={`input flex min-h-[42px] flex-wrap items-center gap-1.5 py-1.5 ${draftInvalid ? "input-error" : ""}`}>
            {recipients.map((r) => (
              <span key={r} className="inline-flex items-center gap-1 rounded-full bg-violet-50 py-0.5 pl-2.5 pr-1 text-xs font-medium text-violet-800">
                {r}
                <button type="button" onClick={() => setRecipients((rs) => rs.filter((x) => x !== r))} aria-label={`Remove ${r}`} className="rounded-full px-1 hover:bg-violet-100">
                  ×
                </button>
              </span>
            ))}
            <input
              id="email-to"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKey}
              onBlur={commit}
              placeholder={recipients.length ? "" : "accountant@example.com"}
              className="min-w-[10rem] flex-1 border-0 bg-transparent p-0 text-sm focus:outline-none focus:ring-0"
              type="email"
              autoFocus
            />
          </div>
          {draftInvalid && <p className="mt-1 text-xs text-red-600">That doesn&apos;t look like an email address.</p>}
        </div>
        <label className="block text-xs font-medium text-slate-600">
          Subject
          <input value={subject} onChange={(e) => setSubject(e.target.value)} className="input mt-1" />
        </label>
        <label className="block text-xs font-medium text-slate-600">
          Message
          <textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={4} className="input mt-1 resize-none" />
        </label>

        <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
          <div className="flex items-center justify-between gap-3 p-3">
            <div>
              <p className="text-sm font-medium text-slate-800">Include a share link</p>
              <p className="text-xs text-slate-500">Read-only snapshot, marked as expired after 30 days</p>
            </div>
            <Toggle checked={includeLink} onChange={setIncludeLink} label="Include a share link" />
          </div>
          <div className="flex items-center justify-between gap-3 p-3">
            <div className="min-w-0">
              <p className="text-sm font-medium text-slate-800">Attach a file</p>
              <p className="text-xs text-slate-500">Downloads it so you can attach it to the draft</p>
            </div>
            <div className="flex items-center gap-2">
              {attach && (
                <select value={format} onChange={(e) => setFormat(e.target.value as FormatId)} className="input w-auto py-1 text-xs" aria-label="Attachment format">
                  {DEST_BY_ID.email.formats.map((f) => (
                    <option key={f} value={f}>
                      {FORMAT_META[f].label}
                    </option>
                  ))}
                </select>
              )}
              <Toggle checked={attach} onChange={setAttach} label="Attach a file" />
            </div>
          </div>
        </div>
        {def.hasDescriptions && <RedactToggle value={redact} onChange={setRedact} />}
      </fieldset>

      <div className="mt-5 flex items-center justify-between gap-2">
        <span className="flex items-center gap-2 text-[11px] text-slate-400">
          <LiveBadge /> Opens your default mail app
        </span>
        <div className="flex gap-2">
          <button onClick={onClose} disabled={busy} className="btn-secondary">
            Cancel
          </button>
          <button onClick={open} disabled={busy || draftInvalid || (!includeLink && !attach)} className="btn-primary">
            {busy ? (
              <>
                <Spinner /> Preparing…
              </>
            ) : (
              "Open in mail app"
            )}
          </button>
        </div>
      </div>
    </Modal>
  );
}
