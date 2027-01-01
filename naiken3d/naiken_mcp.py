"""Claude Code / Codex から物件制作を操作するための小さなMCPサーバー（外部送信なし・手元だけで動く）。

  claude mcp add naiken3d -- <python> /絶対パス/naiken3d/naiken_mcp.py
"""
import json, os, re, subprocess, sys
from pathlib import Path
from mcp.server.mcpserver import MCPServer

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from naiken import parts, spec as specmod   # noqa: E402

mcp = MCPServer("naiken3d")
JOBS: dict[str, subprocess.Popen] = {}


def find(pid: str) -> Path:
    if not re.fullmatch(r"[a-z0-9_]+", pid):
        raise ValueError("物件IDは半角の英小文字・数字・_ だけです")
    for p in (ROOT / "specs" / f"{pid}.json", ROOT / "specs/private" / f"{pid}.json"):
        if p.exists():
            return p
    raise ValueError(f"{pid} の寸法データがありません")


def run(cmd, timeout=240, **env):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONPATH": str(ROOT), **env})
    return {"ok": r.returncode == 0, "log": (r.stdout + r.stderr)[-3000:]}


@mcp.tool()
def list_properties() -> list[str]:
    """登録済みの物件ID。"""
    return sorted(p.stem for p in (ROOT / "specs").rglob("*.json"))


@mcp.tool()
def list_parts() -> dict:
    """使い回せる設備・家具と標準寸法(mm: 幅,奥行,高さ)。"""
    return {k: [round(v * 1000) for v in p["size"]] for k, p in parts.PARTS.items()}


@mcp.tool()
def check_property(property_id: str) -> dict:
    """寸法データを検査し、縮尺・帖数のずれ・数値の根拠の内訳を返す。"""
    try:
        s = specmod.load(find(property_id))
    except specmod.SpecError as e:
        return {"ok": False, "errors": str(e).split("\n")}
    return {"ok": True, "status": s["status"], "scale": s.get("scale_result"), "jo": specmod.jo_report(s), "provenance": specmod.provenance(s)}


@mcp.tool()
def build_property(property_id: str, quality: str = "preview") -> dict:
    """Blenderで3Dを作り光を焼き付ける。quality: shape(形だけ・数秒) / preview(約1分) / final(十数分)。裏で動くので build_status で確認する。"""
    q = {"shape": ["--no-bake"], "preview": ["--samples", "24", "--size", "1024"], "final": ["--samples", "64", "--size", "2048"]}[quality]
    if property_id in JOBS and JOBS[property_id].poll() is None:
        return {"ok": False, "log": "すでに作成中です"}
    path = find(property_id)
    (ROOT / "build").mkdir(exist_ok=True)
    with open(ROOT / "build" / f"{property_id}.log", "w") as log:
        JOBS[property_id] = subprocess.Popen([sys.executable, "-m", "naiken.build", str(path), *q], cwd=ROOT, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
    return {"ok": True, "log": "開始しました"}


@mcp.tool()
def build_status(property_id: str) -> dict:
    """作成の進み具合。"""
    find(property_id)
    if property_id not in JOBS:
        return {"state": "not_started"}
    c = JOBS[property_id].poll()
    tail = (ROOT / "build" / f"{property_id}.log").read_text(errors="replace")[-600:]
    return {"state": "running" if c is None else "done" if c == 0 else "failed", "log": tail}


@mcp.tool()
def make_site(property_id: str, url: str | None = None) -> dict:
    """Web公開用の一式と1ファイル版を手元に作る（公開はしない）。url を渡すとQRコードも作る。"""
    find(property_id)
    return run([sys.executable, "-m", "naiken.site", property_id, *(["--url", url] if url else [])])


@mcp.tool()
def audit_property(property_id: str) -> dict:
    """出来上がった3Dの寸法と、歩行・当たり判定・カメラ・扉を自動検査する。"""
    env = {"NAIKEN_BUILD": str(ROOT / "build" / property_id), "NAIKEN_SPEC": str(find(property_id))}
    if not (ROOT / "build" / property_id / "manifest.json").exists():
        return {"ok": False, "log": "先に build_property を実行してください"}
    a = run([sys.executable, "-m", "pytest", "-q", "tests/test_model.py", "tests/test_spec.py"], **env)
    b = run(["node", "--test", "tests/physics.test.mjs"], **env)
    return {"ok": a["ok"] and b["ok"], "model": a["log"][-900:], "walk": [l for l in b["log"].split("\n") if re.match(r"(not )?ok \d", l)]}


if __name__ == "__main__":
    mcp.run()
