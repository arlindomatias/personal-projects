"use client";

import { useMemo, useState, type KeyboardEvent } from "react";
import Modal from "@/components/Modal";
import { useCloud } from "@/context/CloudContext";
import { useExpenses } from "@/context/ExpenseContext";
import { DEST_BY_ID } from "@/lib/cloud/destinations";
import { FORMAT_META, fileName, formatBytes, render } from "@/lib/cloud/render";
import { TEMPLATE_BY_ID, buildReport } from "@/lib/cloud/templates";
import type { FormatId, PeriodId, TemplateId } from "@/lib/cloud/types";
import { DemoBadge, Spinner } from "./primitives";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface Props {
  template: TemplateId;
  period: PeriodId;
  periodLabel: string;
  onClose: () => void;
}

export default function EmailDialog({ template, period, periodLabel, onClose }: Props) {
  const { run } = useCloud();
  const { expenses } = useExpenses();
  const t = TEMPLATE_BY_ID[template];
  const [recipients, setRecipients] = useState<string[]>([]);
  const [draft, setDraft] = useState("");
  const [subject, setSubject] = useState(`${t.name} · ${periodLabel}`);
  const [message, setMessage] = useState(`Hi,\n\nAttached is my ${t.name.toLowerCase()} for ${periodLabel}.\n\nThanks!`);
  const [format, setFormat] = useState<FormatId>("html");
  const [phase, setPhase] = useState<"compose" | "sending" | "sent">("compose");

  const attachment = useMemo(() => {
    const r = buildReport(expenses, template, period);
    return { name: fileName(r, format), size: render(r, format).size };
  }, [expenses, template, period, format]);

  const commit = () => {
    const parts = draft.split(/[\s,;]+/).filter(Boolean);
    const good = parts.filter((p) => EMAIL.test(p));
    if (good.length) setRecipients((r) => [...new Set([...r, ...good])]);
    setDraft(parts.filter((p) => !EMAIL.test(p)).join(" "));
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (["Enter", ",", " ", "Tab"].includes(e.key) && draft.trim()) {
      if (e.key !== "Tab") e.preventDefault();
      commit();
    }
    if (e.key === "Backspace" && !draft) setRecipients((r) => r.slice(0, -1));
  };
  const draftInvalid = draft.trim() !== "" && !EMAIL.test(draft.trim());

  const send = async () => {
    setPhase("sending");
    const res = await run({ template, period, format, destination: "email", recipients, trigger: "manual" });
    setPhase(res ? "sent" : "compose");
  };

  const mailto = `mailto:${recipients.join(",")}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(
    `${message}\n\n(Attach ${attachment.name}, downloaded from Spendwise.)`,
  )}`;

  if (phase === "sent")
    return (
      <Modal title="Email sent" onClose={onClose} size="sm">
        <div className="text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-violet-50 text-2xl">✉️</div>
          <p className="mt-4 text-sm text-slate-600">
            <b>{attachment.name}</b> was delivered to {recipients.length} recipient{recipients.length === 1 ? "" : "s"}.
          </p>
          <p className="mt-2 flex items-center justify-center gap-2 text-xs text-slate-500">
            <DemoBadge /> Delivery is simulated in this build.
          </p>
          <button onClick={onClose} className="btn-primary mt-6 w-full" autoFocus>
            Done
          </button>
        </div>
      </Modal>
    );

  return (
    <Modal title="Email report" description={DEST_BY_ID.email.blurb} onClose={phase === "sending" ? () => {} : onClose} size="md">
      <fieldset disabled={phase === "sending"} className="space-y-3">
        <div>
          <label htmlFor="email-to" className="mb-1 block text-xs font-medium text-slate-600">
            To
          </label>
          <div className={`input flex min-h-[42px] flex-wrap items-center gap-1.5 py-1.5 ${draftInvalid ? "input-error" : ""}`}>
            {recipients.map((r) => (
              <span key={r} className="inline-flex items-center gap-1 rounded-full bg-violet-50 py-0.5 pl-2.5 pr-1 text-xs font-medium text-violet-800">
                {r}
                <button
                  type="button"
                  onClick={() => setRecipients((rs) => rs.filter((x) => x !== r))}
                  aria-label={`Remove ${r}`}
                  className="rounded-full px-1 hover:bg-violet-100"
                >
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

        <div className="flex items-center gap-3 rounded-xl border border-slate-200 p-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 font-mono text-[10px] font-bold uppercase text-slate-600">
            {FORMAT_META[format].ext}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-slate-800">{attachment.name}</p>
            <p className="text-xs text-slate-500">{formatBytes(attachment.size)}</p>
          </div>
          <select value={format} onChange={(e) => setFormat(e.target.value as FormatId)} className="input w-auto text-xs" aria-label="Attachment format">
            {DEST_BY_ID.email.formats.map((f) => (
              <option key={f} value={f}>
                {FORMAT_META[f].label}
              </option>
            ))}
          </select>
        </div>
      </fieldset>

      <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
        <a href={mailto} className="text-center text-xs font-medium text-brand-600 hover:underline">
          Open in my mail app instead
        </a>
        <div className="flex gap-2">
          <button onClick={onClose} disabled={phase === "sending"} className="btn-secondary flex-1 sm:flex-none">
            Cancel
          </button>
          <button onClick={send} disabled={!recipients.length || phase === "sending"} className="btn-primary flex-1 sm:flex-none">
            {phase === "sending" ? (
              <>
                <Spinner /> Sending…
              </>
            ) : (
              <>Send{recipients.length > 1 ? ` to ${recipients.length}` : ""}</>
            )}
          </button>
        </div>
      </div>
      <p className="mt-3 flex items-center gap-2 text-[11px] text-slate-400">
        <DemoBadge /> Sending is simulated; &ldquo;Open in my mail app&rdquo; works for real.
      </p>
    </Modal>
  );
}
