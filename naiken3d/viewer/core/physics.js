// 移動・当たり判定・建具・カメラの計算。描画に依存しない（Nodeで単体試験できる）。
// 平面座標は x = 図の右, z = 図の下。角度 yaw は 0 = 図の上向き、時計回りが正。

export const BODY_R = 0.22;      // 人の半径(m)
export const CAM_R = 0.12;       // カメラの半径。near面が壁にめり込まない余裕
const CELL = 1.0;

export const forward = (yaw) => [Math.sin(yaw), -Math.cos(yaw)];

export function closest(px, pz, s) {
  const dx = s[2] - s[0], dz = s[3] - s[1];
  const L = dx * dx + dz * dz;
  const t = L ? Math.max(0, Math.min(1, ((px - s[0]) * dx + (pz - s[1]) * dz) / L)) : 0;
  return [s[0] + dx * t, s[1] + dz * t];
}

export function inPoly(x, z, poly) {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i], [xj, zj] = poly[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
  }
  return c;
}

class Grid {
  constructor(segs) {
    this.m = new Map();
    segs.forEach((s, i) => {
      const [x0, x1] = [Math.min(s[0], s[2]), Math.max(s[0], s[2])];
      const [z0, z1] = [Math.min(s[1], s[3]), Math.max(s[1], s[3])];
      for (let a = Math.floor((x0 - 0.5) / CELL); a <= Math.floor((x1 + 0.5) / CELL); a++)
        for (let b = Math.floor((z0 - 0.5) / CELL); b <= Math.floor((z1 + 0.5) / CELL); b++) {
          const k = a + "," + b;
          if (!this.m.has(k)) this.m.set(k, []);
          this.m.get(k).push(segs[i]);
        }
    });
  }
  near(x, z) { return this.m.get(Math.floor(x / CELL) + "," + Math.floor(z / CELL)) || []; }
}

export class World {
  constructor(man) {
    this.rooms = man.rooms;
    this.solid = man.colliders.walk;
    this.walk = new Grid(man.colliders.walk);
    this.cam = new Grid(man.colliders.camera);
    this.doors = man.doors.map((d) => ({ ...d, t: 0, target: 0, blocked: false }));
  }

  // 建具1枚の現在の線分
  leafSeg(lf, t) {
    const [px, pz] = lf.pivot, [vx, vz] = lf.vec;
    if (lf.type === "slide") {
      const ox = px + lf.slide[0] * t, oz = pz + lf.slide[1] * t;
      return [ox, oz, ox + vx, oz + vz];
    }
    const a = lf.angle * t, c = Math.cos(a), s = Math.sin(a);
    return [px, pz, px + vx * c - vz * s, pz + vx * s + vz * c];
  }

  doorSegs() { return this.doors.flatMap((d) => d.leaves.map((l) => this.leafSeg(l, d.t))); }

  clearance(x, z, camera = false) {
    let m = Infinity;
    const g = camera ? this.cam : this.walk;
    for (const s of g.near(x, z)) { const c = closest(x, z, s); m = Math.min(m, Math.hypot(x - c[0], z - c[1])); }
    for (const s of this.doorSegs()) { const c = closest(x, z, s); m = Math.min(m, Math.hypot(x - c[0], z - c[1]) - 0.018); }
    return m;
  }

  // 壁や家具の「中」か（輪郭線を横切る回数の偶奇で判定）
  inside(x, z) {
    let c = false;
    for (const s of this.solid) if (s[1] > z !== s[3] > z && x < ((s[2] - s[0]) * (z - s[1])) / (s[3] - s[1]) + s[0]) c = !c;
    return c;
  }
  canStand(x, z) { return !!this.roomAt(x, z) && !this.inside(x, z) && this.clearance(x, z) >= BODY_R; }

  roomAt(x, z) { return this.rooms.find((r) => inPoly(x, z, r.polygon)) || null; }

  // 押し戻し。角では複数の面から順に離す。離しきれなければ動かさない。
  move(p, dx, dz) {
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.04));
    let x = p.x, z = p.z;
    const ds = this.doorSegs();
    for (let i = 0; i < n; i++) {
      let nx = x + dx / n, nz = z + dz / n, ok = false;
      for (let k = 0; k < 6 && !ok; k++) {
        ok = true;
        let deep = 1e-5, push = null;
        const test = (s, r) => {
          const c = closest(nx, nz, s), ex = nx - c[0], ez = nz - c[1], d = Math.hypot(ex, ez);
          if (r - d > deep) { deep = r - d; push = d > 1e-6 ? [ex / d, ez / d] : [-dx, -dz]; }
        };
        for (const s of this.walk.near(nx, nz)) test(s, BODY_R);
        for (const s of ds) test(s, BODY_R + 0.018);
        if (push) { nx += push[0] * (deep + 1e-5); nz += push[1] * (deep + 1e-5); ok = false; }
      }
      if (!ok) break;
      x = nx; z = nz;
    }
    return { x, z };
  }

  toggle(id, open) {
    const d = this.doors.find((q) => q.id === id);
    if (!d || d.locked) return false;
    d.target = open === undefined ? (d.target ? 0 : 1) : open ? 1 : 0;
    return true;
  }

  // 建具を動かす。人に触れる位置へは進めない（人を壁に押し込まない）。
  updateDoors(dt, p) {
    let moving = false;
    for (const d of this.doors) {
      d.blocked = false;
      if (d.t === d.target) continue;
      let left = dt / 0.75;
      while (left > 1e-9 && d.t !== d.target) {
        const st = Math.min(0.02, left); left -= st;
        const nt = d.target > d.t ? Math.min(d.target, d.t + st) : Math.max(d.target, d.t - st);
        const hit = d.leaves.some((l) => {
          const s = this.leafSeg(l, nt), c = closest(p.x, p.z, s);
          return Math.hypot(p.x - c[0], p.z - c[1]) < BODY_R + 0.018;
        });
        if (hit && !(d.target === 1 && this.stepAside(d, nt, p))) { d.blocked = true; break; }
        d.t = nt; moving = true;
      }
    }
    return moving;
  }

  // 開く扉に当たるときは、本人が一歩よける。よける余地がなければ動かさない（扉のほうが止まる）。
  stepAside(d, nt, p) {
    const t0 = d.t, [ux, uz] = d.u;
    d.t = nt;
    let ok = false;
    for (const k of [1e-4, 0.04, -0.04, 0.08, -0.08]) {        // まず後ろへ。壁があれば扉に沿って横へ
      const q = this.move(p, ux * k, uz * k);
      if (Math.hypot(q.x - p.x, q.z - p.z) < 0.14 && this.canStand(q.x, q.z)) { p.x = q.x; p.z = q.z; ok = true; break; }
    }
    d.t = t0;
    return ok;
  }

  // 手の届く建具。壁の向こうの建具は選ばない。
  reachable(x, z, yaw, max = 1.7) {
    const f = forward(yaw);
    let best = null, bs = Infinity;                // 近さだけでなく、正面を向いている扉を優先する
    for (const d of this.doors) {
      const vx = d.center[0] - x, vz = d.center[1] - z, L = Math.hypot(vx, vz);
      const face = L > 0.05 ? (vx * f[0] + vz * f[1]) / L : 1, score = L + (1 - face) * 0.6;
      if (L > max || score > bs || (L > 0.5 && face < 0.35)) continue;
      let ok = true;
      for (let t = 0.1; t < L - 0.25 && ok; t += 0.05) {
        const qx = x + (vx / L) * t, qz = z + (vz / L) * t;
        for (const s of this.cam.near(qx, qz)) { const c = closest(qx, qz, s); if (Math.hypot(qx - c[0], qz - c[1]) < 0.03) { ok = false; break; } }
      }
      if (ok) { best = d; bs = score; }
    }
    return best;
  }

  // 三人称カメラ: 頭から後ろへ伸ばし、壁・天井・床に触れる手前で止める。
  cameraBack(head, yaw, pitch, want) {
    const f = forward(yaw), ch = Math.cos(pitch), sh = Math.sin(pitch);
    const room = this.roomAt(head.x, head.z);
    const top = (room && room.kind !== "outdoor" ? room.ceiling_h : 9) - CAM_R, bottom = CAM_R;
    let d = 0;
    for (let t = 0.02; t <= want + 1e-9; t += 0.02) {
      const x = head.x - f[0] * ch * t, z = head.z - f[1] * ch * t, y = head.y - sh * t;
      if (y > top || y < bottom || this.clearance(x, z, true) < CAM_R) break;
      d = t;
    }
    return { d, x: head.x - f[0] * ch * d, y: head.y - sh * d, z: head.z - f[1] * ch * d };
  }
}

export class Player {
  constructor(world, spawn) {
    this.w = world; this.x = spawn.at[0]; this.z = spawn.at[1];
    this.yaw = (spawn.yaw * Math.PI) / 180; this.pitch = 0;
    this.vx = 0; this.vz = 0; this.y = this.floor(); this.dist = 0; this.back = 2.0;
  }
  floor() { const r = this.w.roomAt(this.x, this.z); return r ? r.floor_z : 0; }
  // input: {x: 右+, y: 前+ (-1..1), run}
  update(dt, input) {
    dt = Math.min(dt, 0.1);
    let ix = input.x || 0, iy = input.y || 0;
    const m = Math.hypot(ix, iy); if (m > 1) { ix /= m; iy /= m; }
    const sp = input.run ? 2.6 : 1.35, f = forward(this.yaw), r = [-f[1], f[0]];
    const k = 1 - Math.exp(-dt * 11);
    this.vx += ((f[0] * iy + r[0] * ix) * sp - this.vx) * k;
    this.vz += ((f[1] * iy + r[1] * ix) * sp - this.vz) * k;
    if (!m && Math.hypot(this.vx, this.vz) < 0.01) this.vx = this.vz = 0;
    const q = this.w.move(this, this.vx * dt, this.vz * dt);
    const s = Math.hypot(q.x - this.x, q.z - this.z);
    this.dist += s; this.speed = dt ? s / dt : 0;
    this.x = q.x; this.z = q.z;
    const fy = this.floor(); this.y += (fy - this.y) * (1 - Math.exp(-dt * 14));
    if (Math.abs(fy - this.y) < 1e-4) this.y = fy;
    return s > 1e-6 || m > 0 || this.y !== fy;
  }
  look(dx, dy) {
    this.yaw = (this.yaw + dx) % (Math.PI * 2);
    this.pitch = Math.max(-1.4, Math.min(1.4, this.pitch + dy));
  }
}
