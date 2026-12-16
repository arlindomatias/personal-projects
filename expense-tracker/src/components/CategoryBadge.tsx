import type { Category } from "@/lib/types";
import { CATEGORY_META } from "@/lib/categories";

export default function CategoryBadge({ category }: { category: Category }) {
  const meta = CATEGORY_META[category];
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium text-slate-700"
      style={{ backgroundColor: meta.soft }}
    >
      <span className="h-2 w-2 rounded-full" style={{ backgroundColor: meta.color }} aria-hidden />
      {category}
    </span>
  );
}
