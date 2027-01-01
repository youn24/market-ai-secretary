"""寸法データの検査と、データ→形状の整合。Blender不要・数秒で終わる。"""
import copy, json, math, os
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point, Polygon, box
from naiken import geometry, parts, spec

ROOT = Path(__file__).resolve().parents[1]
RAW = json.loads((ROOT / "specs/testfield_1ldk.json").read_text())


@pytest.fixture(scope="module")
def s():
    return spec.load(os.environ["NAIKEN_SPEC"]) if "NAIKEN_SPEC" in os.environ else spec.normalize(RAW)


def bad(edit):
    r = copy.deepcopy(RAW)
    edit(r)
    with pytest.raises(spec.SpecError) as e:
        spec.normalize(r)
    return str(e.value)


def test_rejects_opening_outside_wall():
    assert "はみ出し" in bad(lambda r: r["openings"][0].update(at=6000))


def test_rejects_opening_over_other_wall():
    assert "重なって" in bad(lambda r: r["openings"][1].update(at=1400))


def test_rejects_overlapping_rooms():
    assert "重なって" in bad(lambda r: r["rooms"][0].update(polygon=[[2000, 0], [3640, 0], [3640, 910], [2000, 910]]))


def test_rejects_door_above_ceiling():
    assert "天井より高い" in bad(lambda r: r["openings"][1].update(h=2600))


def test_rejects_unknown_provenance():
    assert "根拠" in bad(lambda r: r["walls"][0].update(src="たぶん"))


def test_declared_area_matches(s):
    if "NAIKEN_SPEC" in os.environ:
        pytest.skip("仮モデルの帖数差は不合格にせず、画面と報告に表示する")
    for j in spec.jo_report(s):
        assert abs(j["diff_pct"]) < 1.5, j


def test_rooms_tile_the_plan(s):
    """部屋の間に、どの部屋でもない隙間がない。"""
    u = geometry.unary_union([Polygon(r["polygon"]) for r in s["rooms"]])
    assert u.geom_type == "Polygon" and not u.interiors
    if "NAIKEN_SPEC" not in os.environ:
        assert abs(u.area - 6.37 * 8.48) < 1e-6


def test_scale_recovery_from_floorplan():
    """既知の縮尺で描いた図を、帖数だけから元の縮尺に戻せる。"""
    px = 25.4
    fake = {"scale": {"calibrate_with": ["a", "b"], "origin": [0, 0]},
            "rooms": [{"id": i, "polygon": [[0, 0], [w / px, 0], [w / px, h / px], [0, h / px]], "declared_jo": w * h / 1e6 / 1.62}
                      for i, w, h in (("a", 3640, 2730), ("b", 4550, 3640))]}
    r = spec.solve_scale(fake)
    assert abs(r["mm_per_px"] - px) < 1e-6 and r["spread_pct"] < 1e-6


def test_openings_cut_through(s):
    sl = geometry.slabs(s)
    for o in s["openings"]:
        u, n, _ = spec.frame_of(o["_wall"])
        m = o["at"] + o["w"] / 2
        p = Point(o["_wall"]["from"][0] + u[0] * m, o["_wall"]["from"][1] + u[1] * m)
        assert not geometry.at_height(sl, o["sill"] + o["h"] / 2).contains(p), o["id"]
        if o["sill"] + o["h"] < s["H"] - .01:
            assert geometry.at_height(sl, o["sill"] + o["h"] + .02).contains(p), f"{o['id']} の上に壁がない"


def test_open_doors_do_not_hit_walls_or_fixtures(s):
    """扉を全開にしたとき、壁・設備・家具に食い込まない。"""
    solid = geometry.at_height(geometry.slabs(s), 1.0)
    for d in geometry.doors(s):
        if d["locked"]:
            continue
        for lf in d["leaves"]:
            (px, py), (vx, vy) = lf["pivot"], lf["vec"]
            if lf["type"] == "slide":
                continue
            for k in range(1, 21):
                a = lf["angle"] * k / 20
                c, q = math.cos(a), math.sin(a)
                x = lambda t: (px + (vx * c - vy * q) * t, py + (vx * q + vy * c) * t)
                leaf = LineString([x(.12), x(1)]).buffer(.015, cap_style="flat")
                assert leaf.intersection(solid).area < 2e-4, f"{d['name']} が壁に当たる({k * 5}%)"
                for g, h in parts.footprints(s):
                    assert leaf.intersection(g).area < 1e-4, f"{d['name']} が設備に当たる({k * 5}%)"


def test_fixtures_do_not_penetrate_walls(s):
    solid = geometry.at_height(geometry.slabs(s), .5)
    for f, (g, _) in zip([f for f in s["fixtures"] if parts.PARTS[f["type"]]["collide"]], parts.footprints(s)):
        assert g.intersection(solid).area < .002, f["type"]
