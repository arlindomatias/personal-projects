"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef, useState, type ReactNode } from "react";
import type { Expense, ExpenseInput } from "@/lib/types";
import { loadExpenses, saveExpenses } from "@/lib/storage";
import { generateSampleExpenses } from "@/lib/sampleData";
import { useToast } from "./ToastContext";

type Status = "loading" | "ready" | "error";

interface State {
  status: Status;
  error: string | null;
  expenses: Expense[];
}

type Action =
  | { type: "loaded"; expenses: Expense[] }
  | { type: "load-failed"; error: string }
  | { type: "add"; expenses: Expense[] }
  | { type: "update"; id: string; input: ExpenseInput }
  | { type: "delete"; id: string }
  | { type: "restore"; expense: Expense }
  | { type: "replace"; expenses: Expense[] };

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "loaded":
      return { status: "ready", error: null, expenses: action.expenses };
    case "load-failed":
      return { status: "error", error: action.error, expenses: [] };
    case "add":
      return { ...state, expenses: [...action.expenses, ...state.expenses] };
    case "update":
      return {
        ...state,
        expenses: state.expenses.map((e) =>
          e.id === action.id ? { ...e, ...action.input, updatedAt: new Date().toISOString() } : e,
        ),
      };
    case "delete":
      return { ...state, expenses: state.expenses.filter((e) => e.id !== action.id) };
    case "restore":
      return { ...state, expenses: [action.expense, ...state.expenses] };
    case "replace":
      return { status: "ready", error: null, expenses: action.expenses };
  }
}

const newId = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

function build(input: ExpenseInput): Expense {
  const now = new Date().toISOString();
  return { ...input, id: newId(), createdAt: now, updatedAt: now };
}

/** Records when the data last changed, including deletions (which leave no updatedAt behind). */
const LAST_CHANGE_KEY = "spendwise:last-change";
const readLastChange = () => {
  try {
    return localStorage.getItem(LAST_CHANGE_KEY);
  } catch {
    return null;
  }
};

interface ExpenseApi extends State {
  /** ISO time of the most recent add/edit/delete/clear, or null if unknown. */
  lastChangeAt: string | null;
  addExpense: (input: ExpenseInput) => Expense;
  updateExpense: (id: string, input: ExpenseInput) => void;
  deleteExpense: (id: string) => void;
  loadSampleData: () => void;
  clearAll: () => void;
}

const ExpenseCtx = createContext<ExpenseApi | null>(null);

export function ExpenseProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, { status: "loading", error: null, expenses: [] });
  const { toast } = useToast();
  const hydrated = useRef(false);
  const [lastChangeAt, setLastChangeAt] = useState<string | null>(null);

  // Load once on the client.
  useEffect(() => {
    try {
      dispatch({ type: "loaded", expenses: loadExpenses() });
      setLastChangeAt(readLastChange());
    } catch (err) {
      dispatch({ type: "load-failed", error: err instanceof Error ? err.message : "Unknown error" });
    }
  }, []);

  // Persist after hydration.
  useEffect(() => {
    if (state.status !== "ready") return;
    if (!hydrated.current) {
      hydrated.current = true;
      return;
    }
    try {
      saveExpenses(state.expenses);
      const now = new Date().toISOString();
      localStorage.setItem(LAST_CHANGE_KEY, now);
      setLastChangeAt(now);
    } catch {
      toast("Couldn't save to browser storage — it may be full or disabled.", { kind: "error" });
    }
  }, [state.expenses, state.status, toast]);

  // Keep multiple tabs in sync.
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key && e.key.startsWith("expense-tracker")) {
        try {
          hydrated.current = false;
          dispatch({ type: "loaded", expenses: loadExpenses() });
          setLastChangeAt(readLastChange());
        } catch {
          /* ignore */
        }
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const addExpense = useCallback((input: ExpenseInput) => {
    const e = build(input);
    dispatch({ type: "add", expenses: [e] });
    return e;
  }, []);

  const updateExpense = useCallback((id: string, input: ExpenseInput) => dispatch({ type: "update", id, input }), []);

  const expensesRef = useRef(state.expenses);
  expensesRef.current = state.expenses;

  const deleteExpense = useCallback(
    (id: string) => {
      const removed = expensesRef.current.find((e) => e.id === id);
      if (!removed) return;
      dispatch({ type: "delete", id });
      toast(`Deleted “${removed.description}”`, {
        kind: "info",
        action: { label: "Undo", onClick: () => dispatch({ type: "restore", expense: removed }) },
      });
    },
    [toast],
  );

  const loadSampleData = useCallback(() => {
    const sample = generateSampleExpenses().map(build);
    dispatch({ type: "add", expenses: sample });
    toast(`Loaded ${sample.length} sample expenses`);
  }, [toast]);

  const clearAll = useCallback(() => {
    dispatch({ type: "replace", expenses: [] });
    hydrated.current = true;
    try {
      saveExpenses([]);
      const now = new Date().toISOString();
      localStorage.setItem(LAST_CHANGE_KEY, now);
      setLastChangeAt(now);
    } catch {
      /* surfaced by persist effect */
    }
    toast("All expenses cleared", { kind: "info" });
  }, [toast]);

  const value = useMemo(
    () => ({ ...state, lastChangeAt, addExpense, updateExpense, deleteExpense, loadSampleData, clearAll }),
    [state, lastChangeAt, addExpense, updateExpense, deleteExpense, loadSampleData, clearAll],
  );

  return <ExpenseCtx.Provider value={value}>{children}</ExpenseCtx.Provider>;
}

export function useExpenses() {
  const ctx = useContext(ExpenseCtx);
  if (!ctx) throw new Error("useExpenses must be used inside ExpenseProvider");
  return ctx;
}
