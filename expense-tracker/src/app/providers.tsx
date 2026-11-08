"use client";

import type { ReactNode } from "react";
import { ToastProvider } from "@/context/ToastContext";
import { ExpenseProvider } from "@/context/ExpenseContext";
import { UIProvider } from "@/context/UIContext";
import { CloudProvider } from "@/context/CloudContext";
import JobTray from "@/components/cloud/JobTray";

export default function Providers({ children }: { children: ReactNode }) {
  return (
    <ToastProvider>
      <ExpenseProvider>
        <CloudProvider>
          <UIProvider>{children}</UIProvider>
          <JobTray />
        </CloudProvider>
      </ExpenseProvider>
    </ToastProvider>
  );
}
