"""間取りデータ → 面のリストと当たり判定。Blenderに依存しないので単体で検査できる。

壁は「高さごとの輪切り」で作る。輪切りの平面形は 壁の和集合 − その高さの開口。
箱を並べる方式と違い、壁の交差部で面が重ならず、ちらつきや光漏れが起きない。
座標は平面 (x, y) + 高さ z。y は図の下向き。
"""
from __future__ import annotations
import math
import shapely
from shapely.geometry import LineString, Point, Polygon, MultiPolygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from .spec import frame_of, opening_poly, wall_poly

EPS = 1e-6
RAIL_BASE = .12


def polys(g):
    if g.is_empty:
        return []
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and p.area > 1e-7]


def lines(g):
    if g.is_empty:
        return []
    return [l for l in getattr(g, "geoms", [g]) if isinstance(l, LineString) and l.length > 1e-4]


class Mesh:
    def __init__(self):
        self.faces = []      # (頂点3Dリスト, 材質キー)
        self.planes = {}     # 同一平面の壁片をためて1枚にまとめる（光の継ぎ目を出さない）

    def face(self, pts, normal, mat):
        a, b, c = pts[0], pts[1], pts[2]
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        if sum(p * q for p, q in zip(n, normal)) < 0:
            pts = pts[::-1]
        self.faces.append((pts, mat))

    def flat(self, region, z, up, mat):
        for p in polys(region):
            for t in shapely.constrained_delaunay_triangles(p).geoms:
                self.face([(x, y, z) for x, y in t.exterior.coords[:3]], (0, 0, 1 if up else -1), mat)

    def wall_strip(self, a, b, n, z0, z1, mat):
        tx, ty = -n[1], n[0]
        k = (round(n[0], 4), round(n[1], 4), round(a[0] * n[0] + a[1] * n[1], 4), mat)
        s0, s1 = sorted((a[0] * tx + a[1] * ty, b[0] * tx + b[1] * ty))
        self.planes.setdefault(k, (n, []))[1].append(shapely.box(s0, z0, s1, z1))

    def finish(self):
        for (_, _, off, mat), (n, boxes) in self.planes.items():
            tx, ty = -n[1], n[0]
            whole = shapely.union_all([shapely.set_precision(b, 1e-4) for b in boxes], grid_size=1e-4)
            for p in polys(whole.simplify(1e-6)):
                for t in shapely.constrained_delaunay_triangles(p).geoms:
                    self.face([(n[0] * off + tx * q, n[1] * off + ty * q, z) for q, z in t.exterior.coords[:3]], (*n, 0), mat)
        self.planes = {}
        return self

    def extrude(self, region, z0, z1, mat):
        for p in polys(region):
            for a, b, n in ring_edges(p):
                self.wall_strip(a, b, n, z0, z1, mat)
        self.flat(region, z1, True, mat)


def ring_edges(poly):
    """多角形の辺と外向き法線。"""
    p = orient(poly, 1.0)
    for ring in [p.exterior, *p.interiors]:
        c = list(ring.coords)
        for a, b in zip(c, c[1:]):
            L = math.dist(a, b)
            if L > 1e-5:
                yield a, b, ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)


def slabs(s):
    H = s["H"]
    zs = {min(0.0, *(r["floor_z"] for r in s["rooms"])), 0.0, H}
    for w in s["walls"]:
        if w["h"]:
            zs.add(w["h"])
    for o in s["openings"]:
        zs |= {o["sill"], o["sill"] + o["h"]}
    zs = sorted(zs)
    out = []
    if any(w.get("rail") for w in s["walls"]):
        zs = sorted({*zs, RAIL_BASE})
    top = lambda w: RAIL_BASE if w.get("rail") else w["h"] or H       # 手すり区間は立ち上がりだけが壁
    for z0, z1 in zip(zs, zs[1:]):
        if z1 - z0 < EPS:
            continue
        solid = unary_union([wall_poly(w) for w in s["walls"] if top(w) > z0 + EPS])
        holes = [opening_poly(o) for o in s["openings"]
                 if max(o["sill"], 0) <= z0 + EPS and o["sill"] + o["h"] >= z1 - EPS
                 or (z1 <= EPS and o["sill"] <= EPS)]
        if holes:
            solid = solid.difference(unary_union(holes))
        solid = shapely.set_precision(solid, 1e-5)
        if out and out[-1][2].equals_exact(solid, 1e-6):
            out[-1] = (out[-1][0], z1, solid)
        else:
            out.append((z0, z1, solid))
    return out


def at_height(sl, z):
    for z0, z1, p in sl:
        if z0 - EPS <= z < z1 - EPS:
            return p
    return sl[-1][2]


def shell(s) -> Mesh:
    """壁・床・天井・巾木。材質キーは '材質|部屋ID'。"""
    m = Mesh()
    sl = slabs(s)
    rooms = [(r, Polygon(r["polygon"])) for r in s["rooms"]]
    for z0, z1, P in sl:
        for poly in polys(P):
            for a, b, n in ring_edges(poly):
                off = LineString([(a[0] + n[0] * .01, a[1] + n[1] * .01), (b[0] + n[0] * .01, b[1] + n[1] * .01)])
                rest = off
                for r, rp in rooms:
                    hit = off.intersection(rp)
                    for l in lines(hit):
                        q = [(x - n[0] * .01, y - n[1] * .01) for x, y in (l.coords[0], l.coords[-1])]
                        m.wall_strip(*q, n, z0, z1, f"{r['wall']}|{r['id']}")
                    rest = rest.difference(rp.buffer(1e-6))
                for l in lines(rest):
                    q = [(x - n[0] * .01, y - n[1] * .01) for x, y in (l.coords[0], l.coords[-1])]
                    m.wall_strip(*q, n, z0, z1, "exterior|out")
    for (_, z, p0), (_, _, p1) in zip(sl, sl[1:]):
        m.flat(p0.difference(p1), z, True, "frame_white|out")
        m.flat(p1.difference(p0), z, False, "frame_white|out")
    m.flat(sl[-1][2], sl[-1][1], True, "cap|out")

    base = at_height(sl, 0.0)
    skirt = []
    for r, rp in rooms:
        floor = rp.difference(base)
        m.flat(floor, r["floor_z"], True, f"{r['floor']}|{r['id']}")
        if r["kind"] != "outdoor":
            m.flat(rp.difference(at_height(sl, r["ceiling_h"] - .01)), r["ceiling_h"], False, f"{r['ceiling']}|{r['id']}")
        if r["floor_z"] < 0:          # 段差の立ち上がり（上がり框）
            for p in polys(floor):
                for a, b, n in ring_edges(p):
                    mid = Point((a[0] + b[0]) / 2 + n[0] * .01, (a[1] + b[1]) / 2 + n[1] * .01)
                    if not base.buffer(.005).contains(mid):
                        m.wall_strip(a, b, (-n[0], -n[1]), r["floor_z"], 0, f"kamachi|{r['id']}")
        if r["kind"] == "room" and r.get("skirting", True):
            skirt.append((r, floor))
    if skirt:
        free = unary_union([f for _, f in skirt])
        ring = free.difference(free.buffer(-.009, join_style="mitre"))
        doors = [opening_poly(o, .03).buffer(.03, join_style="mitre") for o in s["openings"] if o["sill"] < .06]
        if doors:
            ring = ring.difference(unary_union(doors))
        for r, f in skirt:
            m.extrude(ring.intersection(f), 0, .06, f"skirting|{r['id']}")
    for r, rp in rooms:
        if r.get("crown"):                # 廻り縁
            f = rp.difference(at_height(sl, r["ceiling_h"] - .03))
            ring, z = f.difference(f.buffer(-.03, join_style="mitre")), r["ceiling_h"]
            m.extrude(ring, z - .04, z - .0005, f"{r['crown']}|{r['id']}")
            m.flat(ring, z - .04, False, f"{r['crown']}|{r['id']}")
    roof = unary_union([rp for r, rp in rooms if r["kind"] != "outdoor"])
    m.flat(roof, s["H"] + .01, True, "cap|out")      # 低い天井の裏へ空の光が漏れるのを防ぐ
    return m.finish()


CUT = 2.03       # 立体間取りで見せる切断高さ(m)


def cut_cap(s) -> Mesh:
    """立体間取り用: 切断面のふた（歩行表示では使わない）。"""
    m = Mesh()
    m.flat(at_height(slabs(s), CUT), CUT - .004, True, "cap|cut")
    return m


def rect_at(at, rot, w, d):
    """器具の専有範囲。at は背面中央、rot は度（0で図の下向きが正面）。"""
    c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return Polygon([(at[0] + x * c - y * s_, at[1] + x * s_ + y * c) for x, y in
                    [(-w / 2, 0), (w / 2, 0), (w / 2, d), (-w / 2, d)]])


def colliders(s, footprints):
    """人がぶつかる線分と、三人称カメラをさえぎる線分。"""
    sl = slabs(s)
    body = unary_union([p for z0, z1, p in sl if z1 > .15 and z0 < 1.7])
    body = unary_union([body, *[wall_poly(w) for w in s["walls"] if w.get("rail")]])
    low = [(g, h) for g, h in footprints]
    walk = unary_union([body, *[g for g, _ in low]])
    cam = unary_union([body, *[g for g, h in low if h > 1.25]])
    seg = lambda g: [[round(v, 4) for v in (*a, *b)] for p in polys(g) for a, b, _ in ring_edges(p)]
    return {"walk": seg(walk), "camera": seg(cam)}


def doors(s):
    """動く建具。角度は平面座標での回転（ラジアン）。"""
    out = []
    for o in s["openings"]:
        if o["type"] not in ("swing", "double", "slide2", "slide1") or o["sill"] > .3:
            continue
        w = o["_wall"]
        u, n, _ = frame_of(w)
        J = .03
        a, b = o["at"] + J, o["at"] + o["w"] - J
        P = lambda t, d=0: (w["from"][0] + u[0] * t + n[0] * d, w["from"][1] + u[1] * t + n[1] * d)
        leaves = []
        if o["type"] in ("swing", "double"):
            off = o["side"] * (w["t"] / 2 + .012 - .0175)
            mid = (a + b) / 2
            spans = [(a, b - .003)] if o["type"] == "swing" and o["hinge"] == "start" else \
                    [(b, a + .003)] if o["type"] == "swing" else [(a, mid - .002), (b, mid + .002)]
            for h, tip in spans:
                sg = 1 if tip > h else -1
                leaves.append({"type": "rot", "pivot": P(h, off), "vec": [u[0] * (tip - h), u[1] * (tip - h)],
                               "angle": sg * o["side"] * math.radians(o.get("open_deg", 88))})
        elif o["type"] == "slide1":       # 片引き・襖: 壁の外側を滑る1枚
            off = o["side"] * (w["t"] / 2 + .030 + .035 * (o.get("track", 1) - 1))
            L = b - a + .05
            mv = (L - .06) * (1 if o.get("move", "end") == "end" else -1)
            leaves.append({"type": "slide", "pivot": P(a - .025, off), "vec": [u[0] * L, u[1] * L], "slide": [u[0] * mv, u[1] * mv]})
        else:
            half = (b - a) / 2
            for i, (x0, tr) in enumerate([(a, -.021), (b - half - .02, .021)]):
                mv = (half - .03) * (1 if i == 0 else -1)
                moves = (o.get("move", "start") == "start") == (i == 0)
                leaves.append({"type": "slide", "pivot": P(x0, tr), "vec": [u[0] * (half + .02), u[1] * (half + .02)],
                               "slide": [u[0] * mv, u[1] * mv] if moves else [0, 0]})
        out.append({"id": o["id"], "name": o.get("name", "ドア"), "kind": o["type"], "locked": o.get("locked", False),
                    "center": P((a + b) / 2), "u": u, "n": n, "h": o["h"] - J - .006, "leaf": o.get("leaf", "door_white"), "louver": o.get("louver", False),
                    "leaves": leaves})
    return out
