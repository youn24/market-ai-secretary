"""物件データ → GLB + ライトマップ + manifest.json。Blender(bpy)とCyclesを使う。

  python -m naiken.build specs/testfield_1ldk.json [--samples 256] [--size 2048]
"""
from __future__ import annotations
import argparse, json, math, time
from pathlib import Path
import bpy                       # bpy を先に読むと bmesh, mathutils が使えるようになる
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from . import geometry, materials, parts, spec as specmod

ROOT = Path(__file__).resolve().parents[1]
MIRROR = Matrix.Scale(-1, 4, (0, 1, 0))       # 図の y(下向き) → Blender の y


class Solid:
    """部品を組み立てる入れ物。面のリスト (頂点, 材質) にして返す。"""
    def __init__(self, room):
        self.room, self.faces = room, []

    def _take(self, bm, mat):
        bm.normal_update()
        for f in bm.faces:
            self.faces.append(([tuple(v.co) for v in f.verts], f"{mat}|{self.room}"))
        bm.free()

    def box(self, cx, cy, z0, w, d, h, mat, r=0):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((cx, cy, z0 + h / 2)) @ Matrix.Diagonal((w, d, h, 1)))
        if r:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r, .45 * min(w, d, h)), segments=3 if r > .012 else 1,
                            profile=.5, affect="EDGES")
        self._take(bm, mat)

    def cyl(self, cx, cy, z0, r, h, mat, sy=1.0):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24 if r > .06 else 10, radius1=r, radius2=r, depth=h,
                              matrix=Matrix.Translation((cx, cy, z0 + h / 2)) @ Matrix.Diagonal((1, sy, 1, 1)))
        self._take(bm, mat)

    def leaf(self, cx, cy, z, a, L, w, mat):
        c, s = math.cos(a), math.sin(a)
        p = lambda t, k, dz: (cx + c * t * L - s * k * w, cy + s * t * L + c * k * w, z + dz)
        for q in ([p(0, 0, 0), p(.5, -.5, .05), p(1, 0, .01), p(.5, .5, .05)],):
            self.faces.append((q, f"{mat}|{self.room}"))
            self.faces.append((q[::-1], f"{mat}|{self.room}"))


def place(faces, at, rot, z=0.0):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return [([(at[0] + x * c - y * s, at[1] + x * s + y * c, zz + z) for x, y, zz in p], m) for p, m in faces]


def frames(s):
    """建具枠・窓サッシ（動かない部分）。"""
    out = []
    for o in s["openings"]:
        w = o["_wall"]
        u, n, _ = specmod.frame_of(w)
        rot = math.degrees(math.atan2(u[1], u[0]))
        mid = o["at"] + o["w"] / 2
        c = (w["from"][0] + u[0] * mid, w["from"][1] + u[1] * mid)
        b = Solid(o["id"])
        mat = o.get("frame", "sash_black" if o["type"] == "window2" or o.get("leaf") == "glass" else "frame_white")
        D, W, H, J = w["t"] + .024, o["w"], o["h"], .03
        for sg in (-1, 1):
            b.box(sg * (W / 2 - J / 2), 0, 0, J, D, H, mat)
        b.box(0, 0, H - J, W - 2 * J, D, J, mat)
        if o["sill"] > 0:
            b.box(0, 0, 0, W - 2 * J, D, J, mat)
        if o["type"] == "window2":
            glazed(b, W - 2 * J, H - 2 * J, J, mat)
        out += place(b.faces, c, rot, o["sill"])
    return out


def glazed(b, W, H, z0, mat):
    half = W / 2 + .02
    for i, tr in ((0, -.02), (1, .02)):
        sash(b, (-1 if i == 0 else 1) * (W / 2 - half / 2), tr, z0, half, H, mat)


def sash(b, cx, cy, z0, w, h, mat, rail=False):
    k = .045
    for sg in (-1, 1):
        b.box(cx + sg * (w / 2 - k / 2), cy, z0, k, .03, h, mat)
    b.box(cx, cy, z0, w - 2 * k, .03, k, mat)
    b.box(cx, cy, z0 + h - k, w - 2 * k, .03, k, mat)
    if rail:
        b.box(cx, cy, z0 + h * .45, w - 2 * k, .03, .04, mat)
    b.box(cx, cy, z0 + k, w - 2 * k, .005, h - 2 * k, "glass")


def leaf_faces(d, i):
    """建具1枚。原点=吊元または左端の床、+x=戸先方向。"""
    lf = d["leaves"][i]
    w, h = math.hypot(*lf["vec"]), d["h"]
    b = Solid("move")
    m = d["leaf"]
    if m == "glass":
        sash(b, w / 2, 0, .004, w, h - .004, "sash_black", rail=True)
    elif m == "shoji":
        k = .03
        for x in (k / 2, w - k / 2):
            b.box(x, 0, .004, k, .03, h - .004, "wood_trim")
        for z in (.004, h - k):
            b.box(w / 2, 0, z, w - 2 * k, .03, k, "wood_trim")
        for j in range(1, 4):
            b.box(w * j / 4, 0, .03, .008, .014, h - .06, "wood_trim")
        for j in range(1, 9):
            b.box(w / 2, 0, h * j / 9, w - .05, .014, .008, "wood_trim")
        b.box(w / 2, 0, .03, w - .05, .003, h - .06, "shoji")
    elif m == "fusuma":
        b.box(w / 2, 0, .004, w - .03, .02, h - .008, "fusuma")
        for x in (.0075, w - .0075):
            b.box(x, 0, .004, .015, .026, h - .004, "wood_trim")
        for z in (.004, h - .015):
            b.box(w / 2, 0, z, w - .03, .026, .015, "wood_trim")
        for sg in (-1, 1):
            b.box(w - .07 if i == 0 else .07, sg * .011, .88, .05, .004, .07, "sash_black", .0015)
    else:
        b.box(w / 2, 0, .006, w, .035, h - .006, m, .002)
        if d["kind"] == "swing":
            for sg in (-1, 1):
                b.cyl(w - .06, sg * .028, .985, .026, .012, "chrome")
                b.box(w - .105, sg * .050, .99, .12, .014, .018, "chrome", .005)
        else:
            for sg in (-1, 1):
                b.box(w - .05, sg * .024, .92, .016, .014, .14, "chrome", .004)
    rot = math.degrees(math.atan2(lf["vec"][1], lf["vec"][0]))
    return place(b.faces, (0, 0), rot)


def make_object(name, faces, planks=None):
    """面リスト → メッシュ。uv0 は実寸(m)の箱投影、uv1 はライトマップ用。"""
    bm = bmesh.new()
    keys = {}
    uv = bm.loops.layers.uv.new("uv0")
    for pts, mat in faces:
        vs = [bm.verts.new((x, -y, z)) for x, y, z in pts][::-1]     # 鏡映で裏返るので逆順
        try:
            f = bm.faces.new(vs)
        except ValueError:
            continue
        f.material_index = keys.setdefault(mat, len(keys))
        f.normal_update()
        nx, ny, nz = map(abs, f.normal)
        room = mat.split("|")[1]
        for l in f.loops:
            x, y, z = l.vert.co
            if nz >= nx and nz >= ny:
                q = (y, x) if (planks or {}).get(room) == "y" else (x, y)
            else:
                q = (z, y if nx > ny else x) if mat.startswith(("walnut", "door_oak")) else (y if nx > ny else x, z)
            l[uv].uv = q
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name)
    for k in keys:
        me.materials.append(material(k))
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(32))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


_LIB = {}


def material(key):
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    p = _LIB[key.split("|")[0]]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    lin = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in p["color"]]
    bsdf.inputs["Base Color"].default_value = (*lin, 1)
    bsdf.inputs["Roughness"].default_value = max(.35, p["rough"])
    if "opacity" in p:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(tr.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    img = nt.nodes.new("ShaderNodeTexImage")
    img.name = "BAKE"
    return m


def light_unwrap(objs, margin):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        lm = o.data.uv_layers.new(name="uv1")
        o.data.uv_layers.active = lm
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin, area_weight=0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(objs, size, samples):
    img = bpy.data.images.new("lm", size, size, float_buffer=True, alpha=True)
    img.generated_color = (0, 0, 0, 0)
    for m in bpy.data.materials:
        if m.node_tree and "BAKE" in m.node_tree.nodes:
            nd = m.node_tree.nodes["BAKE"]
            nd.image = img
            m.node_tree.nodes.active = nd
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.context.scene.cycles.samples = samples
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=max(3, size // 400), use_clear=True)
    light = read(img, size)
    bpy.context.scene.cycles.samples = 1          # 面の向き。ノイズ除去が面の境目を見分ける手がかりにする
    bpy.ops.object.bake(type="NORMAL", normal_space="OBJECT", margin=0, use_clear=True)
    return np.dstack([light, read(img, size)[..., :3] * 2 - 1]).astype(np.float32)


def read(img, size):
    a = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(size, size, 4)[::-1].copy()  # 上が先頭


def lighting(s):
    sc = bpy.context.scene
    sun = s.get("sun", {"az": 205, "el": 38, "strength": 3.0})
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.86, .93, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = s.get("sky", 1.4)
    L = bpy.data.lights.new("sun", "SUN")
    L.energy, L.angle, L.color = sun["strength"], math.radians(1.2), (1, .95, .89)
    o = bpy.data.objects.new("sun", L)
    az, el = math.radians(sun["az"]), math.radians(sun["el"])
    d = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))   # az: 図の上=0, 時計回り
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(o)
    outdoor = [specmod.Polygon(r["polygon"]) for r in s["rooms"] if r["kind"] == "outdoor"]
    indoor = [specmod.Polygon(r["polygon"]) for r in s["rooms"] if r["kind"] != "outdoor"]
    from shapely.geometry import Point
    for q in s["openings"]:                       # 外に面したガラス窓へ採光ポータル（ノイズ対策）
        if not (q["type"] == "window2" or q.get("leaf") == "glass"):
            continue
        wl = q["_wall"]
        u, n, _ = specmod.frame_of(wl)
        m = q["at"] + q["w"] / 2
        c = (wl["from"][0] + u[0] * m, wl["from"][1] + u[1] * m)
        for sg in (1, -1):
            e = (c[0] + n[0] * sg * .2, c[1] + n[1] * sg * .2)
            if not any(r.contains(Point(e)) for r in indoor):
                P = bpy.data.lights.new("portal", "AREA")
                P.shape, P.size, P.size_y = "RECTANGLE", q["w"], q["h"]
                P.cycles.is_portal = True
                po = bpy.data.objects.new("portal", P)
                k = wl["t"] / 2 + .03
                po.location = (c[0] + n[0] * sg * k, -(c[1] + n[1] * sg * k), q["sill"] + q["h"] / 2)
                po.rotation_euler = Vector((n[0] * sg, -n[1] * sg, 0)).to_track_quat("Z", "Y").to_euler()
                sc.collection.objects.link(po)
    faces = []
    for r in s["rooms"]:                          # 窓のない部屋などの仮照明
        if not r.get("lamp"):
            continue
        p = specmod.Polygon(r["polygon"]).representative_point() if "lamp_at" not in r else Point(r["lamp_at"])
        z = r["ceiling_h"]
        A = bpy.data.lights.new("lamp", "AREA")
        A.shape, A.size, A.energy, A.color = "DISK", .24, r["lamp"], (1, .955, .90)
        ob = bpy.data.objects.new("lamp", A)
        ob.location = (p.x, -p.y, z - .05)
        sc.collection.objects.link(ob)
        b = Solid(r["id"])
        b.cyl(p.x, p.y, z - .04, .14, .04, "lamp")
        faces += b.faces
    return faces


def encode(img, norm, out, name):
    """焼き付け結果(放射照度/π)のノイズを取り、8bit sRGB にする。最大値は manifest に持たせる。"""
    import pyoidn
    from PIL import Image
    from scipy.ndimage import distance_transform_edt
    hole = img[..., 3] < .5
    idx = distance_transform_edt(hole, return_distances=False, return_indices=True)
    raw = np.ascontiguousarray((img[..., :3] * norm)[tuple(idx)], np.float32)      # 余白は最寄りの値で埋める
    nrm = np.ascontiguousarray(img[..., 4:7], np.float32)
    on = np.linalg.norm(nrm, axis=2) > .5
    nrm[~on] = 0
    rgb = np.maximum(pyoidn.denoise(raw, albedo=np.repeat(on[..., None], 3, 2).astype(np.float32) * .8, normal=nrm, hdr=True), 0)
    drift = float(rgb[~hole].mean() / raw[~hole].mean())
    if not .85 < drift < 1.15:
        raise RuntimeError(f"ノイズ除去で明るさが変わりすぎました ({drift:.2f}倍)")
    top = float(np.percentile(rgb[~hole], 99.5))
    x = np.clip(rgb / top, 0, 1)
    x = np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
    x = x * 255 + np.random.default_rng(1).uniform(-.5, .5, x.shape)
    Image.fromarray(np.clip(x, 0, 255).round().astype("uint8")).save(out / name, quality=93, subsampling=0)
    return {"file": name, "intensity": math.pi * top, "size": img.shape[0]}


def encode_all(s, out):
    """raw_*.npy から画像を作る。露出の調整だけなら焼き直し不要（--encode-only）。"""
    raw = {k: np.load(out / f"raw_{k}.npy") for k in ("static", "doors") if (out / f"raw_{k}.npy").exists()}
    a = raw["static"]
    norm = s.get("exposure", .56) / float(np.median(a[..., :3].mean(-1)[a[..., 3] > .5]))
    m = np.median(a[..., :3][a[..., 3] > .5], axis=0)          # 木の床の照り返しで全体が黄ばむのを半分だけ戻す
    norm = norm * (m.mean() / m) ** .55
    return {k: encode(v, norm, out, f"lm_{k}.jpg") for k, v in raw.items()}


def build(path, samples=256, size=2048, bake_light=True):
    t0 = time.time()
    s = specmod.load(path)
    out = ROOT / "build" / s["id"]
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = sc.cycles.diffuse_bounces = 8
    sc.cycles.sample_clamp_indirect = 8
    global _LIB
    _LIB = materials.export_lib(out)

    planks = {r["id"]: r.get("plank", "x") for r in s["rooms"]}
    faces = list(geometry.shell(s).faces) + frames(s) + lighting(s)
    rooms = [(specmod.Polygon(r["polygon"]), r) for r in s["rooms"]]
    for f in s.get("fixtures", []):
        w, d, h = parts.size_of(f)
        c = geometry.rect_at(f["at"], f["rot"], w, min(d, .3)).centroid
        room = next((r for p, r in rooms if p.contains(c)), None)
        b = Solid(room["id"] if room else "out")
        parts.PARTS[f["type"]]["fn"](b, w, d, h, f)
        faces += place(b.faces, f["at"], f["rot"], f.get("z_mm", 0) / 1000 + (room["floor_z"] if room else 0))
    static = make_object("static", faces, planks)
    dlist = geometry.doors(s)
    leaves = []
    for d in dlist:
        for i, lf in enumerate(d["leaves"]):
            ob = make_object(f"door_{d['id']}_{i}", leaf_faces(d, i))
            ob.location = (lf["pivot"][0], -lf["pivot"][1], 0)
            lf["node"] = ob.name
            leaves.append((ob, d))
    cut = make_object("cut", geometry.cut_cap(s).faces)
    cut.hide_render = True
    lm = {}
    if bake_light:
        bpy.context.view_layer.update()
        light_unwrap([static], .0015)
        for ob, d in leaves:
            ob.hide_render = not d["locked"]
        for f in out.glob("raw_*.npy"):
            f.unlink()
        np.save(out / "raw_static.npy", bake([static], size, samples))
        for ob, _ in leaves:
            ob.hide_render = False
        if leaves:
            obs = [o for o, _ in leaves]
            light_unwrap(obs, .004)
            np.save(out / "raw_doors.npy", bake(obs, size // 2, samples))
        lm = encode_all(s, out)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [static, cut, *[o for o, _ in leaves]]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(out / "model.glb"), export_format="GLB", use_selection=True,
                              export_yup=True, export_texcoords=True, export_normals=True, export_lights=False,
                              export_image_format="NONE", export_animations=False, export_apply=False)
    tri = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    man = {
        "id": s["id"], "title": s["title"], "status": s["status"], "notice": s["notice"], "assumptions": s.get("assumptions", []),
        "units": "m", "cut": geometry.CUT, "model": "model.glb", "lightmaps": lm, "triangles": tri,
        "rooms": [{"id": r["id"], "name": r["name"], "polygon": r["polygon"], "ceiling_h": r["ceiling_h"],
                   "floor_z": r["floor_z"], "kind": r["kind"], "declared_jo": r.get("declared_jo"),
                   "area": specmod.Polygon(r["polygon"]).area} for r in s["rooms"]],
        "colliders": geometry.colliders(s, parts.footprints(s)), "doors": dlist, "spawn": s["spawn"], "shots": s.get("shots", []),
        "tour": s.get("tour", []), "provenance": specmod.provenance(s), "jo_report": specmod.jo_report(s), "scale": s.get("scale_result"),
        "blender": bpy.app.version_string, "samples": samples if bake_light else 0,
    }
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))
    print(f"OK {s['id']}: {tri:,} triangles, {time.time() - t0:.0f}s -> {out}")
    return man


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--no-bake", action="store_true")
    ap.add_argument("--encode-only", action="store_true", help="焼き直さず露出・説明文・撮影位置だけ更新する")
    a = ap.parse_args()
    if a.encode_only:
        sp = specmod.load(a.spec)
        d = ROOT / "build" / sp["id"]
        m = json.loads((d / "manifest.json").read_text())
        m["lightmaps"] = encode_all(sp, d)
        m.update({k: sp[k] for k in ("title", "status", "notice", "assumptions", "spawn", "shots", "tour") if k in sp})
        (d / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        raise SystemExit
    build(a.spec, a.samples, a.size, not a.no_bake)
