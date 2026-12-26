// The README as GitHub shows it, from this folder:  node tools/preview.mjs [port]
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { dirname, extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";
const root = join(dirname(fileURLToPath(import.meta.url)), ".."), port = +(process.argv[2] ?? 5300);
const type = { ".avif": "image/avif", ".webp": "image/webp", ".svg": "image/svg+xml" };
createServer(async (q, r) => {
  const u = new URL(q.url, "http://x");
  try {
    if (u.pathname === "/") {
      let html = (await readFile(join(root, "tools/preview.html"), "utf8")).replace("<!--README-->", () => ""), md = await readFile(join(root, "README.md"), "utf8");
      html = html.replace("</main>", () => md + "</main>");
      for (const [t, on] of [["dark", u.searchParams.has("dark")], ["light", u.searchParams.has("light")]])
        if (on) html = html.replaceAll("(prefers-color-scheme: dark)", t === "dark" ? "all" : "not all").replaceAll("(max-width: 900px) and not all", "not all").replaceAll("(max-width: 900px) and all", "(max-width: 900px)").replace("(prefers-color-scheme:dark)", t === "dark" ? "all" : "not all");
      r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); return r.end(html);
    }
    const f = normalize(join(root, decodeURIComponent(u.pathname))); if (!f.startsWith(join(root, "media") + sep)) throw 0;
    const b = await readFile(f); r.writeHead(200, { "content-type": type[extname(f)] ?? "application/octet-stream", "cache-control": "no-store" }); r.end(b);
  } catch { r.writeHead(404); r.end(); }
}).listen(port, "127.0.0.1", () => console.log("http://127.0.0.1:" + port));
