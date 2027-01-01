"""全物件で使い回す材質と手続き生成テクスチャ。物件写真は使わない（権利と継ぎ目の問題を避ける）。"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

# color は sRGB(0-1)。tex があるものは画像の平均色が使われる。tile は画像1枚の実寸(m)。
LIB = {
    "wallpaper": dict(color=(.93, .92, .90), rough=.92, normal="paper", tile=.5, nscale=.35),
    "wallpaper_warm": dict(color=(.93, .89, .82), rough=.92, normal="paper", tile=.5, nscale=.35),
    "ceiling": dict(color=(.95, .95, .94), rough=.95, normal="paper", tile=.5, nscale=.3),
    "floor_oak": dict(tex="oak", rough=.38, tile=1.818, normal="oak_n", nscale=.5),
    "floor_white": dict(tex="whitewood", rough=.33, tile=1.818, normal="oak_n", nscale=.4),
    "cushion_floor": dict(color=(.80, .72, .62), rough=.55),
    "tile_dark": dict(tex="stonetile", rough=.5, tile=.9),
    "tatami": dict(tex="tatami", rough=.85, tile=.45),
    "tatami_heri": dict(color=(.22, .25, .25), rough=.9),
    "bath_panel": dict(color=(.94, .94, .92), rough=.22),
    "bath_floor": dict(color=(.88, .88, .86), rough=.5),
    "balcony_floor": dict(color=(.66, .58, .53), rough=.6),
    "exterior": dict(color=(.72, .71, .69), rough=.9),
    "brick": dict(tex="brick", rough=.8, tile=.48),
    "cap": dict(color=(.25, .26, .28), rough=1.0),
    "frame_white": dict(color=(.93, .92, .90), rough=.5),
    "wood_trim": dict(color=(.58, .36, .20), rough=.5),
    "skirting": dict(color=(.92, .91, .88), rough=.5),
    "kamachi": dict(color=(.85, .78, .66), rough=.4),
    "door_white": dict(color=(.94, .93, .905), rough=.45),
    "door_oak": dict(tex="oak", rough=.45, tile=1.818),
    "door_black": dict(color=(.09, .08, .08), rough=.45),
    "fusuma": dict(color=(.93, .925, .91), rough=.9),
    "shoji": dict(color=(.95, .93, .85), rough=.95),
    "sash_black": dict(color=(.06, .06, .065), rough=.4, metal=.5),
    "sash_silver": dict(color=(.72, .73, .74), rough=.35, metal=.7),
    "glass": dict(color=(.85, .93, .93), rough=.03, opacity=.13),
    "steel": dict(color=(.72, .72, .72), rough=.24, metal=1.0),
    "chrome": dict(color=(.85, .85, .86), rough=.1, metal=1.0),
    "mirror": dict(color=(.92, .93, .93), rough=.03, metal=1.0),
    "gloss_white": dict(color=(.95, .95, .94), rough=.16),
    "ceramic": dict(color=(.96, .96, .95), rough=.1),
    "black_glass": dict(color=(.03, .03, .035), rough=.06),
    "plastic_grey": dict(color=(.72, .73, .74), rough=.45),
    "fabric_grey": dict(color=(.55, .56, .57), rough=.95, normal="paper", tile=.25, nscale=.8),
    "fabric_navy": dict(color=(.20, .26, .36), rough=.95, normal="paper", tile=.25, nscale=.8),
    "linen": dict(color=(.92, .91, .88), rough=.95, normal="paper", tile=.25, nscale=.6),
    "rug": dict(color=(.80, .77, .71), rough=1.0, normal="paper", tile=.2, nscale=1.0),
    "walnut": dict(tex="walnut", rough=.42, tile=1.2),
    "leaf": dict(color=(.20, .36, .17), rough=.7),
    "lamp": dict(color=(1, 1, 1), rough=1, emissive=1.0),
}


def _noise(rng, n, sy, sx):
    a = gaussian_filter(rng.standard_normal((n, n)), (sy, sx), mode="wrap")
    return a / a.std()


def _planks(rng, n, strips, base, amp, groove=.55):
    """床板。縦に strips 本、板ごとに色と木目をずらす。"""
    img = np.zeros((n, n, 3))
    h = np.ones((n, n))
    grain = _noise(rng, n, 1.1, 60) * .6 + _noise(rng, n, 3.5, 140)
    e = np.linspace(0, n, strips + 1).astype(int)
    for i, (a, b) in enumerate(zip(e, e[1:])):
        cut = int(rng.uniform(0, n))
        sh = int(rng.uniform(0, n))
        rows = np.roll(grain[a:b], sh, axis=1)
        tone = np.where(((np.arange(n) - cut) % n) < n // 2, rng.normal(0, 1), rng.normal(0, 1))
        v = rows * amp + tone[None] * amp * 1.1
        img[a:b] = np.array(base)[None, None] * (1 + v[..., None] * np.array([.9, 1.0, 1.15]))
        h[a] = h[b - 1] = groove
        for c in (cut, (cut + n // 2) % n):
            h[a:b, c] = groove
    return np.clip(img * (.72 + .28 * h[..., None]), 0, 1), h


def _normal(h, k):
    gy, gx = np.roll(h, -1, 0) - np.roll(h, 1, 0), np.roll(h, -1, 1) - np.roll(h, 1, 1)
    v = np.dstack([-gx * k, gy * k, np.ones_like(h)])
    return v / np.linalg.norm(v, axis=2, keepdims=True) * .5 + .5


def make_textures(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    T, n = {}, 1024
    T["oak"], h = _planks(rng, n, 18, (.72, .635, .53), .038)
    T["oak_n"] = _normal(gaussian_filter(h, .8, mode="wrap"), 1.2)
    T["whitewood"], _ = _planks(rng, n, 18, (.87, .84, .78), .018, .7)
    T["walnut"], _ = _planks(rng, n, 6, (.40, .27, .18), .09, .8)
    m = 512
    T["paper"] = _normal(_noise(rng, m, 1.6, 1.6) * .06 + _noise(rng, m, 5, 5) * .08, 1.6)
    y, x = np.mgrid[:m, :m]
    weave = .5 + .5 * np.cos(2 * np.pi * y * 64 / m)
    warp = .5 + .5 * np.cos(2 * np.pi * x * 32 / m + np.pi * ((y * 64 // m) % 2))
    t = .86 + .10 * weave + .05 * warp + _noise(rng, m, 1, 14) * .02
    T["tatami"] = np.clip(t[..., None] * np.array([.72, .71, .50]), 0, 1)
    g = np.ones((m, m))
    for k in range(0, m, m // 3):
        g[k:k + 3] = g[:, k:k + 3] = .7
    T["stonetile"] = np.clip((.42 + _noise(rng, m, 6, 6)[..., None] * .012) * np.array([1, .96, .9]) * g[..., None], 0, 1)
    b = np.zeros((m, m, 3))
    rows, cols = 6, 2
    for r in range(rows):
        for c in range(cols):
            col = np.array([.47, .30, .25]) * rng.normal(1, .10)
            ys, xs = slice(r * m // rows, (r + 1) * m // rows), (np.arange(m // cols) + c * m // cols + (r % 2) * m // (2 * cols)) % m
            b[ys, xs] = col
            b[r * m // rows:r * m // rows + 8] = .62
            b[ys, xs[0]:xs[0] + 8] = .62
    T["brick"] = np.clip(b * (1 + _noise(rng, m, 2, 2)[..., None] * .04), 0, 1)
    mean = {}
    for k, a in T.items():
        Image.fromarray((a * 255).round().astype("uint8")).save(out / f"{k}.webp", quality=86, method=6)
        mean[k] = tuple(float(v) for v in a.reshape(-1, 3).mean(0))
    return mean


def export_lib(out: Path):
    mean = make_textures(out / "tex")
    lib = {k: {**v, "color": list(mean[v["tex"]] if v.get("tex") else v["color"])} for k, v in LIB.items()}
    (out / "materials.json").write_text(json.dumps(lib, indent=1))
    return lib
