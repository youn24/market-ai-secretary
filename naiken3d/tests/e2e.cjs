// 実ブラウザ(Chromium)での通し試験。iPhoneは「画面サイズとタッチの模擬」で、Safari実機ではない。
//   node tests/e2e.cjs [photo|pc|phone|landscape|single]  引数なしなら全部を並列実行
const assert = require("node:assert/strict"), fs = require("fs"), path = require("path"), cp = require("child_process");
const { serve, open, devices, ROOT } = require("./browser.cjs");
const id = process.env.NAIKEN_ID || "testfield_1ldk", which = process.argv[2];
const near = (a, b, e) => Math.abs(a - b) < e;
const st = (p) => p.evaluate(() => { const n = window.__naiken; return { x: n.player.x, z: n.player.z, yaw: n.player.yaw, pitch: n.player.pitch, mode: n.S.mode, doors: n.world.doors.map((d) => [d.id, d.t, d.target]), act: document.getElementById("act").hidden ? null : document.getElementById("act").textContent, info: n.info(), clear: n.world.clearance(n.player.x, n.player.z) }; });
const fits = async (p) => {
  const r = await p.evaluate(() => {
    const ids = ["head", "map", "bar", "stick", "act"], out = [];
    const q = ids.map((i) => document.getElementById(i)).filter((e) => e && getComputedStyle(e).display !== "none").map((e) => [e.id, e.getBoundingClientRect()]);
    for (const [i, a] of q) { if (a.left < -1 || a.top < -1 || a.right > innerWidth + 1 || a.bottom > innerHeight + 1) out.push(i + " がはみ出し"); for (const [j, b] of q) if (i < j && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) out.push(i + " と " + j + " が重なり"); }
    for (const b of document.querySelectorAll("#bar button")) { const a = b.getBoundingClientRect(); if (a.height < 44 || a.width < 44) out.push("押しにくいボタン"); }
    return out;
  });
  assert.deepEqual(r, []);
};
const T = {
  async photo(url) {     // 写真の投影: 読み込み・枚数の上限・歩いたときの差し替え・扉を開けても破綻しないこと
    const { b, p, errors } = await open(url, { viewport: { width: 640, height: 400 } });
    if (!(await p.evaluate(() => !!window.__naiken.man.photo))) { await b.close(); return; }
    const settle = () => p.waitForFunction(() => window.__naiken.photoReady(), null, { timeout: 30000 });
    await settle(); await p.evaluate(() => window.__naiken.manual(true));
    const look = () => p.evaluate(() => { const n = window.__naiken, c = document.getElementById("c"), q = document.createElement("canvas"); q.width = 64; q.height = 40; n.draw(); const g = q.getContext("2d"); g.drawImage(c, 0, 0, 64, 40); const d = g.getImageData(0, 0, 64, 40).data; let s = 0, k = 0; for (let i = 0; i < d.length; i += 4) { const v = d[i] + d[i + 1] + d[i + 2]; s += v / 765; if (v < 6) k++; } return [s / 2560, k / 2560]; });
    for (const r of ["ldk", "yo", "wa1", "wa2", "kitchen"]) {
      await p.evaluate((r) => { const n = window.__naiken, q = n.man.panos.find((a) => a.room === r); n.pose(q.at, [q.at[0] + 1, q.at[1] + 0.3], 70); }, r);
      await settle(); const [mean, black] = await look();
      assert.ok(mean > 0.35 && mean < 0.97, r + " の明るさがおかしい " + mean); assert.ok(black < 0.2, r + " に黒い抜けが多い " + black);
      assert.ok(await p.evaluate(() => window.__naiken.S.photo.slot.filter(Boolean).length <= 3));
    }
    assert.deepEqual(errors, []); await b.close();
  },
  async pc(url) {
    const { b, p, errors } = await open(url, { viewport: { width: 1280, height: 720 } });
    const a = await st(p); await fits(p);
    await p.keyboard.down("KeyW"); await p.waitForTimeout(1500); await p.keyboard.up("KeyW");
    const c = await st(p); assert.ok(c.z > a.z + 0.3, "Wで前進しない"); assert.ok(c.clear >= 0.215);
    await p.mouse.move(640, 300); await p.mouse.down(); await p.mouse.move(740, 330, { steps: 4 }); await p.mouse.up();
    const d = await st(p); assert.ok(!near(d.yaw, c.yaw, 0.05), "ドラッグで見回せない");
    await p.evaluate(() => { const n = window.__naiken, d = n.world.doors.find((q) => !q.locked && q.kind === "swing"); window.__d = d.id; n.player.x = d.center[0]; n.player.z = d.center[1]; const q = n.world.leafSeg(d.leaves[0], 1), out = (q[2] - d.center[0]) * d.n[0] + (q[3] - d.center[1]) * d.n[1] > 0 ? -1 : 1; for (const s of [0.8 * out, -0.8 * out, 0.5 * out, -0.5 * out]) { const x = d.center[0] + d.n[0] * s, z = d.center[1] + d.n[1] * s; if (n.go(x, z)) { n.player.yaw = Math.atan2(d.center[0] - x, -(d.center[1] - z)); n.apply(); if (n.S.near && n.S.near.id === d.id && !n.S.near.blocked) break; } } });
    assert.match((await st(p)).act || "", /開ける/); await p.keyboard.press("KeyE"); 
    await p.waitForFunction(() => window.__naiken.world.doors.some((d) => d.t === 1), null, { timeout: 20000 }).catch(() => assert.fail("Eで扉が開かない"));
    await p.keyboard.press("KeyV");
    if (await p.evaluate(() => window.__naiken.man.avatar)) {
      assert.equal((await st(p)).mode, "tp");
      assert.ok(near(await p.evaluate(() => window.__naiken.personHeight()), 1.7, 0.03), "人形の身長が1.70mでない");
    } else { assert.equal((await st(p)).mode, "fp", "人形なしの物件で三人称に入ってしまう"); assert.equal(await p.locator('[data-mode="tp"]').count(), 0); }
    await p.keyboard.down("KeyW"); await p.evaluate(() => window.dispatchEvent(new Event("blur"))); await p.waitForTimeout(600);
    const e = await st(p); await p.waitForTimeout(500); const f = await st(p); assert.ok(near(e.x, f.x, 0.01) && near(e.z, f.z, 0.01), "画面を離れても歩き続ける");
    await p.waitForTimeout(400); const n0 = await p.evaluate(() => window.__naiken.S.frames); await p.waitForTimeout(500);
    assert.equal(await p.evaluate(() => window.__naiken.S.frames), n0, "止まっているのに描画し続けている（電池の無駄）");
    assert.ok(f.info.calls < 220 && f.info.triangles < 150000, JSON.stringify(f.info));
    assert.deepEqual(errors, []); await b.close();
  },
  async phone(url) {
    const { b, c, p, errors } = await open(url, devices["iPhone 15"]);
    await fits(p); const cdp = await c.newCDPSession(p);
    const touch = (type, pts) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: pts.map(([x, y, i]) => ({ x, y, id: i })) });
    const r = await p.evaluate(() => { const q = document.getElementById("stick").getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2]; });
    const a = await st(p);
    // 左の親指で歩きながら、右の親指で見回す
    await touch("touchStart", [[r[0], r[1], 1]]); await touch("touchMove", [[r[0], r[1] - 50, 1]]); await p.waitForTimeout(500);
    await touch("touchStart", [[r[0], r[1] - 50, 1], [200, 330, 2]]); await touch("touchMove", [[r[0], r[1] - 50, 1], [160, 335, 2]]); await p.waitForTimeout(700);
    const q = await st(p); assert.ok(Math.hypot(q.x - a.x, q.z - a.z) > 0.2, "スティックで歩けない"); assert.ok(!near(q.yaw, a.yaw, 0.05), "歩きながら見回せない");
    await touch("touchEnd", []); const s1 = await st(p);
    await p.waitForFunction(() => window.__naiken.player.vx === 0 && window.__naiken.player.vz === 0, null, { timeout: 15000 }).catch(() => assert.fail("指を離しても止まらない"));
    const s2 = await st(p); assert.ok(Math.hypot(s1.x - s2.x, s1.z - s2.z) < 0.25, "離してから滑りすぎ " + Math.hypot(s1.x - s2.x, s1.z - s2.z));
    await p.tap('[data-mode="doll"]'); assert.equal((await st(p)).mode, "doll"); await p.tap('[data-mode="fp"]');
    await p.tap("#info"); assert.ok(await p.isVisible("#panel")); assert.ok((await p.textContent("#prov")).includes("仮の値"));
    assert.ok((await p.textContent("#tag")).length > 1, "架空・仮の表示がない"); await p.tap("#close");
    const m = await p.evaluate(() => { const n = window.__naiken, r = n.man.rooms.find((q) => q.id === "ldk"), e = document.getElementById("map").getBoundingClientRect(), k = e.width / 300; for (const [fx, fz] of [[.5, .5], [.5, .7], [.3, .5]]) { const xs = r.polygon.map((p) => p[0]), zs = r.polygon.map((p) => p[1]); const x = Math.min(...xs) + (Math.max(...xs) - Math.min(...xs)) * fx, z = Math.min(...zs) + (Math.max(...zs) - Math.min(...zs)) * fz; if (n.world.canStand(x, z)) return [e.left + (x * n.S.map.k + n.S.map.ox) * k, e.top + (z * n.S.map.k + n.S.map.oz) * k]; } });
    await p.touchscreen.tap(...m); assert.equal(await p.textContent("#room"), "LDK");
    assert.equal(await p.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    assert.deepEqual(errors, []); await b.close();
  },
  async landscape(url) { const { b, p, errors } = await open(url, devices["iPhone 15 landscape"]); await fits(p); assert.deepEqual(errors, []); await b.close(); },
  async single() {       // 1ファイル版: 通信なしで動くか
    const { b, c, p, errors } = await open("file://" + path.join(ROOT, "dist", id + ".html"), { viewport: { width: 900, height: 600 } });
    const req = []; p.on("request", (r) => /^https?:/.test(r.url()) && req.push(r.url()));
    await p.reload(); await p.waitForFunction(() => window.__naiken && window.__naiken.S.ready, null, { timeout: 60000 });
    assert.deepEqual(req, []); assert.deepEqual(errors, []); await b.close();
  },
};
(async () => {
  if (!which) {
    const r = await Promise.all(Object.keys(T).map((k) => new Promise((ok) => cp.execFile(process.execPath, [__filename, k], { env: process.env }, (e, o, x) => { process.stdout.write(o + x); ok(!e); }))));
    process.exit(r.every(Boolean) ? 0 : 1);
  }
  const s = await serve(path.join(ROOT, "dist", id));
  try { await T[which](s.url); console.log("ok  " + which); } catch (e) { console.log("NG  " + which + "\n" + e.stack.split("\n").slice(0, 6).join("\n")); process.exitCode = 1; } finally { s.close(); }
  process.exit();
})();
