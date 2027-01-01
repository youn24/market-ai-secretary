"""再利用する設備・家具の部品庫。

局所座標: x=左右（中央0）, y=奥行き（0=背面, +が正面）, z=高さ。寸法は実物の一般的な規格値で、
特定メーカーの製品を再現したものではない。size を渡せば寸法だけ差し替えられる。
"""
from __future__ import annotations
import math

PARTS = {}


def part(name, w, d, h, collide=True):
    def reg(fn):
        PARTS[name] = {"size": (w, d, h), "fn": fn, "collide": collide}
        return fn
    return reg


@part("kitchen_i", 1.95, .65, 2.3)
def kitchen_i(b, w, d, h, f):
    b.box(0, d / 2 - .02, .0, w, d - .09, .09, "sash_black")
    n = max(2, round(w / .48))
    u = w / n
    b.box(0, d / 2 - .01, .09, w, d - .04, .71, "gloss_white")
    for i in range(n):
        x = -w / 2 + u * (i + .5)
        for z, hh in ((.10, .48), (.59, .20)):
            b.box(x, d - .02, z, u - .006, .02, hh, "gloss_white", .003)
            b.box(x, d + .0, z + hh - .05, .14, .018, .012, "chrome")
    b.box(0, d / 2, .80, w, d, .05, "steel", .004)
    b.box(0, .008, .85, w, .012, .55, "gloss_white")
    sx = w / 2 - .45
    b.box(sx, d / 2, .852, .62, .42, .003, "plastic_grey")
    b.box(sx, d / 2, .8555, .58, .38, .002, "steel")
    b.cyl(sx, .09, .85, .016, .26, "chrome")
    b.box(sx, .18, 1.10, .024, .20, .02, "chrome", .006)
    gx = -w / 2 + .36
    b.box(gx, d / 2, .85, .58, .46, .012, "black_glass", .004)
    for dx, dy in ((-.15, .05), (.15, .05), (0, -.12)):
        b.cyl(gx + dx, d / 2 + dy, .862, .075, .004, "plastic_grey")
    b.box(gx, .20, 1.62, .60, .38, .10, "plastic_grey", .01)
    b.box(gx, .13, 1.72, .60, .26, h - 1.72, "plastic_grey")
    m = w - .62
    k = max(1, round(m / .45))
    for i in range(k):
        x = w / 2 - m / k * (i + .5)
        b.box(x, .18, 1.62, m / k - .005, .36, h - 1.62, "gloss_white", .003)


@part("kitchen_l", 1.95, 1.9, 2.3)
def kitchen_l(b, w, d, h, f):
    """L型。背面の壁沿い w と、右の壁沿い d。footprint は2つの矩形で登録する。"""
    k = .62
    for cx, cy, ww, dd in ((0, k / 2, w, k), (w / 2 - k / 2, (d + k) / 2, k, d - k)):
        b.box(cx, cy, 0, ww - .03, dd - .03, .09, "sash_black")
        b.box(cx, cy, .09, ww - .02, dd - .02, .71, "gloss_white")
        b.box(cx, cy, .80, ww, dd, .05, "steel", .004)
    n = 4
    u = (w - k) / n
    for i in range(n):
        x = -w / 2 + u * (i + .5)
        for z, hh in ((.10, .54), (.65, .14)):
            b.box(x, k, z, u - .006, .02, hh, "gloss_white", .003)
            b.box(x, k + .02, z + hh - .04, .12, .018, .012, "plastic_grey")
    m = 3
    v = (d - k) / m
    for i in range(m):
        y = k + v * (i + .5)
        b.box(w / 2 - k, y, .10, .02, v - .006, .69, "gloss_white", .003)
        b.box(w / 2 - k - .02, y, .72, .018, .12, .012, "plastic_grey")
    b.box(0, .008, .85, w, .012, .6, "gloss_white")
    sy = k + (d - k) * .42
    b.box(w / 2 - .29, sy, .852, .44, .72, .003, "plastic_grey")
    b.box(w / 2 - .29, sy, .8555, .40, .68, .002, "steel")
    b.cyl(w / 2 - .06, sy, .85, .016, .24, "chrome")
    b.box(w / 2 - .15, sy, 1.08, .20, .024, .02, "chrome", .006)
    b.box(-w / 2 + .31, .19, 1.62, .60, .38, h - 1.62, "gloss_white", .01)
    r = w - .62
    for i in range(3):
        b.box(w / 2 - r / 3 * (i + .5), .18, 1.68, r / 3 - .005, .36, h - 1.68, "gloss_white", .003)


@part("fridge", .60, .65, 1.75)
def fridge(b, w, d, h, f):
    b.box(0, d / 2 - .02, .02, w, d - .05, h - .02, "plastic_grey", .012)
    for z0, z1 in ((.03, .52), (.53, 1.02), (1.03, h)):
        b.box(0, d - .03, z0, w, .05, z1 - z0 - .01, "gloss_white", .01)


@part("bathtub", 1.6, .75, .56)
def bathtub(b, w, d, h, f):
    b.box(0, d / 2, 0, w, d, h - .05, "bath_panel", .01)
    b.box(0, d / 2, h - .05, w, d, .05, "ceramic", .02)
    b.box(0, d / 2, h - .001, w - .2, d - .18, .004, "plastic_grey", .001)
    b.box(0, d / 2, h + .003, w - .26, d - .24, .002, "bath_floor")


@part("bath_wall_set", 1.0, .12, 2.0, collide=False)
def bath_wall_set(b, w, d, h, f):
    b.box(-.25, .012, 1.0, .35, .012, .75, "mirror")
    b.box(-.05, .05, .82, .9, .10, .03, "ceramic", .008)
    b.cyl(.22, .05, .95, .012, .95, "chrome")
    b.box(.22, .10, 1.72, .07, .14, .05, "ceramic", .015)
    b.box(.05, .05, .72, .26, .05, .05, "chrome", .015)


@part("toilet", .42, .75, .95)
def toilet(b, w, d, h, f):
    b.box(0, .10, .40, .40, .19, .42, "ceramic", .035)
    b.box(0, .11, .0, .22, .20, .42, "ceramic", .03)
    b.cyl(0, .47, .0, .135, .36, "ceramic", sy=1.55)
    b.cyl(0, .46, .36, .185, .05, "ceramic", sy=1.45)
    b.cyl(0, .46, .41, .19, .03, "gloss_white", sy=1.45)
    b.cyl(0, .10, .82, .008, .13, "chrome")


@part("vanity", .75, .52, 1.9)
def vanity(b, w, d, h, f):
    b.box(0, d / 2, 0, w, d - .06, .72, "gloss_white", .004)
    for s in (-1, 1):
        b.box(s * w / 4, d - .03, .08, w / 2 - .006, .018, .60, "gloss_white", .003)
        b.box(s * .09, d - .012, .62, .12, .016, .012, "plastic_grey")
    b.box(0, d / 2, .72, w, d, .11, "ceramic", .02)
    b.box(0, d / 2 + .04, .829, w - .16, d - .2, .003, "plastic_grey")
    b.cyl(0, .09, .83, .016, .16, "chrome")
    b.box(0, .15, .97, .026, .14, .022, "chrome", .006)
    b.box(0, .07, 1.05, w, .13, h - 1.05, "gloss_white", .006)
    b.box(0, .138, 1.10, w - .2, .008, h - 1.15, "mirror")


@part("washer_pan", .64, .64, .06)
def washer_pan(b, w, d, h, f):
    b.box(0, d / 2, 0, w, d, .025, "ceramic")
    for x, y, ww, dd in ((0, .02, w, .04), (0, d - .02, w, .04), (-w / 2 + .02, d / 2, .04, d), (w / 2 - .02, d / 2, .04, d)):
        b.box(x, y, 0, ww, dd, h, "ceramic", .006)
    b.cyl(w / 2 - .14, d - .16, .025, .045, .004, "chrome")
    b.cyl(0, .05, 1.15, .014, .05, "chrome")


@part("shoe_cabinet", .9, .36, 1.0)
def shoe_cabinet(b, w, d, h, f):
    b.box(0, d / 2, .08, w, d - .02, h - .11, "door_white")
    b.box(0, d / 2, h - .03, w, d, .03, "floor_oak", .003)
    for s in (-1, 1):
        b.box(s * w / 4, d - .01, .09, w / 2 - .006, .018, h - .13, "door_white", .003)


@part("sofa", 1.75, .82, .78)
def sofa(b, w, d, h, f):
    m = f.get("fabric", "fabric_grey")
    b.box(0, d / 2, .10, w, d, .20, m, .03)
    for s in (-1, 1):
        b.box(s * (w - .32) / 4, .5, .30, (w - .32) / 2 - .01, .60, .15, m, .04)
        b.box(s * (w - .32) / 4, .20, .42, (w - .32) / 2 - .01, .20, h - .42, m, .05)
        b.box(s * (w / 2 - .08), d / 2, .10, .16, d, .48, m, .035)
        for y in (.08, d - .08):
            b.cyl(s * (w / 2 - .1), y, 0, .016, .10, "walnut")
    b.box(0, .07, .28, w - .3, .14, h - .34, m, .04)


@part("low_table", 1.0, .5, .38)
def low_table(b, w, d, h, f):
    b.box(0, d / 2, h - .03, w, d, .03, "walnut", .006)
    for x in (-1, 1):
        for y in (.05, d - .05):
            b.cyl(x * (w / 2 - .06), y, 0, .017, h - .03, "walnut")


@part("dining_table", 1.2, .75, .72)
def dining_table(b, w, d, h, f):
    b.box(0, d / 2, h - .03, w, d, .03, "walnut", .006)
    for x in (-1, 1):
        for y in (.06, d - .06):
            b.box(x * (w / 2 - .06), y, 0, .05, .05, h - .03, "walnut", .004)


@part("chair", .44, .48, .80)
def chair(b, w, d, h, f):
    b.box(0, d / 2, .42, w, d - .04, .04, "linen", .015)
    for x in (-1, 1):
        b.cyl(x * (w / 2 - .03), d - .05, 0, .014, .42, "walnut")
        b.cyl(x * (w / 2 - .03), .04, 0, .014, h, "walnut")
    b.box(0, .035, .58, w - .04, .02, .2, "walnut", .006)


@part("bed", 1.0, 2.05, .9)
def bed(b, w, d, h, f):
    b.box(0, .02, 0, w, .04, h, "walnut", .008)
    b.box(0, d / 2, .08, w, d, .16, "walnut", .008)
    b.box(0, d / 2 + .01, .24, w - .04, d - .07, .20, "linen", .05)
    b.box(0, d * .64, .30, w + .01, d * .70, .17, "fabric_navy", .05)
    b.box(0, .28, .43, .62, .38, .11, "linen", .05)


@part("tv_board", 1.5, .4, .42)
def tv_board(b, w, d, h, f):
    b.box(0, d / 2, .08, w, d, h - .08, "walnut", .005)
    for s in (-1, 1):
        b.box(s * w / 4, d - .004, .10, w / 2 - .03, .012, h - .13, "walnut", .002)
    b.box(0, d / 2, h, .36, .18, .012, "sash_black")
    b.box(0, d / 2, h + .06, 1.10, .035, .63, "black_glass", .004)


@part("rug", 1.9, 1.4, .012, collide=False)
def rug(b, w, d, h, f):
    b.box(0, d / 2, 0, w, d, h, "rug", .004)


@part("plant", .36, .36, 1.3)
def plant(b, w, d, h, f):
    b.cyl(0, d / 2, 0, .14, .28, "ceramic")
    b.cyl(0, d / 2, .28, .012, h - .75, "walnut")
    for i in range(22):
        a, t = i * 2.4, i / 21
        r = .08 + .13 * math.sin(math.pi * (.15 + .8 * t))
        b.leaf(r * math.cos(a), d / 2 + r * math.sin(a), .55 + (h - .62) * t, a, .20, .09, "leaf")


@part("tatami6", 2.6, 3.5, .015, collide=False)
def tatami6(b, w, d, h, f):
    """6帖の敷き方。標準の並びで、縁は長辺のみ。mirror で左右反転。"""
    u, v = w / 3, d / 4
    mats = [(0, 0, 2, 1), (2, 0, 1, 2), (0, 1, 1, 2), (1, 1, 1, 2), (2, 2, 1, 2), (0, 3, 2, 1)]
    for x, y, ww, dd in mats:
        cx, cy = -w / 2 + (x + ww / 2) * u, (y + dd / 2) * v
        b.box(cx, cy, 0, ww * u - .002, dd * v - .002, h, "tatami")
        for s in (-1, 1):
            if ww > dd:
                b.box(cx, cy + s * (dd * v / 2 - .016), h, ww * u - .002, .028, .001, "tatami_heri")
            else:
                b.box(cx + s * (ww * u / 2 - .016), cy, h, .028, dd * v - .002, .001, "tatami_heri")


@part("closet_shelf", 1.7, .6, 1.0, collide=False)
def closet_shelf(b, w, d, h, f):
    b.box(0, d / 2, f.get("z", 900) / 1000, w, d, .03, "frame_white", .002)


@part("shoji_panel", .88, .03, 1.95, collide=False)
def shoji_panel(b, w, d, h, f):
    """窓の内側に寄せた障子1枚（固定表示）。"""
    for x in (-w / 2 + .015, w / 2 - .015):
        b.box(x, d / 2, 0, .03, d, h, "wood_trim")
    for z in (0, h - .03):
        b.box(0, d / 2, z, w - .06, d, .03, "wood_trim")
    for j in range(1, 4):
        b.box(-w / 2 + w * j / 4, d / 2, .03, .008, .014, h - .06, "wood_trim")
    for j in range(1, 9):
        b.box(0, d / 2, h * j / 9, w - .05, .014, .008, "wood_trim")
    b.box(0, d / 2, .03, w - .05, .003, h - .06, "shoji")


@part("nageshi", 2.5, .025, 1.75, collide=False)
def nageshi(b, w, d, h, f):
    b.box(0, d / 2, h, w, d, .09, "wood_trim", .003)


@part("curtain_box", 1.8, .1, 2.1, collide=False)
def curtain_box(b, w, d, h, f):
    b.box(0, d / 2, h, w, d, .09, "frame_white", .004)


@part("railing_cap", 1.0, .12, 1.1, collide=False)
def railing_cap(b, w, d, h, f):
    b.box(0, d / 2, h, w, d, .05, "sash_black", .004)


def size_of(f):
    return tuple(f["size"] or PARTS[f["type"]]["size"])


def footprints(s):
    """当たり判定用の専有範囲と高さ。"""
    from .geometry import rect_at
    from shapely.ops import unary_union
    out = []
    for f in s.get("fixtures", []):
        if f["type"] not in PARTS:
            raise KeyError(f"部品 {f['type']} は部品庫にありません")
        if not PARTS[f["type"]]["collide"]:
            continue
        w, d, h = size_of(f)
        if f["type"] == "washer_pan":
            h = .9
        g = rect_at(f["at"], f["rot"], w, d)
        if f["type"] == "kitchen_l":
            import math
            k, c, n = .62, math.cos(math.radians(f["rot"])), math.sin(math.radians(f["rot"]))
            ax = w / 2 - k / 2
            g = unary_union([rect_at(f["at"], f["rot"], w, k),
                             rect_at((f["at"][0] + ax * c, f["at"][1] + ax * n), f["rot"], k, d)])
        out.append((g, h))
    return out
