import { cookies } from "next/headers";
import { backendOrigin } from "./backend";

export async function readEvidence<T>(path: string): Promise<T | null> {
  const store = await cookies();
  const token = store.get("__Host-eiradar_session") ?? store.get("eiradar_session");
  const response = await fetch(`${backendOrigin()}/api/${path}`, {
    headers: { cookie: token ? `${token.name}=${encodeURIComponent(token.value)}` : "" },
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Evidence request failed");
  return response.json();
}
