"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { newCloudId, useCloud } from "@/context/CloudContext";
import { DESTINATIONS, DEST_BY_ID } from "@/lib/cloud/destinations";
import { FORMAT_META } from "@/lib/cloud/render";
import { WEEKDAYS, describeCadence, nextRun } from "@/lib/cloud/schedule";
import { PERIODS, TEMPLATES } from "@/lib/cloud/templates";
import type { DestinationId, Frequency, Schedule } from "@/lib/cloud/types";
import ConnectDialog from "./ConnectDialog";
import { DemoBadge, ServiceTile } from "./primitives";

export type ScheduleDraft = Omit<Schedule, "id" | "createdAt" | "active"> & Partial<Pick<Schedule, "id" | "createdAt" | "active">>;

export const BLANK_SCHEDULE: ScheduleDraft = {
  name: "Weekly backup",
  template: "ledger",
  period: "all",
  format: "csv",
  destination: "dropbox",
  frequency: "weekly",
  time: "09:00",
  weekday: 1,
  monthday: 1,
};

const SCHEDULABLE = DESTINATIONS.filter((d) => d.id !== "link");

export default function ScheduleDialog({ initial, onClose }: { initial: ScheduleDraft; onClose: () => void }) {
  const { saveSchedule, connection } = useCloud();
  const [s, setS] = useState<ScheduleDraft>(initial);
  const [connecting, setConnecting] = useState<DestinationId | null>(null);
  const [recipientText, setRecipientText] = useState((initial.recipients ?? []).join(", "));
  const set = <K extends keyof ScheduleDraft>(k: K, v: ScheduleDraft[K]) => setS((x) => ({ ...x, [k]: v }));

  const dest = DEST_BY_ID[s.destination];
  const needsConnection = dest.oauth && !connection(dest.id);
  const recipients = recipientText.split(/[\s,;]+/).filter((r) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(r));
  const valid = s.name.trim() && !needsConnection && (s.destination !== "email" || recipients.length > 0);
  const upcoming = (() => {
    const out: Date[] = [];
    let from = new Date();
    for (let i = 0; i < 3; i++) out.push((from = nextRun(s, from)));
    return out;
  })();

  const pickDestination = (id: DestinationId) => {
    const d = DEST_BY_ID[id];
    setS((x) => ({ ...x, destination: id, format: d.formats.includes(x.format) ? x.format : d.formats[0] }));
  };

  const save = () => {
    saveSchedule({
      ...s,
      name: s.name.trim(),
      recipients: s.destination === "email" ? recipients : undefined,
      id: s.id ?? newCloudId(),
      createdAt: s.createdAt ?? new Date().toISOString(),
      active: s.active ?? true,
    } as Schedule);
    onClose();
  };

  if (connecting) return <ConnectDialog id={connecting} onClose={() => setConnecting(null)} />;

  return (
    <Modal title={s.id ? "Edit automation" : "New automation"} description="Exports run in the background on a schedule." onClose={onClose} size="lg">
      <div className="space-y-5">
        <label className="block text-xs font-medium text-slate-600">
          Name
          <input value={s.name} onChange={(e) => set("name", e.target.value)} className="input mt-1" />
        </label>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-xs font-medium text-slate-600">
            Template
            <select value={s.template} onChange={(e) => set("template", e.target.value as Schedule["template"])} className="input mt-1">
              {TEMPLATES.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.icon} {t.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-xs font-medium text-slate-600">
            Covering
            <select value={s.period} onChange={(e) => set("period", e.target.value as Schedule["period"])} className="input mt-1">
              {PERIODS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label} (at run time)
                </option>
              ))}
            </select>
          </label>
        </div>

        <fieldset>
          <legend className="mb-2 text-xs font-medium text-slate-600">Deliver to</legend>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {SCHEDULABLE.map((d) => (
              <button
                key={d.id}
                type="button"
                aria-pressed={s.destination === d.id}
                onClick={() => pickDestination(d.id)}
                className={`flex items-center gap-2 rounded-xl border p-2 text-left text-xs font-medium transition ${
                  s.destination === d.id ? "border-brand-500 bg-brand-50 text-brand-800" : "border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <ServiceTile id={d.id} size={26} />
                <span className="truncate">{d.name}</span>
              </button>
            ))}
          </div>
          {needsConnection && (
            <div className="mt-2 flex items-center justify-between gap-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
              {dest.name} isn&apos;t connected yet.
              <button type="button" onClick={() => setConnecting(dest.id)} className="font-semibold underline">
                Connect {dest.name}
              </button>
            </div>
          )}
          {s.destination === "email" && (
            <label className="mt-3 block text-xs font-medium text-slate-600">
              Recipients
              <input
                value={recipientText}
                onChange={(e) => setRecipientText(e.target.value)}
                placeholder="me@example.com, partner@example.com"
                className="input mt-1"
              />
            </label>
          )}
          {s.destination === "download" && (
            <p className="mt-2 text-xs text-slate-500">The file downloads automatically when the automation runs while Spendwise is open.</p>
          )}
        </fieldset>

        <div className="grid gap-4 sm:grid-cols-4">
          <label className="block text-xs font-medium text-slate-600">
            Format
            <select value={s.format} onChange={(e) => set("format", e.target.value as Schedule["format"])} className="input mt-1">
              {dest.formats.map((f) => (
                <option key={f} value={f}>
                  {FORMAT_META[f].label}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-xs font-medium text-slate-600">
            Repeat
            <select value={s.frequency} onChange={(e) => set("frequency", e.target.value as Frequency)} className="input mt-1">
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
            </select>
          </label>
          {s.frequency === "weekly" && (
            <label className="block text-xs font-medium text-slate-600">
              On
              <select value={s.weekday} onChange={(e) => set("weekday", Number(e.target.value))} className="input mt-1">
                {WEEKDAYS.map((w, i) => (
                  <option key={w} value={i}>
                    {w}
                  </option>
                ))}
              </select>
            </label>
          )}
          {s.frequency === "monthly" && (
            <label className="block text-xs font-medium text-slate-600">
              Day
              <select value={s.monthday} onChange={(e) => set("monthday", Number(e.target.value))} className="input mt-1">
                {Array.from({ length: 28 }, (_, i) => i + 1).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
                <option value={31}>Last day</option>
              </select>
            </label>
          )}
          <label className="block text-xs font-medium text-slate-600">
            At
            <input type="time" value={s.time} onChange={(e) => e.target.value && set("time", e.target.value)} className="input mt-1" />
          </label>
        </div>

        <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
          <p className="font-semibold text-slate-800">{describeCadence(s)}</p>
          <p className="mt-1">
            Next runs:{" "}
            {upcoming.map((d) => d.toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })).join(" · ")}
          </p>
          <p className="mt-1 text-slate-500">
            Automations run in your browser. If Spendwise isn&apos;t open at the scheduled time, a missed run catches up the next time you open it.
          </p>
          {dest.simulated && (
            <p className="mt-2 flex items-center gap-2">
              <DemoBadge /> Delivery to {dest.name} is simulated.
            </p>
          )}
        </div>
      </div>

      <div className="mt-6 flex justify-end gap-2 border-t border-slate-100 pt-4">
        <button onClick={onClose} className="btn-secondary">
          Cancel
        </button>
        <button onClick={save} disabled={!valid} className="btn-primary">
          {s.id ? "Save changes" : "Create automation"}
        </button>
      </div>
    </Modal>
  );
}
