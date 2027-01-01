"""物件データ(JSON)の読み込みと検査。単位は読み込み後すべてメートル。

数値の根拠 (src):
  measured … 現地実測・寸法入り図面   plan … 間取り図からの読み取り(縮尺は逆算)
  photo    … 写真からの目視推定       assumed … 根拠なしの仮の値
"""
from __future__ import annotations
import copy, json, math
from pathlib import Path
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

JO_M2 = 1.62            # 不動産広告の1畳（壁芯）
SRC = ("measured", "plan", "photo", "assumed")
OPENING = ("swing", "double", "slide2", "slide1", "open", "window2")


class SpecError(ValueError):
    pass


def solve_scale(spec) -> dict:
    """帖数が書かれた部屋から mm/px を逆算する。部屋ごとの値も返し、食い違いを見えるようにする。"""
    cal = spec["scale"]
    rooms = {r["id"]: r for r in spec["rooms"]}
    per = {}
    for rid in cal["calibrate_with"]:
        r = rooms[rid]
        per[rid] = 1000 * math.sqrt(r["declared_jo"] * JO_M2 / Polygon(r["polygon"]).area)
    mm = sum(per.values()) / len(per)
    return {"mm_per_px": mm, "per_room": per,
            "spread_pct": 100 * (max(per.values()) - min(per.values())) / mm}


def load(path) -> dict:
    return normalize(json.loads(Path(path).read_text(encoding="utf-8")))


def normalize(raw: dict) -> dict:
    s = copy.deepcopy(raw)
    d = {"ceiling_h": 2400, "wall_t": 100, "door_h": 2000, **s.get("defaults", {})}
    if "scale" in s:
        s["scale_result"] = solve_scale(s)
        k = s["scale_result"]["mm_per_px"] / 1000
        ox, oy = s["scale"]["origin"]
    else:
        k, ox, oy = 0.001, 0, 0
    pt = lambda p: ((p[0] - ox) * k, (p[1] - oy) * k)
    # *_mm は常にmm。それ以外の平面座標は図の単位（pxまたはmm）。
    for r in s["rooms"]:
        r["polygon"] = [pt(p) for p in r["polygon"]]
        r["ceiling_h"] = r.get("ceiling_h", d["ceiling_h"]) / 1000
        r["floor_z"] = r.get("floor_z", 0) / 1000
        r.setdefault("kind", "room")
        if "lamp_at" in r:
            r["lamp_at"] = pt(r["lamp_at"])
    for w in s["walls"]:
        w["from"], w["to"] = pt(w["from"]), pt(w["to"])
        w["t"] = w.get("t", d["wall_t"]) / 1000
        w["h"] = w["h"] / 1000 if "h" in w else None
    walls = {w["id"]: w for w in s["walls"]}
    for o in s["openings"]:
        if o["wall"] not in walls:
            raise SpecError(f"建具 {o['id']}: 壁 {o['wall']} がありません")
        o["at"] *= k
        o["w"] *= k
        o["h"] = o.get("h", d["door_h"]) / 1000
        o["sill"] = o.get("sill", 0) / 1000
        o["_wall"] = walls[o["wall"]]
        o.setdefault("side", 1)
        o.setdefault("hinge", "start")
    for f in s.get("fixtures", []):
        f["at"] = pt(f["at"])
        f.setdefault("rot", 0)
        f["size"] = [v / 1000 for v in f["size"]] if "size" in f else None
    s["spawn"]["at"] = pt(s["spawn"]["at"])
    for c in s.get("shots", []):
        c["at"], c["look"] = pt(c["at"]), pt(c["look"])
    s["tour"] = [pt(p) for p in s.get("tour", [])]
    s["panos"] = [{"at": pt(p[:2]), "room": p[2]} for p in s.get("panos", [])]
    s["H"] = max(r["ceiling_h"] for r in s["rooms"])
    s["defaults"] = d
    validate(s)
    return s


def frame_of(wall):
    (x0, y0), (x1, y1) = wall["from"], wall["to"]
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1e-6:
        raise SpecError(f"壁 {wall['id']}: 長さが0です")
    u = ((x1 - x0) / L, (y1 - y0) / L)
    return u, (-u[1], u[0]), L


def wall_poly(w):
    return LineString([w["from"], w["to"]]).buffer(w["t"] / 2, cap_style="square", join_style="mitre")


def opening_poly(o, extra=0.002):
    w = o["_wall"]
    u, n, _ = frame_of(w)
    a, b = o["at"], o["at"] + o["w"]
    h = w["t"] / 2 + extra
    P = lambda s, t: (w["from"][0] + u[0] * s + n[0] * t, w["from"][1] + u[1] * s + n[1] * t)
    return Polygon([P(a, -h), P(b, -h), P(b, h), P(a, h)])


def validate(s):
    errs = []
    ids = [x["id"] for k in ("rooms", "walls", "openings") for x in s[k]]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errs.append(f"IDの重複: {sorted(dup)}")
    polys = []
    for r in s["rooms"]:
        p = Polygon(r["polygon"])
        if not p.is_valid or p.area < 0.1:
            errs.append(f"部屋 {r['id']}: 輪郭が不正です")
            continue
        for q, rid in polys:
            if p.intersection(q).area > 0.01:
                errs.append(f"部屋 {r['id']} と {rid} が重なっています")
        polys.append((p, r["id"]))
    for o in s["openings"]:
        if o["type"] not in OPENING:
            errs.append(f"建具 {o['id']}: 種類 {o['type']} は未対応")
        _, _, L = frame_of(o["_wall"])
        if o["at"] < 0 or o["at"] + o["w"] > L + 1e-6:
            errs.append(f"建具 {o['id']}: 壁からはみ出しています")
        top = o["_wall"]["h"] or s["H"]
        if o["sill"] + o["h"] > top + 1e-6:
            errs.append(f"建具 {o['id']}: 天井より高いです")
        zone = opening_poly(o)
        for w in s["walls"]:
            if w is not o["_wall"] and zone.intersection(wall_poly(w)).area > 1e-4:
                errs.append(f"建具 {o['id']}: 壁 {w['id']} と重なっています")
        for o2 in s["openings"]:
            if o2["id"] < o["id"] and zone.intersection(opening_poly(o2)).area > 1e-4:
                errs.append(f"建具 {o['id']} と {o2['id']} が重なっています")
    for k in ("rooms", "walls", "openings", "fixtures"):
        for x in s.get(k, []):
            src = x.get("src", s.get("default_src", "assumed"))
            if src not in SRC:
                errs.append(f"{k}:{x.get('id', x.get('type'))}: 根拠 {src} は不明")
            x["src"] = src
    if errs:
        raise SpecError("\n".join(errs))


def jo_report(s):
    """図から計算した帖数と、広告に書かれた帖数の突き合わせ。"""
    out = []
    by = {r["id"]: r for r in s["rooms"]}
    for r in s["rooms"]:
        if "declared_jo" not in r:
            continue
        a = sum(Polygon(by[i]["polygon"]).area for i in [r["id"], *r.get("jo_includes", [])])
        jo = a / JO_M2
        out.append({"room": r["name"], "declared": r["declared_jo"], "computed": round(jo, 2),
                    "diff_pct": round(100 * (jo / r["declared_jo"] - 1), 1)})
    return out


def provenance(s):
    c = dict.fromkeys(SRC, 0)
    for k in ("rooms", "walls", "openings", "fixtures"):
        for x in s.get(k, []):
            c[x["src"]] += 1
    return c
