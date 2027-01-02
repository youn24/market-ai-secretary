// 写真が届かない隙間の明るさを、部屋ごとに写真側と合わせる。naiken.photo → naiken.site の後に実行し、もう一度 naiken.site を実行する。
//   node tools/match.cjs <物件id>
const fs = require("fs"), path = require("path"), { serve, open, ROOT } = require("../tests/browser.cjs");
(async () => {
  const id = process.argv[2], file = path.join(ROOT, "build", id, "manifest.json"), man = JSON.parse(fs.readFileSync(file));
  const s = await serve(path.join(ROOT, "dist", id)), { b, p } = await open(s.url, { viewport: { width: 160, height: 120 } });
  await p.evaluate(() => window.__naiken.manual(true));
  const keys = man.photo.keys;
  for (const room of Object.keys(keys)) {
    const q = man.photo.panos.find((a) => a.room === room);
    await p.evaluate(({ at }) => window.__naiken.pose(at, [at[0] + 1, at[1]], 90), q);
    await p.waitForFunction(() => window.__naiken.photoReady(), null, { timeout: 60000 });
    const g = await p.evaluate(({ at, room }) => {
      const n = window.__naiken, c = document.getElementById("c"), k = n.man.photo.keys[room], k0 = [...k];
      const grab = (spare) => {
        const out = [];
        for (const [dx, dz] of [[1, 0.2], [-0.2, 1], [-1, -0.2], [0.2, -1]]) {
          n.pose(at, [at[0] + dx, at[1] + dz], 90); n.spare(spare);
          const q = document.createElement("canvas"); q.width = 40; q.height = 30;
          const x = q.getContext("2d"); x.drawImage(c, 0, 0, 40, 30); out.push(...x.getImageData(0, 0, 40, 30).data);
        }
        return out;
      };
      const want = grab(false), med = (a) => a.sort((u, v) => u - v)[a.length >> 1];
      const lo = [0.05, 0.05, 0.05], hi = [4, 4, 4];
      for (let i = 0; i < 9; i++) {
        const m = lo.map((l, j) => Math.sqrt(l * hi[j])); m.forEach((v, j) => (k[j] = k0[j] * v));
        const got = grab(true);
        for (let j = 0; j < 3; j++) { const e = []; for (let u = j; u < got.length; u += 4) if (want[u] > 40 && want[u] < 245) e.push(got[u] - want[u]); if (med(e) > 0) hi[j] = m[j]; else lo[j] = m[j]; }
      }
      return lo.map((l, j) => Math.sqrt(l * hi[j]));
    }, { at: q.at, room });
    console.log(room, g.map((v) => v.toFixed(2)).join(" "));
    keys[room] = keys[room].map((v, i) => v * g[i]);
  }
  fs.writeFileSync(file, JSON.stringify(man, null, 1));
  await b.close(); s.close(); process.exit();
})();
