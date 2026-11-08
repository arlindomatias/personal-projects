"use client";

import type { ReactNode } from "react";
import { ToastProvider } from "@/context/ToastContext";
import { ExpenseProvider } from "@/context/ExpenseContext";
import { UIProvider } from "@/context/UIContext";
import { ExportProvider } from "@/context/ExportContext";
import JobTray from "@/components/export/JobTray";

export default function Providers({ children }: { children: ReactNode }) {
  return (
    <ToastProvider>
      <ExpenseProvider>
        <ExportProvider>
          <UIProvider>{children}</UIProvider>
          <JobTray />
        </ExportProvider>
      </ExpenseProvider>
    </ToastProvider>
  );
}
