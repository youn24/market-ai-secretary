import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { World, Player } from "./core/physics.js";

// ライトマップに間接光が入っているので、環境マップからは映り込みだけを使う（二重に明るくしない）。
THREE.ShaderChunk.lights_fragment_maps = THREE.ShaderChunk.lights_fragment_maps.replace(
  /iblIrradiance \+= getIBLIrradiance\( geometryNormal \);/,
  "#ifndef USE_LIGHTMAP\n iblIrradiance += getIBLIrradiance( geometryNormal );\n#endif");

const $ = (id) => document.getElementById(id);
const A = window.NAIKEN_ASSETS || null;           // 1ファイル版では素材が埋め込まれている
const url = (n) => (A ? A[n] : n);
const text = async (n) => (A ? new TextDecoder().decode(bytes(A[n])) : (await fetch(n)).text());
const bytes = (d) => Uint8Array.from(atob(d.slice(d.indexOf(",") + 1)), (c) => c.charCodeAt(0));

const S = { mode: "fp", eye: 1.55, ready: false, dirty: true, dpr: Math.min(window.devicePixelRatio || 1, 2), frames: 0 };
const key = new Set();
const stick = { x: 0, y: 0 };
let man, lib, world, player, renderer, scene, camera, person, cut, statics = [], nodes = {}, orbit;

async function boot() {
  const step = (t) => ($("load").textContent = t);
  man = JSON.parse(await text("manifest.json"));
  lib = JSON.parse(await text("materials.json"));
  document.title = man.title;
  $("title").textContent = man.title;
  $("tag").textContent = { FICTIONAL: "検証用・架空", PROVISIONAL: "仮モデル", VERIFIED: "実測照合済み" }[man.status];
  step("部屋の形を読み込み中");
  const buf = A ? bytes(A["model.glb"]).buffer : await (await fetch("model.glb")).arrayBuffer();
  const gltf = await new GLTFLoader().parseAsync(buf, "");

  renderer = new THREE.WebGLRenderer({ canvas: $("c"), antialias: true, powerPreference: "high-performance" });
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.12;
  scene = new THREE.Scene();
  scene.background = sky();
  camera = new THREE.PerspectiveCamera(70, 1, 0.04, 60);
  camera.rotation.order = "YXZ";

  step("光の情報を読み込み中");
  const tl = new THREE.TextureLoader(), cache = {};
  const tex = async (n, srgb) => {
    if (cache[n]) return cache[n];
    const t = await tl.loadAsync(url(n));
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.flipY = false;
    return (cache[n] = t);
  };
  const lms = {};
  for (const [k, l] of Object.entries(man.lightmaps)) {
    lms[k] = await tex(l.file, true);
    lms[k].channel = 1;
    lms[k].anisotropy = 4;
  }
  const mats = {};
  const matFor = async (name, set) => {
    const id = name + "@" + set;
    if (mats[id]) return mats[id];
    const [kind, room] = name.split("|"), p = lib[kind];
    if (kind === "cap") return (mats[id] = new THREE.MeshBasicMaterial({ color: 0x3a3f45 }));
    if (kind === "lamp") return (mats[id] = new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }));
    const m = new THREE.MeshStandardMaterial({ roughness: p.rough, metalness: p.metal || 0 });
    m.name = name; m.userData.room = room;
    const wrap = async (f, srgb) => {
      const t = (await tex("tex/" + f + ".webp", srgb)).clone();
      t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.setScalar(1 / p.tile); t.anisotropy = 8; t.needsUpdate = true;
      return t;
    };
    if (p.tex) m.map = await wrap(p.tex, true); else m.color.setRGB(...p.color, THREE.SRGBColorSpace);
    if (p.normal) { m.normalMap = await wrap(p.normal, false); m.normalScale.setScalar(p.nscale); }
    if (p.opacity) { m.transparent = true; m.opacity = p.opacity; m.depthWrite = false; m.side = THREE.DoubleSide; }
    else if (lms[set]) { m.lightMap = lms[set]; m.lightMapIntensity = man.lightmaps[set].intensity; }
    return (mats[id] = m);
  };
  const list = [];
  gltf.scene.traverse((o) => o.isMesh && list.push(o));
  for (const o of list) {
    let top = o; while (top.parent !== gltf.scene) top = top.parent;
    const set = top.name.startsWith("door_") ? "doors" : "static";
    o.material = await matFor(o.material.name, set);
    o.matrixAutoUpdate = true;
  }
  for (const n of [...gltf.scene.children]) { nodes[n.name] = n; scene.add(n); }
  cut = nodes.cut; cut.visible = false;

  world = new World(man);
  for (const d of world.doors) for (const l of d.leaves) { l.obj = nodes[l.node]; l.obj.userData.door = d.id; l.base = l.obj.position.clone(); }
  player = new Player(world, man.spawn);
  person = makePerson(); scene.add(person);
  step("映り込みを計算中");
  reflections(Object.values(mats));
  orbitInit(); ui(); resize();
  addEventListener("resize", resize);
  S.ready = true;
  document.body.classList.add("ready");
  apply(); draw();
  let last = performance.now(), slow = 0, cnt = 0;
  renderer.setAnimationLoop((now) => {
    const dt = (now - last) / 1000; last = now;
    if (S.manual) return;
    if (tick(dt) || S.dirty) {
      draw();
      if (dt < 0.2) { slow += dt; if (++cnt === 45) { if (slow / cnt > 0.027 && S.dpr > 1) { S.dpr = Math.max(1, S.dpr - 0.25); resize(); } slow = cnt = 0; } }
    } else slow = cnt = 0;
  });
}

function sky() {
  const c = document.createElement("canvas"); c.width = 16; c.height = 256;
  const g = c.getContext("2d"), q = g.createLinearGradient(0, 0, 0, 256);
  q.addColorStop(0, "#a9cbe8"); q.addColorStop(0.48, "#eef4f8"); q.addColorStop(0.52, "#dfe3e4"); q.addColorStop(1, "#b9bfc0");
  g.fillStyle = q; g.fillRect(0, 0, 16, 256);
  const t = new THREE.CanvasTexture(c); t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// 部屋ごとに1回だけ周囲を撮り、床や金物の映り込みに使う。
function reflections(mats) {
  const pm = new THREE.PMREMGenerator(renderer), env = {};
  person.visible = false;
  const tm = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping;
  for (const r of man.rooms) {
    const xs = r.polygon.map((p) => p[0]), zs = r.polygon.map((p) => p[1]);
    let x = (Math.min(...xs) + Math.max(...xs)) / 2, z = (Math.min(...zs) + Math.max(...zs)) / 2;
    const rt = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType });
    const cc = new THREE.CubeCamera(0.05, 40, rt);
    cc.position.set(x, 1.45, z); scene.add(cc); cc.update(renderer, scene); scene.remove(cc);
    env[r.id] = pm.fromCubemap(rt.texture).texture; rt.dispose();
  }
  renderer.toneMapping = tm;
  const any = env[man.rooms.find((r) => r.kind === "room").id];
  for (const m of mats) if (m.isMeshStandardMaterial) { m.envMap = env[m.userData.room] || any; m.envMapIntensity = 0.85; m.needsUpdate = true; }
  S.env = env; pm.dispose(); person.visible = true;
}

// 縮尺確認を兼ねた身長1.70mの人形
function makePerson() {
  const g = new THREE.Group(), skin = new THREE.MeshStandardMaterial({ color: 0xd9ad8c, roughness: 0.8 });
  const top = new THREE.MeshStandardMaterial({ color: 0x3f6f86, roughness: 0.9 }), bot = new THREE.MeshStandardMaterial({ color: 0x33363c, roughness: 0.9 });
  const hair = new THREE.MeshStandardMaterial({ color: 0x2b211c, roughness: 0.9 });
  const cap = (r, h, m, x, y, z, p = g) => { const o = new THREE.Mesh(new THREE.CapsuleGeometry(r, h - 2 * r, 6, 14), m); o.position.set(x, y, z); p.add(o); return o; };
  cap(0.15, 0.56, top, 0, 1.15, 0).scale.z = 0.72;
  cap(0.05, 0.14, skin, 0, 1.44, 0);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.1, 20, 16), skin); head.scale.set(0.9, 1.15, 1); head.position.y = 1.575; g.add(head);
  const hr = new THREE.Mesh(new THREE.SphereGeometry(0.106, 20, 12, 0, Math.PI * 2, 0, 1.75), hair); hr.scale.set(0.95, 1.13, 1.05); hr.position.set(0, 1.58, 0.012); g.add(hr);
  const limb = (x, y, parts) => { const p = new THREE.Group(); p.position.set(x, y, 0); parts.forEach(([r, h, m, dy, dz]) => cap(r, h, m, 0, dy, dz || 0, p)); g.add(p); return p; };
  g.userData.legs = [-1, 1].map((s) => limb(s * 0.085, 0.9, [[0.072, 0.84, bot, -0.45], [0.045, 0.24, hair, -0.855, -0.05]]));
  g.userData.legs.forEach((l) => { l.children[1].rotation.x = Math.PI / 2; });
  g.userData.arms = [-1, 1].map((s) => limb(s * 0.2, 1.38, [[0.045, 0.34, top, -0.15], [0.036, 0.32, skin, -0.42]]));
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const q = c.getContext("2d"), gr = q.createRadialGradient(32, 32, 4, 32, 32, 32);
  gr.addColorStop(0, "rgba(0,0,0,.5)"); gr.addColorStop(1, "rgba(0,0,0,0)"); q.fillStyle = gr; q.fillRect(0, 0, 64, 64);
  const sh = new THREE.Mesh(new THREE.PlaneGeometry(0.75, 0.75), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  sh.rotation.x = -Math.PI / 2; sh.position.y = 0.018; sh.name = "shadow"; g.add(sh);
  g.userData.mats = [skin, top, bot, hair];
  return g;
}

function orbitInit() {
  const xs = man.rooms.flatMap((r) => r.polygon.map((p) => p[0])), zs = man.rooms.flatMap((r) => r.polygon.map((p) => p[1]));
  const b = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)];
  orbit = { cx: (b[0] + b[1]) / 2, cz: (b[2] + b[3]) / 2, size: Math.hypot(b[1] - b[0], b[3] - b[2]), yaw: 0.5, pitch: 0.95, zoom: 1, b };
}

function tick(dt) {
  const k = (a, b) => (key.has(a) || key.has(b) ? 1 : 0);
  const input = {
    x: stick.x + k("KeyD", "-") - k("KeyA", "-"), y: stick.y + k("KeyW", "ArrowUp") - k("KeyS", "ArrowDown"),
    run: k("ShiftLeft", "ShiftRight") || Math.hypot(stick.x, stick.y) > 0.97,
  };
  return advance(dt, input, (k("ArrowRight", "-") - k("ArrowLeft", "-")) * 1.9 * dt);
}

function advance(dt, input, turn = 0) {
  if (turn) player.look(turn, 0);
  const a = S.mode === "doll" ? false : player.update(dt, input);
  const b = world.updateDoors(Math.min(dt, 0.1), player);
  if (a || b || turn) apply();
  return a || b || !!turn;
}

function apply() {
  for (const d of world.doors) for (const l of d.leaves) {
    if (l.type === "slide") l.obj.position.set(l.base.x + l.slide[0] * d.t, l.base.y, l.base.z + l.slide[1] * d.t);
    else l.obj.rotation.y = -l.angle * d.t;
  }
  const doll = S.mode === "doll";
  cut.visible = doll;
  renderer.clippingPlanes = doll ? [new THREE.Plane(new THREE.Vector3(0, -1, 0), man.cut)] : [];
  person.position.set(player.x, player.y, player.z);
  person.rotation.y = -player.yaw;
  const sw = Math.sin(player.dist * 4.6) * Math.min(1, (player.speed || 0) / 1.2) * 0.5;
  person.userData.legs.forEach((l, i) => (l.rotation.x = i ? sw : -sw));
  person.userData.arms.forEach((l, i) => (l.rotation.x = (i ? -sw : sw) * 0.7));
  const room = world.roomAt(player.x, player.z);
  if (room && S.lastRoom !== room.id) { S.lastRoom = room.id; for (const m of person.userData.mats) { m.envMap = S.env[room.id]; m.envMapIntensity = 1.3; m.needsUpdate = true; } }
  if (doll) {
    const fit = (orbit.size * 0.62) / Math.tan((camera.fov * Math.PI) / 360) / Math.min(1, camera.aspect) / orbit.zoom;
    const c = Math.cos(orbit.pitch);
    camera.position.set(orbit.cx + Math.sin(orbit.yaw) * c * fit, Math.sin(orbit.pitch) * fit, orbit.cz + Math.cos(orbit.yaw) * c * fit);
    camera.lookAt(orbit.cx, 0.6, orbit.cz);
    person.visible = true;
  } else if (S.mode === "fp") {
    camera.position.set(player.x, player.y + S.eye, player.z);
    camera.rotation.set(player.pitch, -player.yaw, 0);
    person.visible = false;
  } else {
    const c = world.cameraBack({ x: player.x, y: player.y + 1.5, z: player.z }, player.yaw, player.pitch - 0.12, player.back);
    camera.position.set(c.x, c.y, c.z);
    camera.rotation.set(player.pitch - 0.12, -player.yaw, 0);
    S.camDist = c.d; person.visible = c.d > 0.62;
  }
  const near = doll ? null : world.reachable(player.x, player.z, player.yaw);
  S.near = near; const b = $("act");
  b.hidden = !near;
  if (near) b.textContent = near.locked ? `${near.name}（開きません）` : near.blocked ? "扉に近すぎます。少し離れてください" : `${near.name}を${near.target ? "閉める" : "開ける"}`;
  $("room").textContent = room ? room.name : "";
  $("dim").textContent = room ? roomText(room) : "";
  map();
  S.dirty = true;
}

const roomText = (r) => {
  const p = r.polygon.map((q) => q[0]), q = r.polygon.map((w) => w[1]);
  return `壁芯 ${(Math.max(...p) - Math.min(...p)).toFixed(2)}×${(Math.max(...q) - Math.min(...q)).toFixed(2)}m` + (r.kind === "outdoor" ? "" : `・天井 ${r.ceiling_h.toFixed(2)}m`);
};

function draw() { renderer.render(scene, camera); S.dirty = false; S.frames++; }

function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setPixelRatio(S.dpr); renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.fov = w < h ? 78 : 66;          // 縦持ちでも左右が狭くなりすぎない画角
  camera.updateProjectionMatrix();
  apply();
}

function map() {
  const c = $("map"), g = c.getContext("2d"), b = orbit.b, W = c.width, H = c.height;
  const k = Math.min((W - 16) / (b[1] - b[0]), (H - 16) / (b[3] - b[2]));
  const ox = (W - (b[1] - b[0]) * k) / 2 - b[0] * k, oz = (H - (b[3] - b[2]) * k) / 2 - b[2] * k;
  S.map = { k, ox, oz };
  g.clearRect(0, 0, W, H);
  const here = world.roomAt(player.x, player.z);
  for (const r of man.rooms) {
    g.beginPath(); r.polygon.forEach((p, i) => g[i ? "lineTo" : "moveTo"](p[0] * k + ox, p[1] * k + oz)); g.closePath();
    g.fillStyle = r === here ? "#f6d6b4" : "#f7f5f1"; g.fill();
  }
  g.strokeStyle = "#39424a"; g.lineWidth = 2; g.beginPath();
  for (const s of man.colliders.camera) { g.moveTo(s[0] * k + ox, s[1] * k + oz); g.lineTo(s[2] * k + ox, s[3] * k + oz); }
  g.stroke();
  g.strokeStyle = "#c2703a"; g.beginPath();
  for (const s of world.doorSegs()) { g.moveTo(s[0] * k + ox, s[1] * k + oz); g.lineTo(s[2] * k + ox, s[3] * k + oz); }
  g.stroke();
  g.save(); g.translate(player.x * k + ox, player.z * k + oz); g.rotate(player.yaw);
  g.fillStyle = "#b3361e"; g.beginPath(); g.moveTo(0, -13); g.lineTo(8, 9); g.lineTo(0, 5); g.lineTo(-8, 9); g.closePath(); g.fill(); g.restore();
}

function setMode(m) {
  S.mode = m;
  for (const b of document.querySelectorAll("[data-mode]")) b.setAttribute("aria-pressed", b.dataset.mode === m);
  document.body.dataset.mode = m;
  apply();
}

function ui() {
  const cv = $("c"), st = $("stick"), knob = $("knob");
  for (const b of document.querySelectorAll("[data-mode]")) b.onclick = () => setMode(b.dataset.mode);
  $("act").onclick = () => { if (S.near) { world.toggle(S.near.id); apply(); } };
  $("eye").onchange = (e) => { S.eye = +e.target.value; apply(); };
  $("info").onclick = () => { const p = $("panel"); p.hidden = !p.hidden; $("info").setAttribute("aria-expanded", !p.hidden); };
  $("close").onclick = () => $("info").click();
  panel();
  // 仮想スティック
  let sid = null;
  const sm = (e) => {
    const r = st.getBoundingClientRect(), R = r.width / 2 - 12;
    let x = (e.clientX - r.left - r.width / 2) / R, y = (e.clientY - r.top - r.height / 2) / R;
    const m = Math.hypot(x, y); if (m > 1) { x /= m; y /= m; }
    const dead = Math.hypot(x, y) < 0.12;
    stick.x = dead ? 0 : x; stick.y = dead ? 0 : -y;
    knob.style.transform = `translate(${x * R}px,${y * R}px)`;
  };
  const se = (e) => { if (e.pointerId !== sid) return; sid = null; stick.x = stick.y = 0; knob.style.transform = ""; };
  st.addEventListener("pointerdown", (e) => { sid = e.pointerId; try { st.setPointerCapture(sid); } catch {} sm(e); });
  st.addEventListener("pointermove", (e) => e.pointerId === sid && sm(e));
  for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) st.addEventListener(t, se);
  // 視点: ドラッグ、2本指で拡大、軽いタップで扉
  const P = new Map(); let pinch = 0;
  cv.addEventListener("pointerdown", (e) => { try { cv.setPointerCapture(e.pointerId); } catch {} P.set(e.pointerId, { x: e.clientX, y: e.clientY, d: 0, t: performance.now() }); pinch = 0; });
  cv.addEventListener("pointermove", (e) => {
    const p = P.get(e.pointerId); if (!p) return;
    const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY; p.d += Math.hypot(dx, dy);
    if (P.size === 2) {
      const [a, b] = [...P.values()], L = Math.hypot(a.x - b.x, a.y - b.y); if (pinch) zoom(L / pinch); pinch = L;
    } else if (S.mode === "doll") { orbit.yaw -= dx * 0.007; orbit.pitch = Math.max(0.2, Math.min(1.5, orbit.pitch + dy * 0.006)); }
    else { const k = 2.4 / Math.min(innerWidth, 700); player.look(-dx * k * (e.pointerType === "mouse" ? -1 : 1), (e.pointerType === "mouse" ? -1 : 1) * dy * k); }
    apply();
  });
  const up = (e) => {
    const p = P.get(e.pointerId); P.delete(e.pointerId); pinch = 0;
    if (p && e.type === "pointerup" && p.d < 8 && performance.now() - p.t < 350 && S.mode !== "doll") tap(e);
  };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  cv.addEventListener("wheel", (e) => { e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.001)); apply(); }, { passive: false });
  addEventListener("gesturestart", (e) => e.preventDefault());
  addEventListener("keydown", (e) => {
    if (e.target.matches("select,input")) return;
    if (e.code.startsWith("Arrow")) e.preventDefault();
    if (e.repeat) return; key.add(e.code);
    if (e.code === "KeyE") $("act").click();
    if (e.code === "KeyV") setMode(S.mode === "fp" ? "tp" : "fp");
  });
  addEventListener("keyup", (e) => key.delete(e.code));
  const clear = () => { key.clear(); stick.x = stick.y = 0; knob.style.transform = ""; };
  addEventListener("blur", clear); document.addEventListener("visibilitychange", clear);
  $("map").onclick = (e) => {
    const r = e.target.getBoundingClientRect(), q = e.target.width / r.width;
    go(((e.clientX - r.left) * q - S.map.ox) / S.map.k, ((e.clientY - r.top) * q - S.map.oz) / S.map.k);
  };
  $("c").addEventListener("webglcontextlost", (e) => { e.preventDefault(); $("load").textContent = "表示が中断されました。再読み込みしてください"; document.body.classList.remove("ready"); });
}
const zoom = (r) => { if (S.mode === "doll") orbit.zoom = Math.max(0.6, Math.min(3.5, orbit.zoom * r)); else player.back = Math.max(0.9, Math.min(3, player.back / r)); };
function go(x, z) {
  if (!world.canStand(x, z)) return false;
  player.x = x; player.z = z; player.vx = player.vz = 0; player.y = player.floor(); apply(); return true;
}
function tap(e) {
  const r = new THREE.Raycaster(), v = new THREE.Vector2((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2);
  r.setFromCamera(v, camera); r.far = S.mode === "tp" ? 5 : 2.6;
  const h = r.intersectObjects(scene.children.filter((o) => o !== person && o !== cut), true)[0];
  let o = h && h.object; while (o && !o.userData.door) o = o.parent;
  if (o) { world.toggle(o.userData.door); apply(); }
}
function panel() {
  const li = (t) => { const e = document.createElement("li"); e.textContent = t; return e; };
  $("notice").textContent = man.notice;
  $("assume").replaceChildren(...man.assumptions.map(li));
  const p = man.provenance;
  $("prov").textContent = `実測・図面寸法 ${p.measured}件／間取り図から読み取り ${p.plan}件／写真から推定 ${p.photo}件／仮の値 ${p.assumed}件`;
  $("jo").replaceChildren(...man.jo_report.map((j) => li(`${j.room}：表示 ${j.declared}帖 → この3D ${j.computed.toFixed(1)}帖（差 ${j.diff_pct > 0 ? "+" : ""}${j.diff_pct}%）`)));
}

// 試験・画像書き出し用の窓口
window.__naiken = {
  S, get man() { return man; }, get world() { return world; }, get player() { return player; },
  setMode, go, apply, draw, manual(v) { S.manual = v; },
  step(dt, input, turn) { const r = advance(dt, input || {}, turn); return r; },
  pose(at, look, fov, pitch = -0.06) { player.x = at[0]; player.z = at[1]; player.y = player.floor(); player.yaw = Math.atan2(look[0] - at[0], -(look[1] - at[1])); player.pitch = pitch; if (fov) { camera.fov = fov; camera.updateProjectionMatrix(); } apply(); draw(); },
  orbit(o) { Object.assign(orbit, o); apply(); draw(); },
  info: () => ({ ...renderer.info.render, geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures, dpr: S.dpr }),
  cam: () => camera.position.toArray(),
  personHeight() { const b = new THREE.Box3(); person.traverse((o) => { if (o.isMesh && o.name !== "shadow") b.expandByObject(o); }); return b.max.y - b.min.y; },
};
boot().catch((e) => { console.error(e); $("load").textContent = "読み込めませんでした: " + e.message; });
