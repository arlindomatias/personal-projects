import type { Category } from "./types";

/**
 * Category colors follow a fixed categorical order validated for
 * colour-vision-deficiency separation on adjacent pairs. Colour is never the
 * only identifier: every use is paired with the category name and an icon.
 */
export const CATEGORY_META: Record<Category, { color: string; soft: string; icon: string }> = {
  Food: { color: "#2a78d6", soft: "#eef4fd", icon: "🍽️" },
  Transportation: { color: "#eb6834", soft: "#fdf0ea", icon: "🚗" },
  Entertainment: { color: "#1baf7a", soft: "#e8f7f1", icon: "🎬" },
  Shopping: { color: "#eda100", soft: "#fdf5e1", icon: "🛍️" },
  Bills: { color: "#e87ba4", soft: "#fcedf3", icon: "🧾" },
  Other: { color: "#008300", soft: "#e6f3e6", icon: "📦" },
};
