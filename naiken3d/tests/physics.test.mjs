import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { World, Player, BODY_R, CAM_R, closest, forward } from "../viewer/core/physics.js";

const dir = process.env.NAIKEN_BUILD || new URL("../build/testfield_1ldk", import.meta.url).pathname;
const man = JSON.parse(fs.readFileSync(dir + "/manifest.json"));
const rng = (s) => () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32);
const cross = (a, b) => {
  const o = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
  const A = [a[0], a[1]], B = [a[2], a[3]], C = [b[0], b[1]], D = [b[2], b[3]];
  return o(A, B, C) * o(A, B, D) < 0 && o(C, D, A) * o(C, D, B) < 0;
};
const all = man.colliders.walk;

function wander(seed, steps, dtf, run) {
  const w = new World(man), p = new Player(w, man.spawn), r = rng(seed);
  w.doors.forEach((d) => { if (!d.locked) { d.t = d.target = 1; } });
  let min = 9; const seen = new Set(), inp = { x: 0, y: 1, run };
  for (let i = 0; i < steps; i++) {
    if (i % 25 === 0) { p.yaw += (r() - 0.5) * 2.4; inp.x = (r() - 0.5) * 1.2; }
    const a = [p.x, p.z]; p.update(dtf(r), inp);
    for (const s of all) assert.ok(!cross([...a, p.x, p.z], s), `壁を通り抜けた seed=${seed} step=${i}`);
    min = Math.min(min, w.clearance(p.x, p.z));
    const room = w.roomAt(p.x, p.z); assert.ok(room, "建物の外に出た"); seen.add(room.id);
  }
  return { min, seen };
}

test("でたらめに歩き回っても壁・家具・扉を抜けない（60fps / 不安定な低fps / 早歩き）", () => {
  for (let s = 1; s <= 12; s++) {
    const dt = s % 3 === 0 ? () => 1 / 60 : s % 3 === 1 ? (r) => 0.016 + r() * 0.2 : () => 0.1;
    const { min } = wander(s, 4000, dt, s % 2);
    assert.ok(min > BODY_R - 0.003, `壁までの距離 ${min}`);
  }
});

test("壁の全区間に正面・斜めから突進しても止まる", () => {
  const w = new World(man); let n = 0;
  for (const s of all) {
    const mx = (s[0] + s[2]) / 2, mz = (s[1] + s[3]) / 2, L = Math.hypot(s[2] - s[0], s[3] - s[1]);
    for (const a of [-0.9, 0, 0.9]) {
      const nx = (s[3] - s[1]) / L, nz = -(s[2] - s[0]) / L, d = [nx * Math.cos(a) - nz * Math.sin(a), nx * Math.sin(a) + nz * Math.cos(a)];
      const st = { x: mx + d[0] * 0.5, z: mz + d[1] * 0.5 };
      if (!w.canStand(st.x, st.z)) continue;
      const q = w.move(st, -d[0] * 3, -d[1] * 3); n++;
      assert.ok(w.clearance(q.x, q.z) > BODY_R - 0.003);
      for (const t of all) assert.ok(!cross([st.x, st.z, q.x, q.z], t) || Math.hypot(q.x - st.x, q.z - st.z) > 0.6);
    }
  }
  assert.ok(n > 40, "検査した数 " + n);
});

// 扉は1枚ずつ開け閉めできるので「開いた状態か閉じた状態のどちらかで通れる」場所を通行可とする
function reach(open) {
  const shut = new World(man), wide = man.doors.map((d) => { const w = new World({ ...man, doors: [d], colliders: { walk: [], camera: [] } }); w.doors[0].t = 1; return w; });
  const close = man.doors.map((d) => new World({ ...man, doors: [d], colliders: { walk: [], camera: [] } }));
  const bare = new World({ ...man, doors: [] });
  const ok = (x, z) => open ? bare.canStand(x, z) && man.doors.every((d, i) => close[i].clearance(x, z) >= BODY_R || (!d.locked && wide[i].clearance(x, z) >= BODY_R)) : shut.canStand(x, z);
  const g = 0.07, seen = new Set(["0,0"]), rooms = new Set(), q = [[0, 0]];
  while (q.length) {
    const [i, j] = q.pop();
    rooms.add(bare.roomAt(man.spawn.at[0] + i * g, man.spawn.at[1] + j * g).id);
    for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const k = i + a + "," + (j + b);
      if (!seen.has(k) && ok(man.spawn.at[0] + (i + a) * g, man.spawn.at[1] + (j + b) * g)) { seen.add(k); q.push([i + a, j + b]); }
    }
  }
  return rooms;
}
test("開始位置に立てる", () => assert.ok(new World(man).canStand(...man.spawn.at)));
test("家具や壁の中には立てない（間取り図タップでの移動）", () => {
  const w = new World(man);
  if (man.id === "testfield_1ldk") { assert.ok(!w.canStand(5.78, 1.0), "ベッドの中"); assert.ok(w.canStand(3.18, 5.5)); }
});
test("扉を開ければ全部の部屋に歩いて行ける。閉めれば行けない", () => {
  const a = reach(true), need = man.rooms.filter((r) => r.kind !== "storage").map((r) => r.id);
  assert.deepEqual(need.filter((r) => !a.has(r)), []);
  assert.ok(reach(false).size < a.size);
});

test("閉まる扉は人を壁に押し込まず、離れると閉まりきる", () => {
  for (const d0 of man.doors.filter((d) => !d.locked)) {
    const w = new World(man), d = w.doors.find((q) => q.id === d0.id); d.t = d.target = 1;
    const p = { x: d.center[0], z: d.center[1] };
    if (w.clearance(p.x, p.z) < BODY_R) continue;
    w.toggle(d.id, false);
    for (let i = 0; i < 120; i++) w.updateDoors(1 / 60, p);
    assert.ok(w.clearance(p.x, p.z) > BODY_R - 0.003, d.name);
    assert.ok(d.t > 0 && d.blocked, d.name + " が人に当たらず閉まった");
    for (let i = 0; i < 120; i++) w.updateDoors(1 / 60, { x: -99, z: -99 });
    assert.equal(d.t, 0);
  }
});

test("手の届く所から開けた扉は、自分に当たっても開ききる", () => {
  let ok = 0; const stuck = {};
  for (const c of man.doors.filter((d) => !d.locked)) for (let dx = -1.2; dx <= 1.2; dx += 0.15) for (let dz = -1.2; dz <= 1.2; dz += 0.15) {
    const w = new World(man), d = w.doors.find((q) => q.id === c.id), p = { x: c.center[0] + dx, z: c.center[1] + dz };
    if (!w.canStand(p.x, p.z)) continue;
    const r = w.reachable(p.x, p.z, Math.atan2(-dx, dz));
    if (!r || r.id !== c.id) continue;
    w.toggle(c.id);
    for (let i = 0; i < 120; i++) { w.updateDoors(1 / 60, p); assert.ok(w.canStand(p.x, p.z), c.id + " で壁に押し込まれた"); }
    if (d.t === 1) ok++; else stuck[c.id] = (stuck[c.id] || 0) + 1;
  }
  // 壁際でよける場所がないときは扉が止まり、画面に「少し離れてください」と出す
  const n = Object.values(stuck).reduce((a, b) => a + b, 0);
  assert.ok(ok > 50 && n / (ok + n) < 0.08, JSON.stringify({ ok, stuck }));
});
test("施錠した玄関ドアは開かない", () => {
  const w = new World(man);
  for (const d of w.doors.filter((q) => q.locked)) assert.equal(w.toggle(d.id), false);
});

test("三人称カメラは壁・天井・床にめり込まない", () => {
  const w = new World(man), r = rng(5); let n = 0;
  while (n < 3000) {
    const room = man.rooms[Math.floor(r() * man.rooms.length)], xs = room.polygon.map((p) => p[0]), zs = room.polygon.map((p) => p[1]);
    const x = Math.min(...xs) + r() * (Math.max(...xs) - Math.min(...xs)), z = Math.min(...zs) + r() * (Math.max(...zs) - Math.min(...zs));
    if (!w.canStand(x, z)) continue;
    n++;
    const yaw = r() * 6.28, c = w.cameraBack({ x, y: 1.5 + w.roomAt(x, z).floor_z, z }, yaw, (r() - 0.5) * 2.4, 3);
    assert.ok(w.clearance(c.x, c.z, true) >= CAM_R - 0.021, "カメラが壁に近すぎる");
    for (const s of man.colliders.camera) assert.ok(!cross([x, z, c.x, c.z], s), "カメラが壁の向こう");
    const top = w.roomAt(x, z); if (top.kind !== "outdoor") assert.ok(c.y < top.ceiling_h);
    assert.ok(c.y > 0);
  }
});

test("壁の向こうの扉は操作できない", () => {
  const w = new World(man), r = rng(9);
  for (let i = 0; i < 2000; i++) {
    const room = man.rooms[Math.floor(r() * man.rooms.length)], [a, b] = [room.polygon[0], room.polygon[2]];
    const x = a[0] + r() * (b[0] - a[0]), z = a[1] + r() * (b[1] - a[1]); if (!w.canStand(x, z)) continue;
    const d = w.reachable(x, z, r() * 6.28);
    if (d) for (const s of man.colliders.camera) {
      const t = 1 - 0.25 / Math.max(0.26, Math.hypot(d.center[0] - x, d.center[1] - z));
      assert.ok(!cross([x, z, x + (d.center[0] - x) * t, z + (d.center[1] - z) * t], s));
    }
  }
});

test("歩く速さはフレームレートに左右されない", () => {
  const go = (fps) => { const w = new World({ rooms: [{ id: "a", polygon: [[-50, -50], [50, -50], [50, 50], [-50, 50]], floor_z: 0 }], colliders: { walk: [], camera: [] }, doors: [] }); const p = new Player(w, { at: [0, 0], yaw: 90 }); for (let i = 0; i < fps * 4; i++) p.update(1 / fps, { x: 0, y: 1 }); return p.x; };
  const a = go(120), b = go(20); assert.ok(a > 5 && Math.abs(a - b) / a < 0.03, `${a} ${b}`);
});

test("入力をやめると止まり、描画を休める", () => {
  const w = new World(man), p = new Player(w, man.spawn);
  for (let i = 0; i < 60; i++) p.update(1 / 60, { x: 0, y: 1 });
  let k = 0; while (p.update(1 / 60, {}) && k < 200) k++;
  assert.ok(k < 90); assert.equal(p.update(1 / 60, {}), false);
});
