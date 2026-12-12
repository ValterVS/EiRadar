import { backendOrigin } from "@/lib/backend";

const allowed = new Set([
  "GET auth/session",
  "GET health",
  "GET ready",
  "POST auth/login",
  "POST auth/register",
  "POST auth/logout",
  "POST account/password",
  "PATCH account/profile",
  "PATCH account/preferences",
]);

type Context = { params: Promise<{ path: string[] }> };
const maxBodyBytes = 4096;

async function forward(request: Request, { params }: Context) {
  const path = (await params).path.join("/");
  if (!allowed.has(`${request.method} ${path}`)) {
    return Response.json({ code: "not_found" }, { status: 404 });
  }
  const headers = new Headers();
  for (const key of ["cookie", "origin", "content-type"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }

  // Bound the actual stream even when Content-Length is missing or inaccurate.
  const bytes = new Uint8Array(maxBodyBytes);
  let length = 0;
  const reader = request.body?.getReader();
  if (reader) {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      if (length + value.length > maxBodyBytes) {
        await reader.cancel();
        return Response.json({ code: "invalid_input" }, { status: 413 });
      }
      bytes.set(value, length);
      length += value.length;
    }
  }

  try {
    const upstream = await fetch(`${backendOrigin()}/api/${path}`, {
      method: request.method,
      headers,
      body: length ? bytes.slice(0, length) : undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10_000),
    });
    const output = new Headers({ "Cache-Control": "no-store" });
    for (const key of ["content-type", "retry-after"]) {
      const value = upstream.headers.get(key);
      if (value) output.set(key, value);
    }
    for (const value of upstream.headers.getSetCookie()) output.append("set-cookie", value);
    return new Response(upstream.body, { status: upstream.status, headers: output });
  } catch {
    return Response.json({ code: "unavailable" }, {
      status: 503,
      headers: { "Cache-Control": "no-store" },
    });
  }
}

export { forward as GET, forward as POST, forward as PATCH };
