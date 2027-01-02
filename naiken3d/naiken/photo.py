"""写真品質の360°画像を、撮影点ごとに計算する（パストレーシング）。

  python -m naiken.photo specs/xxx.json [--width 5120 --samples 6] [--still ldk]

ビューアはこの画像を3Dの形に貼り付けるので、歩いても写真の質感（反射・曇りガラス・にじむ影）が残る。
扉はすべて閉じた状態で撮る。窓の外は場所を特定しない仮の街並み。
"""
from __future__ import annotations
import argparse, json, math, time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from . import build as B, materials

ROOT = Path(__file__).resolve().parents[1]
lin = lambda c: [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]


def shade(m, out):
    """材質を、織り目・光沢・透過まで入れた本番用に差し替える。"""
    p = B._LIB[m.name.split("|")[0]]
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    end = N("ShaderNodeOutputMaterial")
    if "emissive" in p:
        e = N("ShaderNodeEmission")
        e.inputs[0].default_value, e.inputs[1].default_value = (1, .97, .92, 1), 9
        return L(e.outputs[0], end.inputs[0])
    b = N("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*lin(p["color"]), 1)
    b.inputs["Roughness"].default_value = p["rough"]
    if p["rough"] > .8:
        b.inputs["Specular IOR Level"].default_value = 0       # 艶のない面は、どこから見ても同じ明るさにする（撮影点の継ぎ目対策）
    b.inputs["Metallic"].default_value = p.get("metal", 0)
    if p.get("tex") or p.get("normal"):
        uv, mp = N("ShaderNodeUVMap"), N("ShaderNodeMapping")
        uv.uv_map = "uv0"
        mp.inputs["Scale"].default_value = (1 / p["tile"],) * 3
        L(uv.outputs[0], mp.inputs[0])

        def img(f, data=False):
            t = N("ShaderNodeTexImage")
            t.image = bpy.data.images.load(str(out / "tex" / f"{f}.webp"), check_existing=True)
            if data:
                t.image.colorspace_settings.name = "Non-Color"
            L(mp.outputs[0], t.inputs[0])
            return t
        if p.get("tex"):
            L(img(p["tex"]).outputs[0], b.inputs["Base Color"])
        if p.get("normal"):
            nm = N("ShaderNodeNormalMap")
            nm.uv_map = "uv0"
            nm.inputs[0].default_value = p["nscale"]
            L(img(p["normal"], True).outputs[0], nm.inputs[1])
            L(nm.outputs[0], b.inputs["Normal"])
    surf = b.outputs[0]

    def dim(color, k):
        """窓の外は室内よりはるかに明るい。カメラに写る分だけ減光し、部屋を照らす光は減らさない。"""
        lp, mx = N("ShaderNodeLightPath"), N("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.inputs[6].default_value, mx.inputs[7].default_value = (*color, 1), (*(c * k for c in color), 1)
        L(lp.outputs["Is Camera Ray"], mx.inputs[0])
        return mx.outputs[2]
    if p.get("translucent"):
        tr, mix = N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader")
        tr.inputs[0].default_value = (*lin(p["color"]), 1)
        mix.inputs[0].default_value = p["translucent"]
        if "opacity" in p:
            L(dim(lin(p["color"]), .30), tr.inputs[0])
        L(surf, mix.inputs[1]); L(tr.outputs[0], mix.inputs[2])
        surf = mix.outputs[0]
    elif "opacity" in p:                                  # 透明ガラス: 屈折を省き、映り込みだけ残す
        tr, gl, mix, fr = N("ShaderNodeBsdfTransparent"), N("ShaderNodeBsdfGlossy"), N("ShaderNodeMixShader"), N("ShaderNodeFresnel")
        L(dim((.96, .975, .97), .24), tr.inputs[0])
        gl.inputs["Roughness"].default_value = .0
        geo, once = N("ShaderNodeNewGeometry"), N("ShaderNodeMath")       # 裏面は反射させない（屈折を省いているので、斜めから見ると全反射して真っ黒になる）
        once.operation = "MULTIPLY_ADD"; once.inputs[1].default_value = -1; once.inputs[2].default_value = 1
        L(geo.outputs["Backfacing"], once.inputs[0])
        face = N("ShaderNodeMath"); face.operation = "MULTIPLY"
        L(fr.outputs[0], face.inputs[0]); L(once.outputs[0], face.inputs[1])
        L(face.outputs[0], mix.inputs[0]); L(tr.outputs[0], mix.inputs[1]); L(gl.outputs[0], mix.inputs[2])
        surf = mix.outputs[0]
    L(surf, end.inputs[0])


def town(s):
    """曇り空の下の仮の街: 丘と低い建物。実在の眺めではない。"""
    rng = np.random.default_rng(11)
    def mat(n, c):
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*lin(c), 1), .9
        return m
    ground, V, F, I, M = -11.0, [], [], [], []

    def mesh(v, f, m):                                 # 全部を1つの形にまとめて持つ（1棟ずつ作ると遅い）
        if m not in M:
            M.append(m)
        k = len(V)
        V.extend(v)
        F.extend(tuple(k + i for i in q) for q in f)
        I.extend([M.index(m)] * len(f))
    mesh([(-600, -600, ground), (600, -600, ground), (600, 600, ground), (-600, 600, ground)], [(0, 1, 2, 3)], mat("gr", (.50, .51, .50)))
    walls = [mat(f"w{i}", c) for i, c in enumerate([(.86, .85, .82), (.74, .70, .66), (.80, .80, .80), (.60, .48, .42), (.88, .84, .76)])]
    roofs = [mat(f"r{i}", c) for i, c in enumerate([(.34, .35, .38), (.45, .32, .28), (.40, .42, .44)])]
    win = mat("win", (.25, .29, .33))
    for _ in range(420):
        a, r = rng.uniform(0, 2 * math.pi), 22 + 230 * rng.uniform() ** .8
        x, y, w, d = r * math.cos(a), r * math.sin(a), rng.uniform(6, 11), rng.uniform(6, 10)
        tall = rng.uniform() < .12 and r > 60
        h = rng.uniform(13, 20) if tall else rng.uniform(5.2, 7.5)
        if tall:
            w *= 2.2
        c = lambda X, Y, Z: (x + X * w / 2, y + Y * d / 2, ground + Z)
        v = [c(X, Y, Z) for Z in (0, h) for X, Y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        mesh(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], walls[rng.integers(5)])
        if not tall:
            e = 1.12
            v = [c(-e, -e, h), c(e, -e, h), c(e, e, h), c(-e, e, h), c(-.9, 0, h + 1.9), c(.9, 0, h + 1.9)]
            mesh(v, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], roofs[rng.integers(3)])
        for k in range(int(h // 2.9)):
            for j in range(int(w // 2.4)):
                X, z = x - w / 2 + 1.3 + j * 2.4, ground + 1.0 + k * 2.9
                for Y in (y - d / 2 - .04, y + d / 2 + .04):
                    mesh([(X - .7, Y, z), (X + .7, Y, z), (X + .7, Y, z + 1.3), (X - .7, Y, z + 1.3)], [(0, 1, 2, 3)], win)
    for R, hh, col, ph in ((330, 42, (.36, .45, .34), 0), (560, 85, (.56, .64, .68), 2)):       # 近い丘と遠い山並み
        n, v, f = 360, [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            k = .45 + .25 * math.sin(3 * a + ph) + .18 * math.sin(7 * a + 1 + ph) + .05 * math.sin(23 * a) + .03 * rng.normal()
            v += [(R * math.cos(a), R * math.sin(a), ground), ((R + 60) * math.cos(a), (R + 60) * math.sin(a), ground + hh * max(.1, k))]
        for i in range(n):
            j = (i + 1) % n
            f.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
        mesh(v, f, mat(f"h{R}", col))
    me = bpy.data.meshes.new("town")
    me.from_pydata(V, [], F)
    for m in M:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", I)
    o = bpy.data.objects.new("town", me)
    bpy.context.collection.objects.link(o)
    return o


def stage(path):
    s, out, static, leaves, dlist, cut = B.assemble(path)
    for m in bpy.data.materials:
        if m.name.split("|")[0] in B._LIB:
            shade(m, out)
    t = town(s)
    t.location = (s["panos"][0]["at"][0], -s["panos"][0]["at"][1], 0)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "SUN":
            o.data.energy = s["sun"].get("strength", 0)
    nt = bpy.context.scene.world.node_tree                     # 曇り空: 天頂が明るく、地平線は白くかすむ
    bg = nt.nodes["Background"]
    tc, sp, rp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs[2], rp.inputs[0]); nt.links.new(rp.outputs[0], bg.inputs[0])
    rp.color_ramp.elements[0].position, rp.color_ramp.elements[0].color = .0, (.80, .86, .92, 1)
    rp.color_ramp.elements[1].position, rp.color_ramp.elements[1].color = .6, (.92, .96, 1, 1)
    sc = bpy.context.scene
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces, c.transmission_bounces = 8, 6, 4, 12, 6
    c.sample_clamp_indirect, c.blur_glossy, c.caustics_reflective, c.caustics_refractive = 6, .6, False, False
    c.use_adaptive_sampling, c.adaptive_threshold = True, .02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "16"
    sc.view_settings.view_transform = "Raw"
    cam = bpy.data.cameras.new("cam")
    cam.clip_start, cam.clip_end = .02, 2000
    ob = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(ob)
    sc.camera = ob
    return s, out, ob


def render(w, h, samples):
    import os, tempfile
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.cycles.samples = samples
    f = tempfile.mktemp(suffix=".exr")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(f)
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    os.unlink(f)
    return a.reshape(h, w, 4)[::-1, :, :3].copy()


WARM = np.array([1.014, 1.0, .965], np.float32)            # 掲載写真の暖かい白に合わせる


def develop(a, key=None, balance=.45, level=.60):
    """現像: 露出と白を部屋に合わせ、窓の白飛びをなだらかにする。key=(露出, 白) を渡すと同じ条件で現像する。"""
    Y = a @ np.array([.2126, .7152, .0722], np.float32)
    if key is None:
        lo, hi = np.percentile(Y, [25, 75])
        mid = a[(Y > lo) & (Y < hi)]
        m = np.median(mid, axis=0)
        key = (level / float(np.median(Y)), (m.mean() / m) ** balance * WARM)
    x = a * key[0] * key[1]
    x = x * (1 + x / 9) / (1 + x * .42)                    # 肩をつけて白飛びを抑える
    x = np.clip(x, 0, 1)
    x = np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
    x = x + .10 * (x - .5) * (1 - np.abs(2 * x - 1))        # 軽いコントラスト
    return np.clip(x, 0, 1), key


def save(x, f, q=88):
    from PIL import Image
    x = x * 255 + np.random.default_rng(1).normal(0, .55, x.shape)
    Image.fromarray(np.clip(x, 0, 255).round().astype("uint8")).save(f, quality=q, subsampling=0)


def panos(path, width, samples, only=None):
    s, out, cam = stage(path)
    cam.data.type = "PANO"
    for o in (cam.data, getattr(cam.data, "cycles", None)):
        if o is not None and hasattr(o, "panorama_type"):
            o.panorama_type = "EQUIRECTANGULAR"
            break
    cam.rotation_euler = (math.pi / 2, 0, 0)
    z = {r["id"]: r["floor_z"] for r in s["rooms"]}
    (out / "pano").mkdir(exist_ok=True)
    big = {r["id"]: r["kind"] == "outdoor" or r["polygon"] and B.specmod.Polygon(r["polygon"]).area > 7 for r in s["rooms"]}
    for i, p in enumerate(s["panos"]):
        if only and i not in only:
            continue
        t = time.time()
        cam.location = (p["at"][0], -p["at"][1], z[p["room"]] + 1.45)
        w = width if big[p["room"]] else width * 4 // 5      # 狭い部屋は壁が近いので少し小さくてよい
        a = render(w, w // 2, samples)
        np.save(out / "pano" / f"raw_{i}.npy", a.astype(np.float16))
        print(f"PANO {i} {p['room']} {time.time() - t:.0f}s", flush=True)
    if not only or -1 in only:                         # 3D表示の背景に使う、建物を消した外の景色
        cam.location.z = 1.45
        for o in bpy.data.objects:
            o.hide_render = o.type == "MESH" and o.name != "town"
        np.save(out / "pano" / "raw_sky.npy", render(2048, 1024, 16).astype(np.float16))


def develop_all(path):
    """raw → JPEG。明るさは部屋ごとに合わせつつ、隣室との差を残しすぎない。"""
    from . import spec
    s = spec.load(path)
    d = ROOT / "build" / s["id"] / "pano"
    raw = [np.load(d / f"raw_{i}.npy").astype(np.float32) for i in range(len(s["panos"]))]
    kind = {r["id"]: r["kind"] for r in s["rooms"]}
    keys = [develop(a[::4, ::4], level=.27 if kind[p["room"]] == "outdoor" else .60)[1] for p, a in zip(s["panos"], raw)]
    by = {}
    for p, k in zip(s["panos"], keys):
        by.setdefault(p["room"], []).append(k)
    out = []
    for i, (p, a) in enumerate(zip(s["panos"], raw)):
        ks = by[p["room"]]
        k = (float(np.exp(np.mean([np.log(q[0]) for q in ks]))), np.mean([q[1] for q in ks], 0))      # 同じ部屋は同じ現像
        save(develop(a, k)[0], d / f"p{i}.jpg")
        out.append({"file": f"pano/p{i}.jpg", "at": p["at"], "y": next(r["floor_z"] for r in s["rooms"] if r["id"] == p["room"]) + 1.45, "room": p["room"]})
    save(develop(np.load(d / "raw_sky.npy").astype(np.float32), (.27 / .60 * by[s["panos"][0]["room"]][0][0], np.ones(3)))[0], d / "sky.jpg")
    m = json.loads((d.parent / "manifest.json").read_text())
    # 撮影点から見えない隙間は焼き付けた光で描く。写真と同じ現像をかけて色をそろえる
    n = np.array(m["lightmaps"]["static"]["norm"])
    keys = {r: (float(np.exp(np.mean([np.log(q[0]) for q in k]))) * np.mean([q[1] for q in k], 0) / n).tolist() for r, k in by.items()}
    m["photo"] = {"panos": out, "sky": "pano/sky.jpg", "keys": keys}
    (d.parent / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))


def still(path, ids, w, h, samples, dst):
    s, out, cam = stage(path)
    for q in s["shots"]:
        if ids != ["all"] and q["id"] not in ids:
            continue
        t = time.time()
        cam.location = (q["at"][0], -q["at"][1], 1.45)
        d = Vector((q["look"][0] - q["at"][0], -(q["look"][1] - q["at"][1]), 0)).normalized()
        d.z = -math.tan(math.radians(q.get("tilt", 6)))
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.angle = 2 * math.atan(math.tan(math.radians(q["fov"]) / 2) * w / h)
        x, k = develop(render(w, h, samples))
        save(x, Path(dst) / f"{q['id']}.jpg", 92)
        print(q["id"], f"{time.time() - t:.0f}s", k, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--width", type=int, default=5120)
    ap.add_argument("--samples", type=int, default=6)
    ap.add_argument("--only", type=int, nargs="*", help="撮影点の番号だけ計算し直す（-1は外の景色）")
    ap.add_argument("--develop-only", action="store_true")
    ap.add_argument("--still", nargs="*", help="shots の静止画を作る（all で全部）")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    if a.still:
        still(a.spec, a.still, a.width, a.width * 2 // 3, a.samples, a.out)
    else:
        if not a.develop_only:
            panos(a.spec, a.width, a.samples, a.only)
        develop_all(a.spec)
