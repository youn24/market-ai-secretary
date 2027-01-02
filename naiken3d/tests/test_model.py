"""書き出したGLBそのものを測る。データではなく「出来上がった形」が寸法どおりかを見る。"""
import json, math, os
from pathlib import Path
import numpy as np, pytest, trimesh
from PIL import Image
from shapely.geometry import Polygon
from naiken import geometry, spec

ROOT = Path(__file__).resolve().parents[1]
D = Path(os.environ.get("NAIKEN_BUILD", ROOT / "build/testfield_1ldk"))
SPEC = Path(os.environ.get("NAIKEN_SPEC", ROOT / "specs/testfield_1ldk.json"))
pytestmark = pytest.mark.skipif(not (D / "manifest.json").exists(), reason="先に python -m naiken.build を実行してください")


@pytest.fixture(scope="module")
def m():
    s = spec.load(SPEC)
    sc = trimesh.load(D / "model.glb", process=False)
    shell, allm = [], []
    for name in sc.graph.nodes_geometry:
        T, g = sc.graph[name]
        q = sc.geometry[g].copy().apply_transform(T)
        kind = q.visual.material.name.split("|")[0]
        allm.append(q)
        if kind in SHELL:
            shell.append(q)
    return s, trimesh.util.concatenate(shell), json.loads((D / "manifest.json").read_text())


SHELL = {"wallpaper", "wallpaper_warm", "ceiling", "floor_oak", "floor_white", "tile_dark", "cushion_floor", "bath_panel", "bath_floor", "exterior", "balcony_floor"}


def hit(mesh, o, d):
    loc, _, tri = mesh.ray.intersects_location([o], [d])
    if not len(loc):
        return None
    i = np.argmin(np.linalg.norm(loc - o, axis=1))
    return float(np.linalg.norm(loc[i] - o)), mesh.face_normals[tri[i]]


def test_ceiling_heights(m):
    s, mesh, _ = m
    for r in s["rooms"]:
        if r["kind"] == "outdoor":
            continue
        solid = geometry.at_height(geometry.slabs(s), 1.0)
        p = Polygon(r["polygon"]).difference(solid.buffer(.05)).representative_point()
        up, dn = hit(mesh, [p.x, 2.06, p.y], [0, 1, 0]), hit(mesh, [p.x, 2.06, p.y], [0, -1, 0])
        assert up and abs(2.06 + up[0] - r["ceiling_h"]) < .002, r["name"]
        assert up[1][1] < -.99, f"{r['name']} の天井が裏返し"
        if dn and dn[1][1] > .99 and abs(2.06 - dn[0]) < .1:
            assert abs(2.06 - dn[0] - r["floor_z"]) < .002, r["name"]


def test_room_inner_sizes(m):
    """高さ2.05mで水平に測った内法と、データから計算した内法の差が2mm以内。"""
    s, mesh, _ = m
    solid = geometry.at_height(geometry.slabs(s), 2.05)
    n = 0
    for r in s["rooms"]:
        if r["kind"] == "outdoor":
            continue
        free = Polygon(r["polygon"]).difference(solid)
        free = max(geometry.polys(free), key=lambda g: g.area)
        p = free.representative_point()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            line = geometry.LineString([(p.x, p.y), (p.x + dx * 30, p.y + dy * 30)])
            want = p.distance(line.intersection(solid))
            got = hit(mesh, [p.x, 2.05, p.y], [dx, 0, dy])
            assert got and abs(got[0] - want) < .002, (r["name"], dx, dy, got, want)
            assert got[1] @ np.array([dx, 0, dy]) < -.99, f"{r['name']} の壁が裏返し"
            n += 1
    assert n >= 20


def test_door_nodes_match_manifest(m):
    sc = trimesh.load(D / "model.glb", process=False)
    for d in m[2]["doors"]:
        for lf in d["leaves"]:
            T = sc.graph[lf["node"]][0]
            assert np.allclose([T[0, 3], T[2, 3]], lf["pivot"], atol=1e-4), d["id"]


def test_lightmaps(m):
    for k, l in m[2]["lightmaps"].items():
        im = np.asarray(Image.open(D / l["file"]).convert("L"), float)
        assert im.shape == (l["size"],) * 2
        assert 20 < im.mean() < 235 and im.std() > 8, k
        assert 0 < l["intensity"] < 200


def test_phone_budget(m):
    """iPhone向けの上限（この案件で決めた目安。Appleの公式値ではない）。"""
    man = m[2]
    assert man["triangles"] < 150_000
    size = sum((D / f).stat().st_size for f in ["model.glb", *[l["file"] for l in man["lightmaps"].values()]])
    assert size < 8e6


def test_sink_is_hollow():
    """L型キッチンの流しに、戸棚の箱が突き出していない（上から見て底まで17cm以上）。"""
    from naiken import build, parts
    b = build.Solid("kitchen")
    parts.kitchen_l(b, 2.27, 2.05, 2.3, {})
    k, _, c = parts.KL
    x, y = 2.27 / 2 - .33, k + c + .40
    top = -1
    for pts, mat in b.faces:
        zs = [p[2] for p in pts]
        if max(zs) - min(zs) < 1e-6 and zs[0] < 1.0 and Polygon([p[:2] for p in pts]).buffer(0).contains(Polygon([(x + .08, y + .1), (x + .09, y + .1), (x + .09, y + .11)])):
            top = max(top, zs[0])
    assert 0 < top < .67, top
