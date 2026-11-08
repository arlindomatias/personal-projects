"use client";

import { useState } from "react";
import ConfirmDialog from "@/components/ConfirmDialog";
import { useExport } from "@/context/ExportContext";
import { DESTINATIONS, DEST_BY_ID } from "@/lib/export/destinations";
import { relativeTime } from "@/lib/export/schedule";
import type { DestinationId } from "@/lib/export/types";
import ConnectDialog from "./ConnectDialog";
import { DemoBadge, LiveBadge, ServiceTile, useNow } from "./primitives";

export default function IntegrationsPanel() {
  const { connection, disconnect, jobs } = useExport();
  const [connecting, setConnecting] = useState<DestinationId | null>(null);
  const [confirm, setConfirm] = useState<DestinationId | null>(null);
  const now = useNow();
  const groups: { title: string; kinds: string[] }[] = [
    { title: "Cloud storage", kinds: ["storage"] },
    { title: "Spreadsheets & workspaces", kinds: ["spreadsheet", "workspace"] },
    { title: "Messaging", kinds: ["messaging", "email"] },
    { title: "Built in", kinds: ["device", "link"] },
  ];

  return (
    <div className="space-y-8">
      {groups.map((g) => (
        <section key={g.title}>
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">{g.title}</h3>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {DESTINATIONS.filter((d) => g.kinds.includes(d.kind)).map((d) => {
              const c = connection(d.id);
              const last = jobs.find((j) => j.request.destination === d.id && j.status === "succeeded");
              return (
                <div key={d.id} className="card flex flex-col p-4">
                  <div className="flex items-start gap-3">
                    <ServiceTile id={d.id} size={44} />
                    <div className="min-w-0 flex-1">
                      <p className="flex items-center gap-2 font-semibold text-slate-900">
                        {d.name} {d.simulated ? <DemoBadge /> : <LiveBadge />}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">{d.blurb}</p>
                    </div>
                  </div>
                  <div className="mt-4 flex flex-1 items-end justify-between gap-2 border-t border-slate-100 pt-3">
                    <div className="min-w-0 text-xs">
                      {d.oauth ? (
                        c ? (
                          <>
                            <p className="flex items-center gap-1.5 font-medium text-emerald-700">
                              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> Connected
                            </p>
                            <p className="truncate text-slate-500">
                              {c.account}
                              {c.folder ? ` · ${c.folder}` : ""}
                            </p>
                          </>
                        ) : (
                          <p className="text-slate-400">Not connected</p>
                        )
                      ) : (
                        <p className="text-slate-500">Always available</p>
                      )}
                      {last && <p className="mt-0.5 text-slate-400">Last used {relativeTime(last.finishedAt!, now)}</p>}
                    </div>
                    {d.oauth &&
                      (c ? (
                        <button onClick={() => setConfirm(d.id)} className="btn-secondary px-3 py-1.5 text-xs">
                          Disconnect
                        </button>
                      ) : (
                        <button onClick={() => setConnecting(d.id)} className="btn-primary px-3 py-1.5 text-xs">
                          Connect
                        </button>
                      ))}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ))}

      {connecting && <ConnectDialog id={connecting} onClose={() => setConnecting(null)} />}
      {confirm && (
        <ConfirmDialog
          title={`Disconnect ${DEST_BY_ID[confirm].name}?`}
          message="Automations that deliver here will fail until you reconnect."
          confirmLabel="Disconnect"
          destructive
          onCancel={() => setConfirm(null)}
          onConfirm={() => {
            disconnect(confirm);
            setConfirm(null);
          }}
        />
      )}
    </div>
  );
}
