// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: deep-blue; icon-glyph: calendar-alt;
//
// 📅 今週の経済スケジュール — iPhone ウィジェット（Scriptable 用）
//
// データ: econ-week/week.json（リポジトリの main。毎週更新される確定版）
//   ・この画面は「読むだけ」。予定の中身を書き換えたり推測で足したりしない
//   ・通信できない日は前回取得した分を出し、その旨を必ず表示する
//   ・週が古いまま（更新が止まった）なら、そう表示する。古い予定を今週のものと読ませない
//
// 置ける大きさ:
//   小 … 次の大きな予定＋今日の件数
//   中 … 月〜日の7日帯（★の数を色の点で）＋次の予定2つ
//   大 … 7日帯＋今日以降の予定一覧（日付ごと）
//   ロック画面（長方形・1行） … 次の★★★の予定
//
// ウィジェットの「Parameter」に all と書くと ★1 の予定も出す（既定は ★★ 以上）。

const DATA_URL =
  "https://raw.githubusercontent.com/youn24/market-ai-secretary/main/econ-week/week.json";
const OPEN_URL = "https://youn24.github.io/market-ai-secretary/";
const CACHE_NAME = "econ_week_cache.json";
const JST = 9 * 3600 * 1000;
const WD = ["日", "月", "火", "水", "木", "金", "土"];

// ── 色（ライト／ダーク両対応） ─────────────────────────
const C = {
  bg: Color.dynamic(new Color("#ffffff"), new Color("#15171c")),
  text: Color.dynamic(new Color("#1b1d22"), new Color("#f2f3f5")),
  sub: Color.dynamic(new Color("#6b7079"), new Color("#9aa0aa")),
  faint: Color.dynamic(new Color("#e9ebef"), new Color("#262a31")),
  today: Color.dynamic(new Color("#e8f0ff"), new Color("#1f2f4d")),
  accent: Color.dynamic(new Color("#2563eb"), new Color("#6ea0ff")),
  s3: Color.dynamic(new Color("#dc2626"), new Color("#ff6b6b")), // ★★★
  s2: Color.dynamic(new Color("#d97706"), new Color("#f5b14a")), // ★★
  s1: Color.dynamic(new Color("#9ca3af"), new Color("#5f6672")), // ★
  warn: Color.dynamic(new Color("#b45309"), new Color("#fbbf24")),
};
const starColor = (n) => (n >= 3 ? C.s3 : n === 2 ? C.s2 : C.s1);

// ── 日付（端末の時刻設定に左右されないよう、日本時間で計算する） ──
function jst(d) {
  const t = new Date(d.getTime() + JST);
  return {
    ymd: t.toISOString().slice(0, 10),
    hm: t.toISOString().slice(11, 16),
    wd: t.getUTCDay(),
  };
}
function addDays(ymd, n) {
  const t = new Date(ymd + "T00:00:00Z");
  t.setUTCDate(t.getUTCDate() + n);
  return t.toISOString().slice(0, 10);
}
function wdOf(ymd) {
  return new Date(ymd + "T00:00:00Z").getUTCDay();
}
function md(ymd) {
  return `${+ymd.slice(5, 7)}/${+ymd.slice(8, 10)}`;
}

// 時刻の書かれていない予定（終日・未確認・引け後・寄り前）の並び順と「終わった」判定
const SPECIAL_TIME = { 終日: "00:00", 寄り前: "08:00", 引け後: "23:58", 未確認: "23:59" };
function isClock(t) {
  return /^\d{1,2}:\d{2}$/.test(t || "");
}
function sortKey(e) {
  const t = isClock(e.time) ? e.time.padStart(5, "0") : SPECIAL_TIME[e.time] || "23:59";
  return `${e.date} ${t}`;
}
// 予定が「もう過ぎた」か。時刻のある予定は開始から1時間、時刻の無い予定はその日が終わるまで残す
function isPast(e, now) {
  if (isClock(e.time)) {
    const at = new Date(`${e.date}T${e.time.padStart(5, "0")}:00+09:00`);
    return now.getTime() > at.getTime() + 3600 * 1000;
  }
  return jst(now).ymd > e.date;
}
function timeLabel(e) {
  return isClock(e.time) ? e.time.replace(/^0(\d):/, "$1:") : e.time || "";
}
// 「今日 22:30」「明日 0:00」「金 22:30」
function whenLabel(e, now) {
  const today = jst(now).ymd;
  const day =
    e.date === today ? "今日" : e.date === addDays(today, 1) ? "明日" : WD[wdOf(e.date)];
  return `${day} ${timeLabel(e)}`;
}

// ── データ取得（失敗したら前回分） ───────────────────────
async function loadData() {
  const fm = FileManager.local();
  const path = fm.joinPath(fm.documentsDirectory(), CACHE_NAME);
  try {
    const req = new Request(DATA_URL);
    req.timeoutInterval = 15;
    const data = await req.loadJSON();
    if (!data || !Array.isArray(data.events)) throw new Error("形式が違う");
    fm.writeString(path, JSON.stringify(data));
    return { data, offline: false };
  } catch (err) {
    if (fm.fileExists(path)) {
      return { data: JSON.parse(fm.readString(path)), offline: true };
    }
    return { data: null, offline: true, error: String(err) };
  }
}

// ── 部品 ────────────────────────────────────────────
function txt(stack, s, size, color, bold = false) {
  const t = stack.addText(String(s));
  t.font = bold ? Font.boldSystemFont(size) : Font.systemFont(size);
  t.textColor = color;
  t.lineLimit = 1;
  t.minimumScaleFactor = 0.7;
  return t;
}
function stars(n) {
  return "★".repeat(Math.max(1, Math.min(3, n || 1)));
}

function header(w, data, now, small) {
  const h = w.addStack();
  h.centerAlignContent();
  txt(h, small ? "📅 今週の経済" : "📅 今週の経済スケジュール", small ? 12 : 13, C.text, true);
  h.addSpacer();
  if (!small && data) txt(h, data.weekLabel || data.week_label || "", 10, C.sub);
}

// 注意書き（古い週・通信失敗）。黙って古いものを出さない
function notices(w, data, offline, now) {
  const lines = [];
  const start = data.weekStart || data.week_start;
  if (start && jst(now).ymd > addDays(start, 6)) {
    lines.push(`⚠️ 今週分が未更新（${md(start)}の週を表示中）`);
  }
  if (offline) lines.push("⚠️ 通信できず前回の取得分を表示");
  for (const s of lines) {
    w.addSpacer(2);
    txt(w, s, 9, C.warn, true);
  }
}

// 月〜日の7日帯。各日に★★★と★★の件数を色の点で出す
function weekStrip(w, events, data, now, compact) {
  const start = data.weekStart || data.week_start;
  const today = jst(now).ymd;
  const row = w.addStack();
  row.spacing = 4;
  for (let i = 0; i < 7; i++) {
    const day = addDays(start, i);
    const evs = events.filter((e) => e.date === day);
    const n3 = evs.filter((e) => e.importance >= 3).length;
    const n2 = evs.filter((e) => e.importance === 2).length;
    const past = day < today;

    const col = row.addStack();
    col.layoutVertically();
    col.centerAlignContent();
    col.setPadding(4, 2, 4, 2);
    col.cornerRadius = 8;
    col.size = new Size(0, compact ? 50 : 56);
    if (day === today) {
      col.backgroundColor = C.today;
      col.borderColor = C.accent;
      col.borderWidth = 1;
    } else {
      col.backgroundColor = C.faint;
    }
    const wd = wdOf(day);
    const wdColor = wd === 0 ? C.s3 : wd === 6 ? C.accent : C.sub;
    centered(col, WD[wd], 10, past ? C.s1 : wdColor, true);
    centered(col, String(+day.slice(8, 10)), compact ? 13 : 15, past ? C.s1 : C.text, true);
    const dl = col.addStack();
    dl.addSpacer();
    if (n3 || n2) {
      const a = Math.min(n3, 3);
      if (a) txt(dl, "●".repeat(a), 7, past ? C.s1 : C.s3);
      const b = Math.min(n2, 3 - a);
      if (b) txt(dl, "●".repeat(b), 7, past ? C.s1 : C.s2);
    } else {
      txt(dl, "·", 7, C.s1);
    }
    dl.addSpacer();
  }
}
function centered(stack, s, size, color, bold) {
  const r = stack.addStack();
  r.addSpacer();
  txt(r, s, size, color, bold);
  r.addSpacer();
}

// 予定1行: 時刻 ｜ 国旗 名前 ｜ ★
function eventRow(w, e, now, showDay) {
  const r = w.addStack();
  r.centerAlignContent();
  r.spacing = 5;
  const tl = r.addStack();
  tl.size = new Size(showDay ? 62 : 40, 0);
  txt(tl, showDay ? whenLabel(e, now) : timeLabel(e), 10, C.sub);
  tl.addSpacer();
  txt(r, `${e.flag || ""} ${e.shortTitle || e.title}`, 12, C.text, e.importance >= 3);
  r.addSpacer();
  txt(r, stars(e.importance), 9, starColor(e.importance));
}

// ── 組み立て ─────────────────────────────────────────
function upcoming(events, now, minImp) {
  return events
    .filter((e) => (e.importance || 1) >= minImp && !isPast(e, now))
    .sort((a, b) => sortKey(a).localeCompare(sortKey(b)));
}
function nextBig(events, now) {
  return upcoming(events, now, 3)[0] || upcoming(events, now, 2)[0] || null;
}

function buildSmall(w, data, events, now, offline) {
  header(w, data, now, true);
  notices(w, data, offline, now);
  w.addSpacer(6);
  const nx = nextBig(events, now);
  if (nx) {
    txt(w, "次の注目", 9, C.sub);
    const t = w.addText(`${nx.flag || ""} ${nx.shortTitle || nx.title}`);
    t.font = Font.boldSystemFont(16);
    t.textColor = starColor(nx.importance);
    t.lineLimit = 2;
    t.minimumScaleFactor = 0.6;
    txt(w, whenLabel(nx, now), 12, C.text, true);
  } else {
    txt(w, "今週の大きな予定は終了", 12, C.sub);
  }
  w.addSpacer();
  const today = jst(now).ymd;
  const td = events.filter((e) => e.date === today);
  const n3 = td.filter((e) => e.importance >= 3).length;
  const n2 = td.filter((e) => e.importance === 2).length;
  txt(w, `今日 ★★★${n3}　★★${n2}　全${td.length}件`, 9, C.sub);
}

function buildMedium(w, data, events, now, offline, minImp) {
  header(w, data, now, false);
  notices(w, data, offline, now);
  w.addSpacer(5);
  weekStrip(w, events, data, now, true);
  w.addSpacer(6);
  const list = upcoming(events, now, Math.max(minImp, 2)).slice(0, 2);
  if (!list.length) txt(w, "今週の ★★ 以上の予定は終了しました", 11, C.sub);
  for (const e of list) {
    eventRow(w, e, now, true);
    w.addSpacer(2);
  }
  w.addSpacer();
}

function buildLarge(w, data, events, now, offline, minImp) {
  header(w, data, now, false);
  notices(w, data, offline, now);
  w.addSpacer(6);
  weekStrip(w, events, data, now, false);
  w.addSpacer(8);

  const MAX_LINES = 14; // 大サイズに収まる行数（日付見出しも1行と数える）
  let used = 0;
  const list = upcoming(events, now, minImp);
  let lastDay = null;
  let shown = 0;
  for (const e of list) {
    const needs = e.date !== lastDay ? 2 : 1;
    if (used + needs > MAX_LINES) break;
    if (e.date !== lastDay) {
      const today = jst(now).ymd;
      const label =
        e.date === today ? "今日" : e.date === addDays(today, 1) ? "明日" : "";
      w.addSpacer(lastDay ? 4 : 0);
      txt(w, `${md(e.date)}（${WD[wdOf(e.date)]}）${label ? " " + label : ""}`, 10, C.accent, true);
      lastDay = e.date;
      used++;
    }
    eventRow(w, e, now, false);
    used++;
    shown++;
  }
  if (!list.length) txt(w, "今週の予定はすべて終了しました", 12, C.sub);
  const rest = list.length - shown;
  w.addSpacer();
  const f = w.addStack();
  if (rest > 0) txt(f, `ほか ${rest} 件`, 9, C.sub);
  f.addSpacer();
  txt(f, `更新 ${String(data.checkedAt || data.checked_at || "").replace(" JST", "")}`, 9, C.sub);
}

function buildAccessory(w, data, events, now, family) {
  const nx = nextBig(events, now);
  if (family === "accessoryInline") {
    w.addText(nx ? `📅 ${nx.shortTitle} ${whenLabel(nx, now)}` : "📅 今週の注目予定は終了");
    return;
  }
  txt(w, "📅 次の注目", 11, Color.white(), true);
  if (nx) {
    txt(w, `${nx.flag || ""} ${nx.shortTitle}`, 14, Color.white(), true);
    txt(w, `${whenLabel(nx, now)}  ${stars(nx.importance)}`, 11, Color.white());
  } else {
    txt(w, "今週は終了", 13, Color.white());
  }
}

async function createWidget(family, param) {
  const now = new Date();
  const w = new ListWidget();
  w.url = OPEN_URL;
  w.backgroundColor = C.bg;
  w.setPadding(12, 12, 10, 12);
  // 30分ごとに描き直してもらう（実際の間隔は iOS が決める）
  w.refreshAfterDate = new Date(now.getTime() + 30 * 60 * 1000);

  const { data, offline, error } = await loadData();
  if (!data) {
    txt(w, "📅 今週の経済", 13, C.text, true);
    w.addSpacer(4);
    const t = w.addText("予定を取得できませんでした。通信を確認してください。");
    t.font = Font.systemFont(11);
    t.textColor = C.warn;
    return w;
  }
  const minImp = String(param || "").trim().toLowerCase() === "all" ? 1 : 2;
  const events = (data.events || []).filter((e) => e && e.date);

  if (family === "small") buildSmall(w, data, events, now, offline);
  else if (family === "medium") buildMedium(w, data, events, now, offline, minImp);
  else if (family && family.startsWith("accessory")) buildAccessory(w, data, events, now, family);
  else buildLarge(w, data, events, now, offline, minImp); // large / extraLarge / アプリ内
  return w;
}

// ── 実行 ─────────────────────────────────────────────
const family = config.runsInWidget ? config.widgetFamily : (args.queryParameters && args.queryParameters.size) || "large";
const widget = await createWidget(family, args.widgetParameter);
if (config.runsInWidget) {
  Script.setWidget(widget);
} else if (family === "small") {
  await widget.presentSmall();
} else if (family === "medium") {
  await widget.presentMedium();
} else {
  await widget.presentLarge();
}
Script.complete();
