# naiken3d — 寸法データから「歩ける3D内覧」を作る仕組み

寸法を書いたJSONを1つ用意すると、部屋の形・建具・設備・光・当たり判定・Webページまで自動で作ります。
市場AI秘書とは無関係の独立したフォルダです（`naiken3d/` の外は何も変えません）。

## しくみ

```
間取り図・写真・実測値
      │  人またはAIが読み取り、値ごとに根拠を付ける（実測 / 図面 / 写真 / 仮）
      ▼
specs/<物件>.json ──► naiken/spec.py      検査（重なり・はみ出し・帖数の照合・縮尺の逆算）
      ▼
naiken/geometry.py + parts.py             壁・床・建具・設備の形、当たり判定の線
      ▼
naiken/build.py（Blender = bpy）          Cyclesで光を計算し、画像に焼き付ける
      ▼
build/<物件>/ model.glb・光の画像・manifest.json
      ▼
naiken/photo.py（任意）                   撮影点ごとに360°画像を計算。ビューアが3Dの形へ投影する
        │
        ▼
naiken/site.py ──► dist/<物件>/（Web公開用）・dist/<物件>.html（1ファイル版）・QR
      ├─ viewer/core/physics.js   移動・当たり判定・扉・カメラ（描画と分離）
      └─ viewer/app.js            three.jsでの描画と操作
tools/export.cjs  静止画・立体間取り・動画     naiken_mcp.py  AIからの操作窓口     tests/  自動検査
```

## 使い方（Windows 11）

Python 3.13、Node.js 22、ffmpeg を入れてから、PowerShellで:

```powershell
cd naiken3d
py -3.13 -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
npm install
npm install --no-save playwright; npx playwright install chromium   # 試験・画像・動画を作るときだけ

python -m naiken.build specs/testfield_1ldk.json --samples 24 --size 1024   # 下見
python -m naiken.build specs/testfield_1ldk.json --samples 64 --size 2048   # 仕上げ
python -m naiken.photo specs/testfield_1ldk.json                            # 写真品質の360°画像（specに panos がある物件だけ。CPUで1点4〜6分）
python -m naiken.site testfield_1ldk --url https://公開先のURL/              # Web一式とQR
node tools/export.cjs testfield_1ldk                                        # 画像と動画
```

この手順は Linux で確認したもので、Windows では未確認です。計算はCPUで行います（RTX 3070 Ti を使う設定は未実装）。
明るさだけ直すときは `--encode-only`（焼き直さないので数秒）。

## 検査

| コマンド | 見るもの |
|---|---|
| `python -m pytest -q` | 寸法データの誤り、出来上がった3Dの内法・天井高の実測（許容2mm）、扉と家具の干渉、MCP |
| `npm test` | 壁抜け、角への突進、全室への到達、扉の挟み込み、カメラのめり込み |
| `node tests/e2e.cjs` | 実ブラウザでのPC・iPhone 15の画面とタッチの模擬、1ファイル版の単独動作 |

別の物件を検査するときは環境変数 `NAIKEN_SPEC`・`NAIKEN_BUILD`・`NAIKEN_ID` で切り替えます。
ブラウザ試験はChromiumです。**iPhoneのSafari実機の代わりにはなりません。** 納品前に必ず実機で見てください。

## AIから操作する（MCP）

- この仕組みの操作: `claude mcp add naiken3d -- <venvのpython> <絶対パス>/naiken3d/naiken_mcp.py`
  （検査・作成・進み具合・Web一式・監査。通信も公開もしません）
- Blenderの画面を直接いじる: Blender公式の [MCP Server](https://www.blender.org/lab/mcp-server/)（Blender 5.1以降）。
  部品の試作や見た目の調整に使い、決まった形は `parts.py` に書き戻します。MCPで手直しした.blendを正本にすると再現できなくなるためです。

## 寸法データの書き方

`specs/testfield_1ldk.json` を写して直します。単位はmm、左上が原点、xが右、yが下。

| 項目 | 内容 |
|---|---|
| `rooms` | 壁芯の多角形、天井高、床・壁・天井の材質、広告の帖数 |
| `walls` | 壁芯の始点と終点、厚さ。腰壁は `h` |
| `openings` | 壁の始点からの位置 `at`、幅、高さ、下端 `sill`、種類（swing 開き戸 / double 両開き / slide2 引違い / slide1 片引き / window2 窓 / open 開口）、吊元、開く側 |
| `fixtures` | 部品名、背面中央の位置、向き、寸法 |
| `src` | その値の根拠: `measured` 実測・寸法入り図面 / `plan` 間取り図 / `photo` 写真 / `assumed` 仮 |
| `status` | `FICTIONAL` 架空 / `PROVISIONAL` 仮モデル / `VERIFIED` 実測照合済み。画面に常に出ます |

寸法のない間取り図は `scale.calibrate_with` に帖数の分かる部屋を指定すると縮尺を逆算します。
広告の1帖は「壁芯で1.62㎡**以上**」の決まりなので、逆算した縮尺は下限寄りの推定です。実測の代わりにはなりません。

## 受け取る資料（これが揃えば実測照合済みにできます）

1. 寸法入りの平面図。無ければ各室の内法2辺・対角1本・天井高をレーザー距離計で（1LDKで約60か所）
2. 扉と窓: 幅・高さ・床からの高さ・壁の端からの距離・開く向き
3. 設備: 幅・奥行・高さ、または型番
4. 写真: 各室の四隅から1枚ずつ＋各壁の正面＋建具と設備の正面。1LDKで50〜70枚。水平・広角0.5倍は避け1倍・定規かA4用紙を1枚写し込む
5. 床・壁・扉の品番か、真上からの接写と色見本
6. 方位、窓の外の写真
7. 図面と写真を使ってよいという書面の許可

`specs/private/` は公開リポジトリに入りません。許可の取れていない実在物件はここに置いてください。

### 写真品質の表示について

`specs` の `panos`（撮影点）がある物件は、Cyclesで計算した360°画像を3Dの形に投影して表示します。本物の写真ではなく計算画像です。撮影点から見えない隙間は、焼き付けた光の粗い表示になります。GPUには同時に3枚だけ載せます。光や材質、窓を変えたら全点を計算し直してください（一部だけだと部屋の中に明るさの段差が出ます）。360°画像を作ったら `naiken.site` → `node tools/match.cjs <物件id>` → `naiken.site` の順で、隙間の明るさを写真側に合わせます。`naiken.build` をやり直したときは `naiken.photo --develop-only` も実行します。人形（三人称）は `"avatar": true` の物件だけで使えます。

## いまの限界

- 物件写真は質感に使っていません（材質は計算で作った汎用のもの）
- 光は昼の1条件だけ。扉を開けても光は変わりません。鏡に人は映りません
- 階段・斜め天井・曲面の壁・出窓・折れ戸は未対応
- 部品は一般的な寸法の汎用形状で、特定メーカーの製品の再現ではありません
- 画像のKTX2圧縮と段階表示（LOD）は未実装。今の規模では不要と判断し、上限を超えたら入れます
