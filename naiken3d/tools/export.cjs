// 納品物の書き出し: 静止画・立体間取り・真上からの間取り・内覧動画。
//   node tools/export.cjs <物件ID> [stills|video]
const fs = require("fs"), path = require("path"), { spawn } = require("child_process");
const { serve, open, ROOT } = require("../tests/browser.cjs");
const [id, only] = process.argv.slice(2), out = path.join(ROOT, "dist", id + "_media");
const HIDE = "body>*:not(#c):not(#wm){display:none!important}#wm{position:fixed;left:16px;bottom:12px;background:#fffdf9;color:#23282d;padding:4px 10px;border-radius:6px;font-size:16px}";
const prep = async (p) => { await p.addStyleTag({ content: HIDE }); await p.evaluate(() => { const n = window.__naiken, d = document.createElement("div"); n.manual(true); d.id = "wm"; d.textContent = { FICTIONAL: "検証用の架空の部屋・CG", PROVISIONAL: "仮モデル・CG（実測なし）", VERIFIED: "CG" }[n.man.status]; document.body.append(d); }); };
async function stills(url) {
  const { b, p } = await open(url, { viewport: { width: 1600, height: 1000 } }); await prep(p);
  for (const q of await p.evaluate(() => window.__naiken.man.shots)) { await p.evaluate((q) => window.__naiken.pose(q.at, q.look, q.fov), q); await p.screenshot({ path: path.join(out, q.id + ".jpg"), type: "jpeg", quality: 90 }); }
  await p.evaluate(() => { window.__naiken.setMode("doll"); window.__naiken.orbit({ yaw: 0.5, pitch: 0.95, zoom: 1.05 }); }); await p.screenshot({ path: path.join(out, "rittai_madori.jpg"), type: "jpeg", quality: 90 });
  await p.evaluate(() => window.__naiken.orbit({ yaw: 0, pitch: 1.5, zoom: 0.92 })); await p.screenshot({ path: path.join(out, "rittai_ue.jpg"), type: "jpeg", quality: 90 });
  await b.close();
}
async function video(url) {
  const { b, p } = await open(url, { viewport: { width: 1280, height: 720 } }); await prep(p);
  const fps = 24, file = path.join(out, "walkthrough.mp4");
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", file], { stdio: ["pipe", "inherit", "inherit"] });
  await p.evaluate(() => {
    // 経路点を順に、実際の移動処理（当たり判定つき）で歩く。扉は近づいたら開ける。
    const n = window.__naiken, s = n.man.spawn; let i = 0, hold = 0, stuck = 0;
    n.pose(s.at, n.man.tour[0], 76, -0.1);
    window.__tour = (dt) => {
      const T = n.man.tour, P = n.player; if (i >= T.length) return (hold += dt) < 1.2 ? (n.step(dt, {}), n.draw(), true) : false;
      const dx = T[i][0] - P.x, dz = T[i][1] - P.z, L = Math.hypot(dx, dz);
      if (L < 0.18) { i++; return true; }
      let e = Math.atan2(dx, -dz) - P.yaw; e = Math.atan2(Math.sin(e), Math.cos(e));
      const turn = Math.sign(e) * Math.min(Math.abs(e), 1.5 * dt), d = n.world.reachable(P.x, P.z, P.yaw, 1.5);
      if (d && !d.target && !d.locked && i + 1 < T.length) { const u = [dx / L, dz / L], k = (d.center[0] - P.x) * u[0] + (d.center[1] - P.z) * u[1], s = Math.abs((d.center[0] - P.x) * u[1] - (d.center[1] - P.z) * u[0]); if (k > 0 && k < L && s < 0.5) n.world.toggle(d.id, true); }
      const wait = n.world.doors.some((q) => q.t !== q.target) || Math.abs(e) > 0.5, x = P.x, z = P.z;
      n.step(dt, { x: 0, y: wait ? 0 : 0.8 }, turn); n.draw();
      stuck = !wait && Math.hypot(P.x - x, P.z - z) < 1e-4 ? stuck + 1 : 0; if (stuck > 72) throw new Error("経路の途中で進めません: " + i + " " + P.x.toFixed(2) + "," + P.z.toFixed(2));
      return true;
    };
  });
  let k = 0;
  while (await p.evaluate((d) => window.__tour(d), 1 / fps)) { const f = await p.screenshot({ type: "jpeg", quality: 92 }); if (!ff.stdin.write(f)) await new Promise((r) => ff.stdin.once("drain", r)); if (++k > fps * 90) throw new Error("動画が長すぎます"); }
  ff.stdin.end(); const c = await new Promise((r) => ff.on("close", r)); await b.close(); if (c) throw new Error("ffmpeg " + c); console.log(`動画 ${(k / fps).toFixed(1)}秒`);
}
(async () => { fs.mkdirSync(out, { recursive: true }); const s = await serve(path.join(ROOT, "dist", id)); const jobs = []; if (only !== "video") jobs.push(stills(s.url)); if (only !== "stills") jobs.push(video(s.url)); await Promise.all(jobs); s.close(); console.log(fs.readdirSync(out).join(" ")); process.exit(0); })().catch((e) => { console.error(e.message); process.exit(1); });
