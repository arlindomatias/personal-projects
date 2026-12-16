import type { Category, ExpenseInput } from "./types";
import { toISODate } from "./format";

const TEMPLATES: Record<Category, [string, number, number][]> = {
  Food: [["Groceries", 40, 140], ["Lunch with team", 12, 35], ["Coffee", 3, 7], ["Dinner out", 30, 90]],
  Transportation: [["Gas", 35, 70], ["Train pass", 25, 25], ["Rideshare", 9, 32], ["Parking", 6, 20]],
  Entertainment: [["Movie tickets", 15, 35], ["Streaming subscription", 15.99, 15.99], ["Concert", 45, 120]],
  Shopping: [["Clothing", 25, 140], ["Household supplies", 15, 60], ["Electronics accessory", 20, 90]],
  Bills: [["Electricity", 70, 130], ["Internet", 60, 60], ["Phone plan", 45, 45], ["Rent share", 900, 900]],
  Other: [["Gift", 20, 80], ["Haircut", 25, 45], ["Charity donation", 10, 50]],
};

// Deterministic PRNG so the sample set is stable between loads.
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function generateSampleExpenses(months = 6): ExpenseInput[] {
  const rand = mulberry32(42);
  const out: ExpenseInput[] = [];
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth() - (months - 1), 1);
  const cats = Object.keys(TEMPLATES) as Category[];

  for (let d = new Date(start); d <= today; d.setDate(d.getDate() + 1)) {
    // Monthly bills on fixed days
    if (d.getDate() === 1) out.push({ date: toISODate(d), amount: 900, category: "Bills", description: "Rent share" });
    if (d.getDate() === 15) out.push({ date: toISODate(d), amount: 60, category: "Bills", description: "Internet" });

    const n = rand() < 0.35 ? 0 : rand() < 0.7 ? 1 : 2;
    for (let i = 0; i < n; i++) {
      const cat = cats[Math.floor(rand() * (cats.length - 0.5))];
      const pool = TEMPLATES[cat].filter(([name]) => name !== "Rent share" && name !== "Internet");
      const [description, min, max] = pool[Math.floor(rand() * pool.length)];
      const amount = Math.round((min + rand() * (max - min)) * 100) / 100;
      out.push({ date: toISODate(d), amount, category: cat, description });
    }
  }
  return out;
}
