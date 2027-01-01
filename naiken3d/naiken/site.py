"""build/<id> → dist/<id>/ (Web公開用の一式) と dist/<id>.html (1ファイル版)。

  python -m naiken.site testfield_1ldk [--url https://…]   --url を付けるとQRコードも作る
"""
import argparse, base64, json, mimetypes, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
mimetypes.add_type("image/webp", ".webp")


def make(pid, url=None):
    src, dst = ROOT / "build" / pid, ROOT / "dist" / pid
    shutil.rmtree(dst, ignore_errors=True)
    (dst / "tex").mkdir(parents=True)
    man = json.loads((src / "manifest.json").read_text())
    lib = json.loads((src / "materials.json").read_text())
    names = ["manifest.json", "materials.json", "model.glb"] + [l["file"] for l in man["lightmaps"].values()]
    if man.get("photo"):
        (dst / "pano").mkdir()
        names += [man["photo"]["sky"]] + [p["file"] for p in man["photo"]["panos"]]
    raw = (src / "model.glb").read_bytes()
    gl = json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])
    used = {m["name"].split("|")[0] for m in gl["materials"]}          # この物件で使う画像だけ入れる
    names += sorted({f"tex/{lib[m][k]}.webp" for m in used for k in ("tex", "normal") if lib[m].get(k)})
    for n in names:
        shutil.copy(src / n, dst / n)
    esb = ROOT / "node_modules/esbuild/bin/esbuild"
    subprocess.run([str(esb), str(ROOT / "viewer/app.js"), "--bundle", "--minify", "--format=esm", "--target=safari16",
                    f"--outfile={dst / 'app.js'}", "--log-level=error"], check=True)
    html = (ROOT / "viewer/index.html").read_text()
    note = f'<meta name="claude:search" content="{man["title"]}。ブラウザで室内を歩ける3D内覧。本人の目線と立体間取りを切り替え、扉を開閉できる。">'
    html = html.replace("<!--SEARCH-->", note).replace("<title>3D内覧</title>", f"<title>{man['title']}</title>")
    (dst / "index.html").write_text(html.replace("<!--APP-->", '<script type="module" src="app.js"></script>'))
    data = {n: f"data:{mimetypes.guess_type(n)[0] or 'application/octet-stream'};base64,"
               + base64.b64encode((dst / n).read_bytes()).decode() for n in names}
    js = (dst / "app.js").read_text().replace("</script", "<\\/script")
    one = ROOT / "dist" / f"{pid}.html"
    one.write_text(html.replace("<!--APP-->", f"<script>window.NAIKEN_ASSETS={json.dumps(data)}</script>\n<script type=\"module\">{js}</script>"))
    if url:
        import segno
        segno.make(url, error="m").save(str(dst / "qr.png"), scale=12, border=4)
    size = sum(p.stat().st_size for p in dst.rglob("*") if p.is_file())
    print(f"dist/{pid}/ {size / 1e6:.2f}MB, dist/{pid}.html {one.stat().st_size / 1e6:.2f}MB")
    return dst


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("id")
    a.add_argument("--url")
    v = a.parse_args()
    make(v.id, v.url)
