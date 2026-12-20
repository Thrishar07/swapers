import { createBrowserClient } from "@supabase/ssr";
import { SUPABASE_CONFIGURED } from "@/lib/constants";

export function createClient() {
  if (!SUPABASE_CONFIGURED) {
    return null;
  }
  return createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
  );
}
