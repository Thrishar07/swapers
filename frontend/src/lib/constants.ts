export const CATEGORIES = [
  { value: "electronics", label: "Electronics" },
  { value: "books_education", label: "Books & Education" },
  { value: "clothing_accessories", label: "Clothing & Accessories" },
  { value: "furniture", label: "Furniture" },
  { value: "sports_fitness", label: "Sports & Fitness" },
  { value: "home_appliances", label: "Home Appliances" },
  { value: "musical_instruments", label: "Musical Instruments" },
  { value: "toys_games", label: "Toys & Games" },
  { value: "other", label: "Other" },
] as const;

export type CategoryValue = (typeof CATEGORIES)[number]["value"];

export const CONDITIONS = [
  { value: "new", label: "New", description: "Unused, in original packaging" },
  { value: "like_new", label: "Like New", description: "Barely used, zero noticeable wear" },
  { value: "good", label: "Good", description: "Works well, light cosmetic signs" },
  { value: "fair", label: "Fair", description: "Functional with visible wear" },
] as const;

export type ConditionValue = (typeof CONDITIONS)[number]["value"];

export const CATEGORY_LABELS: Record<string, string> = Object.fromEntries(
  CATEGORIES.map((c) => [c.value, c.label])
);

export const CONDITION_LABELS: Record<string, string> = Object.fromEntries(
  CONDITIONS.map((c) => [c.value, c.label])
);

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "/api/v1"
).replace(/\/$/, "");

export const SUPABASE_CONFIGURED = Boolean(
  process.env.NEXT_PUBLIC_SUPABASE_URL &&
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY &&
    !process.env.NEXT_PUBLIC_SUPABASE_URL.includes("YOUR_PROJECT_REF")
);
