"""
prediction_tracker の採点（終値どうし）の検証（ネット不要・合成データ）

  python -m tests.test_prediction_scoring
  （pytest があれば pytest tests/ でも動く）
"""
from datetime import datetime

from src import prediction_tracker as pt
from src.utils import JST

# 11/20(金) → 11/23(月・祝日で休場) → 11/24(火)
CLOSES = {
    "2026-11-18": 100.0,
    "2026-11-19": 102.0,
    "2026-11-20": 101.0,
    "2026-11-24": 104.03,
    "2026-11-25": 104.10,
}


def test_score_uses_previous_close_to_target_close():
    r = pt._score_one({"date": "2026-11-19", "direction": "bull"}, CLOSES)
    assert r["base_date"] == "2026-11-18" and r["verified_against"] == "2026-11-19"
    assert r["actual_move"] == 2.0 and r["actual_dir"] == "bull" and r["correct"] is True


def test_holiday_prediction_targets_next_session():
    # 休場日の予測は次の営業日を当てたものとして、その前営業日の終値から測る
    r = pt._score_one({"date": "2026-11-23", "direction": "bear"}, CLOSES)
    assert r["base_date"] == "2026-11-20" and r["verified_against"] == "2026-11-24"
    assert r["actual_dir"] == "bull" and r["correct"] is False


def test_flat_band_is_neutral():
    r = pt._score_one({"date": "2026-11-25", "direction": "neutral"}, CLOSES)
    assert r["actual_dir"] == "neutral" and r["correct"] is True


def test_no_answer_yet_returns_none():
    assert pt._score_one({"date": "2026-11-26", "direction": "bull"}, CLOSES) is None
    # 起点の終値が無い場合も採点しない
    assert pt._score_one({"date": "2026-11-18", "direction": "bull"}, CLOSES) is None


def test_late_flag_from_recorded_at():
    early = pt._score_one({"date": "2026-11-24", "direction": "bull",
                           "recorded_at": "2026-11-24T07:23+09:00"}, CLOSES)
    late = pt._score_one({"date": "2026-11-24", "direction": "bull",
                          "recorded_at": "2026-11-24T12:10+09:00"}, CLOSES)
    old = pt._score_one({"date": "2026-11-24", "direction": "bull"}, CLOSES)
    assert early["late"] is False and late["late"] is True and old["late"] is None


def test_today_is_used_only_after_close():
    closes = {"2026-12-02": 100.0, "2026-12-03": 100.0}
    before = pt._final_closes(closes, datetime(2026, 12, 3, 7, 30, tzinfo=JST))
    after = pt._final_closes(closes, datetime(2026, 12, 3, 16, 5, tzinfo=JST))
    assert "2026-12-03" not in before and "2026-12-03" in after


def test_rescore_keeps_legacy_and_is_idempotent():
    data = {"predictions": [
        {"date": "2026-11-19", "direction": "bear", "verified": True, "correct": True,
         "actual_move": -0.5, "actual_dir": "bear", "verified_by": "backfill",
         "verified_against": "2026-11-20"},
        {"date": "2026-11-24", "direction": "bull", "verified": False, "correct": None},
    ]}
    assert pt._rescore(data, CLOSES) == 2
    a, b = data["predictions"]
    assert a["legacy"]["correct"] is True and a["legacy"]["verified_by"] == "backfill"
    assert "verified_by" not in a and a["correct"] is False and a["scoring"] == pt.SCORING
    assert b["verified"] is True and "legacy" not in b
    # 2回目は何もしない
    assert pt._rescore(data, CLOSES) == 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
