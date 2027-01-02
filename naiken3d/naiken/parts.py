"""再利用する設備・家具の部品庫。

局所座標: x=左右（中央0）, y=奥行き（0=背面, +が正面）, z=高さ。寸法は実物の一般的な規格値で、
特定メーカーの製品を再現したものではない。size を渡せば寸法だけ差し替えられる。
"""
from __future__ import annotations
import math

PARTS = {}
KL = (.62, .62, .28)          # L型キッチン: 奥行き・ガス台の幅・隅の斜め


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
    """隅が斜めのL型。背面の壁沿い w（左端に低いガス台）と、右の壁沿い d。"""
    from shapely.geometry import Polygon, box
    k, g, c = KL
    R, L = w / 2, -w / 2
    P = Polygon([(L + g, 0), (R, 0), (R, d), (R - k, d), (R - k, k + c), (R - k - c, k), (L + g, k)])
    b.slab(P.buffer(-.05, join_style="mitre"), 0, .09, "sash_black")
    sx, sy, hw, hd = R - .33, k + c + .40, .19, .32
    body = P.buffer(-.021, join_style="mitre")
    b.slab(body, .09, .62, "gloss_white")
    b.slab(body.difference(box(sx - hw - .01, sy - hd - .01, sx + hw + .01, sy + hd + .01)), .62, .80, "gloss_white")      # 流しの底より上はくり抜く
    b.slab(P.difference(box(sx - hw, sy - hd, sx + hw, sy + hd).buffer(-.04).buffer(.04)), .80, .84, "steel")
    b.loft([(sx, sy, .84, hw, hd, .04), (sx, sy, .83, hw - .004, hd - .004, .04), (sx, sy, .66, hw - .02, hd - .02, .05), (sx, sy, .65, hw - .05, hd - .05, .05)], "steel_dark", cap1=True)
    b.cyl(sx, sy, .651, .055, .004, "chrome")
    for x, y, ww, dd in ((g / 2, .012, w - g, .024), (R - .012, d / 2, .024, d)):
        b.box(x, y, .84, ww, dd, .13, "steel", .006)
    for i in range(7):                               # 水切りの溝
        b.box(R - .20 - i * .045, d - .20, .8402, .012, .26, .0015, "steel")
    # 左端の低いガス台
    b.box(L + g / 2, k / 2 - .03, 0, g - .04, k - .12, .09, "sash_black")
    b.box(L + g / 2, k / 2 - .01, .09, g - .004, k - .03, .55, "gloss_white")
    b.box(L + g / 2, k / 2, .64, g, k, .035, "steel", .004)
    b.box(L + g / 2, .012, .675, g, .024, .295, "steel", .004)

    def front(q, x, z, ww, hh, drawer=False):
        q.box(x, .01, z, ww - .006, .02, hh, "gloss_white", .003)
        q.tube([(x - .05, .02, z + hh - .045), (x - .045, .045, z + hh - .05), (x + .045, .045, z + hh - .05), (x + .05, .02, z + hh - .045)], .007, "handle", 6)
    q = b.sub()
    front(q, L + g / 2, .10, g, .53)
    n, x0, x1 = 4, L + g, R - k - c
    u = (x1 - x0) / n
    for i in range(n):
        front(q, x0 + u * (i + .5), .10, u, .51)
        front(q, x0 + u * (i + .5), .62, u, .17)
    b.add(q, (0, k - .02))
    q = b.sub()
    front(q, 0, .10, c * 1.414 - .01, .69)
    b.add(q, (R - k - c / 2 + .014, k + c / 2 - .014), 45)
    q, v, y0 = b.sub(), .36, k + c
    m = (d - y0 - v) / 2
    for i in range(2):
        front(q, y0 + m * (i + .5), .10, m, .69)
    for i in range(4):
        front(q, d - v / 2, .10 + i * .1725, v, .168)
    b.add(q, (R - k + .02, 0), 90)
    b.box(R - k / 2, d - .009, 0, k, .018, .84, "taupe")
    # 壁のパネル・換気扇・吊戸棚
    b.box(0, .004, .97, w, .008, .75, "splash")
    b.box(R - .004, d / 2, .97, .008, d, .75, "splash")
    hx = L + .32
    b.loft([(hx, .30, 1.60, .30, .30, .012), (hx, .30, 1.66, .30, .30, .012), (hx, .235, 2.10, .30, .235, .012), (hx, .235, 2.14, .30, .235, .012)], "hood", cap1=True)
    b.box(hx, .30, 1.604, .56, .54, .004, "sash_black")
    b.box(hx, .20, 2.14, .50, .36, h - 2.14, "taupe")
    for i in range(7):
        b.box(hx - .18 + i * .06, .473, 2.085, .04, .006, .012, "sash_black")
    e, c2, yb = .35, .30, d * .72
    Q = Polygon([(hx + .31, 0), (R, 0), (R, yb), (R - e, yb), (R - e, e + c2), (R - e - c2, e), (hx + .31, e)])
    z, hh = 1.70, h - 1.70
    b.slab(Q, z, h, "taupe")
    panel = lambda q, x, ww: q.box(x, .01, z + .003, ww - .005, .02, hh - .006, "gloss_white", .003)
    q, x0 = b.sub(), hx + .31
    u = (R - e - c2 - x0) / 3
    for i in range(3):
        panel(q, x0 + u * (i + .5), u)
    b.add(q, (0, e))
    q = b.sub()
    for s in (-1, 1):
        panel(q, s * c2 * .3535, c2 * .707)
    b.add(q, (R - e - c2 / 2, e + c2 / 2), 45)
    q = b.sub()
    u = (yb - e - c2) / 2
    for i in range(2):
        panel(q, e + c2 + u * (i + .5), u)
    b.add(q, (R - e, 0), 90)
    b.tube([(R - .22, e + c2 + .1, 1.70), (R - .22, e + c2 + .1, 1.50), (R - .22, d - .1, 1.50), (R - .22, d - .1, 1.70)], .007, "chrome")
    fy = sy - .05
    b.cyl(R - .09, fy, .84, .026, .10, "chrome")
    b.tube([(R - .09, fy, .92), (R - .13, fy, 1.00), (R - .24, fy, 1.06), (R - .30, fy, 1.06), (R - .32, fy, 1.03)], .012, "chrome")
    b.tube([(R - .09, fy, .94), (R - .07, fy + .04, 1.00), (R - .07, fy + .10, 1.03)], .008, "chrome")


@part("fridge", .60, .65, 1.75)
def fridge(b, w, d, h, f):
    b.box(0, d / 2 - .02, .02, w, d - .05, h - .02, "plastic_grey", .012)
    for z0, z1 in ((.03, .52), (.53, 1.02), (1.03, h)):
        b.box(0, d - .03, z0, w, .05, z1 - z0 - .01, "gloss_white", .01)


@part("bathtub", 1.6, .75, .56)
def bathtub(b, w, d, h, f):
    y = d / 2
    b.loft([(0, y, 0, w / 2, y, .005), (0, y, h - .05, w / 2, y, .005)], "bath_panel")
    b.loft([(0, y, h - .05, w / 2, y, .006), (0, y, h - .01, w / 2, y, .012), (0, y, h, w / 2 - .01, y - .01, .02),
            (0, y, h, w / 2 - .07, y - .06, .12), (0, y, h - .012, w / 2 - .085, y - .075, .12), (0, y, h - .35, w / 2 - .15, y - .11, .13),
            (0, y, h - .42, w / 2 - .20, y - .16, .12)], "tub", cap1=True, n=8)


@part("bath_wall_set", 1.0, .12, 2.0, collide=False)
def bath_wall_set(b, w, d, h, f):
    """鏡・混合水栓・シャワー・給湯リモコン。"""
    m = -1 if f.get("mirror") else 1
    b.box(-.30 * m, .008, .92, .34, .008, .62, "mirror")
    for s in (-1, 1):
        b.box(-.30 * m + s * .12, .012, .905, .03, .016, .02, "plastic_grey")
    x = .22 * m
    b.tube([(x - .09, .0, .80), (x - .09, .05, .80), (x + .09, .05, .80), (x + .09, .0, .80)], .014, "chrome")
    for s in (-1, 1):
        b.cyl(x + s * .09, .05, .815, .022, .035, "ceramic")
    b.tube([(x, .05, .80), (x, .09, .77), (x, .17, .74), (x, .18, .71)], .010, "chrome")
    hx = x - .20 * m
    b.tube([(x, .05, .80), (x - .05 * m, .07, .55), (x - .12 * m, .06, .38), (hx + .02 * m, .05, .50), (hx, .05, .85), (hx, .05, 1.10)], .007, "ceramic")
    b.tube([(hx, .05, 1.08), (hx, .055, 1.25), (hx, .09, 1.30)], .014, "ceramic")
    b.cyl(hx, .09, 1.285, .032, .02, "ceramic")
    b.box(hx, .02, 1.10, .05, .04, .05, "ceramic", .01)
    b.box(x + .14 * m, .010, .98, .13, .018, .10, "ceramic", .004)
    b.box(x + .14 * m, .0195, 1.02, .07, .002, .035, "black_glass")


@part("toilet", .42, .75, .95)
def toilet(b, w, d, h, f):
    b.loft([(0, .105, .40, .19, .095, .04), (0, .105, .42, .20, .10, .045), (0, .105, .775, .205, .10, .045), (0, .105, .785, .195, .09, .045)], "ceramic", cap0=True, cap1=True, n=6)
    b.loft([(0, .105, .80, .208, .104, .045), (0, .105, .825, .205, .10, .045), (0, .105, .83, .15, .06, .04), (0, .105, .80, .11, .04, .04)], "ceramic", cap1=True, n=6)
    b.loft([(0, .36, 0, .115, .26, .11), (0, .37, .03, .105, .255, .10), (0, .38, .20, .105, .25, .10), (0, .42, .32, .16, .27, .15), (0, .43, .38, .185, .28, .18)], "ceramic", cap1=True, n=8)
    b.box(0, .17, .30, .24, .16, .12, "ceramic", .03)
    b.loft([(0, .45, .385, .185, .27, .18), (0, .45, .405, .19, .275, .185), (0, .45, .415, .19, .275, .185), (0, .45, .435, .185, .27, .18), (0, .45, .442, .15, .23, .15)], "gloss_white", cap0=True, cap1=True, n=8)
    b.tube([(0, .05, .82), (0, .05, .93), (0, .07, .955), (0, .10, .955), (0, .115, .93)], .008, "chrome")
    b.tube([(-.20, .02, .22), (-.20, .05, .22), (-.19, .07, .40), (-.16, .08, .50)], .007, "chrome")


@part("vanity", .75, .52, 1.9)
def vanity(b, w, d, h, f):
    b.box(0, d / 2 - .02, .05, w - .04, d - .07, .63, "gloss_white", .003)
    b.box(0, d / 2 - .05, 0, w - .06, d - .12, .05, "plastic_grey")
    for s in (-1, 1):
        b.box(s * (w - .04) / 4, d - .045, .07, (w - .04) / 2 - .004, .018, .58, "gloss_white", .003)
        b.box(s * .11, d - .025, .60, .16, .022, .018, "handle", .006)
    y = d / 2
    b.loft([(0, y, .67, w / 2 - .03, y - .02, .02), (0, y, .74, w / 2 - .005, y, .02), (0, y, .775, w / 2, y, .02), (0, y, .785, w / 2 - .008, y - .008, .02),
            (0, y + .05, .782, w / 2 - .045, y - .10, .06), (0, y + .05, .77, w / 2 - .055, y - .11, .06), (0, y + .04, .64, w / 2 - .11, y - .15, .07)], "ceramic", cap0=True, cap1=True, n=6)
    b.cyl(.0, y + .04, .641, .025, .004, "chrome")
    b.tube([(-.04, .08, .78), (-.04, .08, .90), (-.03, .09, .94), (.0, .13, .955), (.03, .17, .935)], .015, "ceramic")
    b.cyl(.09, .09, .78, .022, .035, "ceramic")
    b.box(0, .015, .785, w, .03, .385, "gloss_white", .003)
    b.box(0, .05, 1.17, w * .44, .09, h - 1.17, "gloss_white")
    b.box(0, .0975, 1.175, w * .44 - .006, .006, h - 1.18, "mirror")
    for s in (-1, 1):                                  # 両脇の棚
        x = s * w * .36
        b.box(x, .012, 1.17, w * .28, .024, h - 1.17, "ceramic")
        b.box(s * (w / 2 - .008), .06, 1.17, .016, .11, h - 1.17, "ceramic", .003)
        for z in (1.17, 1.17 + (h - 1.17) * .42, 1.17 + (h - 1.17) * .78):
            b.box(x, .065, z, w * .28, .13, .02, "ceramic", .006)
            b.box(x, .128, z + .02, w * .27, .008, .025, "ceramic", .003)


@part("washer_pan", .64, .64, .06)
def washer_pan(b, w, d, h, f):
    y = d / 2
    b.loft([(0, y, 0, w / 2, y, .02), (0, y, h - .008, w / 2, y, .02), (0, y, h, w / 2 - .008, y - .008, .02), (0, y, h, w / 2 - .03, y - .03, .03), (0, y, .022, w / 2 - .04, y - .04, .03)], "ceramic", cap1=True)
    b.cyl(w / 2 - .14, d - .16, .022, .045, .006, "chrome")
    b.tube([(0, 0, 1.15), (0, .05, 1.15), (0, .07, 1.13), (0, .07, 1.09)], .011, "chrome")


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
        b.box(cx, cy, 0, ww * u - .002, dd * v - .002, h, "tatami" if ww > dd else "tatami_v")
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
    """窓の内側に寄せた障子1枚（固定表示）。4列×9段。"""
    k, lo, hi = .035, .075, .045
    for x in (-w / 2 + k / 2, w / 2 - k / 2):
        b.box(x, d / 2, 0, k, d, h, "wood_dark", .001)
    b.box(0, d / 2, 0, w - 2 * k, d, lo, "wood_dark")
    b.box(0, d / 2, h - hi, w - 2 * k, d, hi, "wood_dark")
    for j in range(1, 4):
        b.box(-w / 2 + k + (w - 2 * k) * j / 4, d / 2, lo, .012, .018, h - lo - hi, "wood_dark")
    for j in range(1, 9):
        b.box(0, d / 2, lo + (h - lo - hi) * j / 9, w - 2 * k, .018, .012, "wood_dark")
    b.box(0, d / 2 - .009, lo, w - 2 * k, .002, h - lo - hi, "shoji")


@part("nageshi", 2.5, .025, 1.75, collide=False)
def nageshi(b, w, d, h, f):
    b.box(0, d / 2, h, w, d, .09, "wood_trim", .003)


@part("curtain_box", 1.8, .1, 2.1, collide=False)
def curtain_box(b, w, d, h, f):
    b.box(0, d / 2, h, w, d, .11, "frame_white", .004)


@part("beam", 3.0, .3, .3, collide=False)
def beam(b, w, d, h, f):
    """下がり梁。size は 長さ・出幅・下がり。crown を付けると上端に廻り縁が回る。"""
    top = f.get("top", 2400) / 1000
    b.box(0, d / 2, top - h, w, d, h - .0005, f.get("mat", "wallpaper"))
    if f.get("crown"):
        b.box(0, d + .012, top - .04, w, .024, .0395, f["crown"])


@part("outlet", .07, .01, .12, collide=False)
def outlet(b, w, d, h, f):
    b.box(0, d / 2, 0, w, d, h, "switch", .003)
    for z in ((.035, .075) if not f.get("switch") else ()):
        for s in (-1, 1):
            b.box(s * .006, d + .0004, z, .002, .001, .010, "sash_black")
    if f.get("switch"):
        b.box(0, d + .001, .02, w * .6, .003, h - .04, "switch", .001)


@part("ceiling_rose", .07, .07, .02, collide=False)
def ceiling_rose(b, w, d, h, f):
    b.cyl(0, 0, f.get("top", 2400) / 1000 - h, w / 2, h, "switch")


@part("railing_cap", 1.0, .12, 1.1, collide=False)
def railing_cap(b, w, d, h, f):
    b.box(0, d / 2, h, w, d, .05, "sash_black", .004)


def size_of(f):
    return tuple(f["size"] or PARTS[f["type"]]["size"])


def footprints(s):
    """当たり判定用の専有範囲と高さ。"""
    from .geometry import rect_at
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
            from shapely.affinity import rotate, translate
            from shapely.geometry import Polygon
            k, _, c = KL
            P = Polygon([(-w / 2, 0), (w / 2, 0), (w / 2, d), (w / 2 - k, d), (w / 2 - k, k + c), (w / 2 - k - c, k), (-w / 2, k)])
            g = translate(rotate(P, f["rot"], origin=(0, 0)), *f["at"])
        out.append((g, h))
    return out
