"use client";

import type { ReactNode } from "react";
import { ToastProvider } from "@/context/ToastContext";
import { ExpenseProvider } from "@/context/ExpenseContext";
import { UIProvider } from "@/context/UIContext";

export default function Providers({ children }: { children: ReactNode }) {
  return (
    <ToastProvider>
      <ExpenseProvider>
        <UIProvider>{children}</UIProvider>
      </ExpenseProvider>
    </ToastProvider>
  );
}
