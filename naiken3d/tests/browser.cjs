// 共通: 静的サーバーとブラウザ起動。単体ではなく export.cjs / e2e から使う。
const http = require("http"), fs = require("fs"), path = require("path");
const { chromium, devices } = require("playwright");
const T = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".webp": "image/webp", ".glb": "model/gltf-binary", ".png": "image/png", ".jpg": "image/jpeg" };
exports.ROOT = path.resolve(__dirname, "..");
exports.serve = (dir) => new Promise((ok) => {
  const s = http.createServer((q, r) => {
    const f = path.join(dir, decodeURIComponent(q.url.split("?")[0]).replace(/\/$/, "/index.html"));
    if (!f.startsWith(dir) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { "content-type": T[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(r);
  }).listen(0, "127.0.0.1", () => ok({ url: `http://127.0.0.1:${s.address().port}/`, close: () => s.close() }));
});
exports.open = async (url, opt = {}) => {
  const b = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const c = await b.newContext(opt), p = await c.newPage(), errors = [];
  p.on("pageerror", (e) => errors.push(String(e)));
  p.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await p.goto(url);
  await p.waitForFunction(() => window.__naiken && (window.__naiken.S.ready || document.getElementById("load").textContent.startsWith("読み込めません")), null, { timeout: 90000 });
  return { b, c, p, errors };
};
exports.devices = devices;
