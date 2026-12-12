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
  "GET sources",
  "GET evidence",
  "GET imports",
  "POST evidence",
  "POST imports",
  "POST imports/preview",
]);

type Context = { params: Promise<{ path: string[] }> };
const evidencePath = /^evidence\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
const cancelPath = /^imports\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\/cancel$/;

async function forward(request: Request, { params }: Context) {
  const path = (await params).path.join("/");
  const detail = ["GET", "DELETE"].includes(request.method) && evidencePath.test(path);
  const cancel = request.method === "POST" && cancelPath.test(path);
  if (!allowed.has(`${request.method} ${path}`) && !detail && !cancel) {
    return Response.json({ code: "not_found" }, { status: 404 });
  }
  const headers = new Headers();
  for (const key of ["cookie", "origin", "content-type"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }

  // Bound the actual stream even when Content-Length is missing or inaccurate.
  const maxBodyBytes = ["imports", "imports/preview"].includes(path) ? 400_000
    : path === "evidence" ? 50_000 : 4096;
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
    const target = new URL(`/api/${path}`, backendOrigin());
    if (request.method === "GET" && ["evidence", "imports", "sources"].some((prefix) =>
      path === prefix || (prefix === "evidence" && detail))) {
      const search = new URL(request.url).search;
      if (search.length > 2048) return Response.json({ code: "invalid_input" }, { status: 400 });
      target.search = search;
    }
    const upstream = await fetch(target, {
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

export { forward as GET, forward as POST, forward as PATCH, forward as DELETE };
