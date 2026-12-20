import { API_BASE_URL } from "@/lib/constants";
import { createClient } from "@/lib/supabase/client";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

interface RequestOptions extends RequestInit {
  requireAuth?: boolean;
  accessToken?: string | null;
}

export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { requireAuth = false, accessToken, headers: customHeaders, ...rest } = options;

  let token = accessToken ?? null;
  if (!token) {
    const supabase = createClient();
    if (supabase) {
      const { data } = await supabase.auth.getSession();
      token = data.session?.access_token ?? null;
    }
  }

  if (requireAuth && !token) {
    throw new ApiError(401, "NOT_AUTHENTICATED", "Please sign in to continue.");
  }

  const headers = new Headers(customHeaders);
  if (!headers.has("Content-Type") && rest.body && !(rest.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const response = await fetch(url, { ...rest, headers });

  if (response.status === 204) {
    return undefined as T;
  }

  let data: unknown = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const errObj = (data as { error?: { code?: string; message?: string } })?.error;
    throw new ApiError(
      response.status,
      errObj?.code || `HTTP_${response.status}`,
      errObj?.message || `Request failed (${response.status})`
    );
  }

  return data as T;
}
