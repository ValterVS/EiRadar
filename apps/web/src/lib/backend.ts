import type { components } from "@contracts";

export function backendOrigin() {
  const value = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8100";
  const parsed = new URL(value);
  if (!["http:", "https:"].includes(parsed.protocol) || parsed.origin !== value) {
    throw new Error("API_INTERNAL_URL must be an HTTP(S) origin");
  }
  return value;
}

export async function readAccount(cookie: string): Promise<components["schemas"]["Account"] | null> {
  if (!cookie) return null;
  const response = await fetch(`${backendOrigin()}/api/auth/session`, {
    headers: { cookie },
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("Account service unavailable");
  return response.json();
}
