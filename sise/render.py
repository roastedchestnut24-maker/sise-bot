"""보고서 HTML(웹 리포트)과 카톡용 카드 이미지(800x800 PNG)를 만듭니다.

색과 글꼴은 BASE_CSS 한 곳에 모아 두었습니다. 속보(flash.py)도 같은 것을 씁니다.
웹 화면은 휴대폰 어두운 화면 설정을 따르고, 카드 PNG 는 늘 밝은 색으로 그립니다.
"""
import html
import zlib
from datetime import datetime
from pathlib import Path

from .config import SITE_URL, CATS
from .analyze import josa

DOCS = Path(__file__).resolve().parent.parent / "docs"
# 카드 PNG(밝은 색 고정)에 쓰는 색. 웹 화면은 아래 CSS 변수(--up, --down)를 씁니다.
UP, DOWN, BRAND, INK, MUTED, PAPER = "#C62828", "#1E5BB8", "#2F6B3A", "#1B1A17", "#5E5A51", "#F3F1EA"
WEEK = "월화수목금토일"

FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap">'


def e(s):
    return html.escape(str(s))


def won(v):
    return f"{round(v / 100) * 100:,.0f}원"


def chg_text(c, space=True):
    if c is None:
        return "–"
    arrow = "▲" if c > 0 else ("▼" if c < 0 else "–")
    return f"{arrow}{' ' if space else ''}{abs(c):.1f}%"


def chg_color(c):
    """카드 PNG 용 색 (밝은 바탕 고정)."""
    if c is None or c == 0:
        return MUTED
    return UP if c > 0 else DOWN


def chg_cls(c):
    """웹 화면용: 오름 up / 내림 down / 보합 flat."""
    if c is None or c == 0:
        return "flat"
    return "up" if c > 0 else "down"


def chip(c, big=False):
    return f'<span class="chip {chg_cls(c)}{" big" if big else ""}">{chg_text(c)}</span>'


def date_label(ymd, short=False):
    d = datetime.strptime(ymd, "%Y-%m-%d")
    if short:
        return f"{d.month}.{d.day} {WEEK[d.weekday()]}"
    return f"{d.month}월 {d.day}일({WEEK[d.weekday()]})"


def spec(c):
    return f"{c['base']} · {c['unit_kg']:g}kg"


def spark_svg(c, small=False):
    pts = [p for _, p in c["spark"]]
    if len(pts) < 2:
        return "" if small else '<div class="nospark">기록이 쌓이면 7일 흐름이 보여요</div>'
    mn, mx = min(pts), max(pts)
    rng = (mx - mn) or 1
    n = len(pts)
    w, h = (64, 24) if small else (300, 56)
    xy = [(3 + i * ((w - 6) / (n - 1)), 3 + (1 - (p - mn) / rng) * (h - 6)) for i, p in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    lx, ly = xy[-1]
    label = f"{c['name']} 최근 {n}일 가격 흐름"
    dot = f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{2.5 if small else 3.5}" class="sdot"/>'
    return (f'<svg class="spark{" sm" if small else ""} {chg_cls(c["chg"])}" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}">'
            f'<polyline points="{line}" fill="none" stroke-width="{1.75 if small else 2}" stroke-linejoin="round" '
            f'stroke-linecap="round" vector-effect="non-scaling-stroke"/>{dot}</svg>')


# 보고서와 속보가 함께 쓰는 색·글꼴·기본 모양
BASE_CSS = """
:root{color-scheme:light;
 --bg:#F3F1EA;--surface:#FFFFFF;--sunk:#F3F1EA;--ink:#1B1A17;--muted:#5E5A51;--faint:#8A857A;--line:#E6E2D8;
 --brand:#2F6B3A;--brand-ink:#FFFFFF;--brand-soft:#E8F0E5;--brand-mid:#A9C3A3;
 --up:#C62828;--up-soft:#FCE9E8;--down:#1E5BB8;--down-soft:#E6EEF9;--flat-soft:#ECE9E1;
 --warn:#8A5300;--warn-soft:#FFF1D6;--warn-line:#F0D29A;
 --hero:#1F2A1F;--hero-ink:#F4F2EC;--hero-muted:#C7CCBF}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;
 --bg:#121311;--surface:#1C1D1A;--sunk:#252622;--ink:#F0EEE8;--muted:#AAA597;--faint:#7E7A70;--line:#2F302B;
 --brand:#86C291;--brand-ink:#10210F;--brand-soft:#1F2E21;--brand-mid:#3F6345;
 --up:#FF7B73;--up-soft:#3A1E1C;--down:#7FAAF2;--down-soft:#1A2639;--flat-soft:#2A2A26;
 --warn:#F2B95C;--warn-soft:#352915;--warn-line:#5A4520;
 --hero:#1A271B;--hero-ink:#F0EEE8;--hero-muted:#A9B3A4}}
:root[data-theme="dark"]{color-scheme:dark;
 --bg:#121311;--surface:#1C1D1A;--sunk:#252622;--ink:#F0EEE8;--muted:#AAA597;--faint:#7E7A70;--line:#2F302B;
 --brand:#86C291;--brand-ink:#10210F;--brand-soft:#1F2E21;--brand-mid:#3F6345;
 --up:#FF7B73;--up-soft:#3A1E1C;--down:#7FAAF2;--down-soft:#1A2639;--flat-soft:#2A2A26;
 --warn:#F2B95C;--warn-soft:#352915;--warn-line:#5A4520;
 --hero:#1A271B;--hero-ink:#F0EEE8;--hero-muted:#A9B3A4}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:'Noto Sans KR',-apple-system,'Apple SD Gothic Neo',sans-serif;
 font-size:17px;line-height:1.5;word-break:keep-all;overflow-wrap:anywhere}
a{color:var(--brand)}
h1,h2,h3{margin:0;letter-spacing:-.02em}
.num{font-variant-numeric:tabular-nums}
.muted{color:var(--muted)}
.chip{display:inline-flex;align-items:center;font-size:15px;font-weight:700;border-radius:999px;padding:2px 10px;white-space:nowrap;
 font-variant-numeric:tabular-nums}
.chip.big{font-size:17px;padding:3px 12px}
.chip.up{background:var(--up-soft);color:var(--up)}
.chip.down{background:var(--down-soft);color:var(--down)}
.chip.flat{background:var(--flat-soft);color:var(--muted)}
.t-up{color:var(--up)}.t-down{color:var(--down)}.t-flat{color:var(--muted)}
.badge{display:inline-block;font-size:14px;font-weight:700;border-radius:6px;padding:2px 7px;white-space:nowrap;vertical-align:middle}
.badge.warn{color:var(--warn);background:var(--warn-soft)}
.badge.thin{color:var(--muted);background:var(--flat-soft)}
.badge.mine{color:var(--brand-ink);background:var(--brand)}
.panel{background:var(--surface);border-radius:20px;padding:20px}
.rt{width:100%;border-collapse:collapse;font-size:15px;font-variant-numeric:tabular-nums}
.rt th,.rt td{padding:9px 4px;border-bottom:1px solid var(--line);text-align:left}
.rt th{font-size:14px;font-weight:500;color:var(--muted)}
.rt .r{text-align:right}
.sec-h{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin:0 4px 10px}
.sec-h h2{font-size:21px;font-weight:900}
.sec-h p{margin:0;font-size:14px;color:var(--muted)}
.spark{display:block;width:100%;max-width:340px;height:56px}
.spark.sm{width:64px;height:24px}
.spark polyline{stroke:var(--muted)}
.spark.up polyline{stroke:var(--up)}.spark.down polyline{stroke:var(--down)}
.spark .sdot{fill:var(--muted)}.spark.up .sdot{fill:var(--up)}.spark.down .sdot{fill:var(--down)}
.nospark{font-size:14px;color:var(--muted);padding:6px 0}
details>summary{cursor:pointer}
details>summary::-webkit-details-marker{display:none}
:focus-visible{outline:3px solid var(--brand);outline-offset:2px;border-radius:8px}
footer{font-size:14px;line-height:1.7;color:var(--muted);padding:8px 4px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""

CSS = BASE_CSS + """
.top{position:sticky;top:0;z-index:10;background:color-mix(in srgb,var(--bg) 88%,transparent);
 -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.top .in{max-width:880px;margin:0 auto;padding:0 16px;height:56px;display:flex;align-items:center;gap:14px}
.logo{display:flex;align-items:center;gap:8px;min-height:44px;min-width:44px;font-weight:900;font-size:16px;color:var(--ink);text-decoration:none;white-space:nowrap}
.logo i{width:26px;height:26px;border-radius:8px;background:var(--brand);display:grid;place-items:center;color:var(--brand-ink);font-style:normal;font-size:14px}
.top nav{margin-left:auto;display:flex;gap:2px;overflow-x:auto;scrollbar-width:none}
.top nav a{font-size:15px;font-weight:700;color:var(--muted);text-decoration:none;padding:0 10px;min-height:44px;display:flex;align-items:center;border-radius:999px;white-space:nowrap}
.top nav a:hover{background:var(--surface);color:var(--ink)}
.wrap{max-width:880px;margin:0 auto;padding:20px 16px 64px;display:flex;flex-direction:column;gap:28px}
section{scroll-margin-top:68px}
.hero{background:var(--hero);color:var(--hero-ink);border-radius:24px;padding:26px 24px 22px;display:flex;flex-direction:column;gap:14px}
.hero .eyebrow{font-size:14px;font-weight:700;color:var(--hero-muted)}
.hero h1{font-size:34px;font-weight:900;line-height:1.2}
.hero .lead{font-size:20px;font-weight:700;line-height:1.5;margin:0}
.hero .sub{font-size:14px;color:var(--hero-muted);margin:0}
.kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:4px}
.kpi{background:rgba(255,255,255,.07);border-radius:14px;padding:12px 14px}
.kpi span{display:block;font-size:14px;color:var(--hero-muted)}
.kpi b{display:block;font-size:28px;font-weight:900;line-height:1.2;font-variant-numeric:tabular-nums;white-space:nowrap;letter-spacing:-.02em}
.kpi .ku{color:#FF8F87}.kpi .kd{color:#8DB5F7}
.mine{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}
.mcard{background:var(--surface);border:2px solid var(--brand);border-radius:20px;padding:18px;display:flex;flex-direction:column;gap:10px}
.mcard .hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
.mcard .nm{font-size:22px;font-weight:900}
.mcard .sp{font-size:14px;color:var(--muted)}
.mcard .pr{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.mcard .pr b{font-size:32px;font-weight:900;line-height:1.1;font-variant-numeric:tabular-nums}
.mcard .stats{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.mcard .stat{background:var(--brand-soft);border-radius:12px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}
.mcard .stat span{font-size:14px;color:var(--muted)}
.mcard .stat b{font-size:19px;font-weight:900;font-variant-numeric:tabular-nums}
.mcard .stat em{font-style:normal;font-size:15px;font-weight:700;color:var(--brand)}
.mcard .stat em.c{font-size:14px;font-weight:400;color:var(--muted)}
.mcard .org{font-size:15px;line-height:1.55;display:flex;gap:8px;align-items:flex-start}
.mcard .org .pin{flex:none;font-size:14px;font-weight:700;color:var(--brand-ink);background:var(--brand);border-radius:6px;padding:2px 7px;margin-top:2px}
.mcard .opts{border-top:1px solid var(--line)}
.mcard .opts>summary{list-style:none;min-height:44px;display:flex;align-items:center;justify-content:space-between;font-size:14px;font-weight:700;color:var(--brand)}
.mcard .opts>summary::after{content:"▾";color:var(--muted)}
.mcard .opts[open]>summary::after{content:"▴"}
.mcard .opts div{display:flex;justify-content:space-between;font-size:15px;padding:3px 0;font-variant-numeric:tabular-nums}
.small{font-size:14px;color:var(--muted);margin:8px 4px 0}
.movers{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px 40px}
.movers h3{font-size:16px;font-weight:900;margin-bottom:8px}
.mv{display:grid;grid-template-columns:minmax(0,1fr) 92px 70px;align-items:center;gap:10px;padding:7px 0;border-top:1px solid var(--line)}
.mv:first-of-type{border-top:0}
.mv .nm{display:flex;flex-direction:column;line-height:1.3}
.mv .nm b{font-size:15px}
.mv .nm span{font-size:14px;color:var(--muted)}
.mv .bar{height:8px;border-radius:4px;background:var(--sunk);overflow:hidden}
.mv .bar i{display:block;height:100%;border-radius:4px}
.mv .pc{text-align:right;font-weight:700;font-size:15px;font-variant-numeric:tabular-nums}
.allrank{margin-top:12px;border-top:1px solid var(--line)}
.allrank>summary{list-style:none;min-height:44px;display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:700;color:var(--brand)}
.allrank[open]>summary{border-bottom:1px solid var(--line);margin-bottom:6px}
.rank{display:grid;grid-template-columns:96px minmax(0,1fr) 66px;align-items:center;gap:10px;min-height:34px;font-size:14px}
.rank .half{flex:1 1 0;display:flex;align-items:center;height:18px}
.rank .half.l{justify-content:flex-end;border-right:1px solid var(--faint)}
.rank .half i{display:block;height:12px}
.tools{padding:0 0 10px;display:flex;flex-direction:column;gap:8px}
.search{display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:0 14px;height:48px}
.search input{flex:1;min-width:0;border:0;background:transparent;font:inherit;font-size:16px;color:var(--ink);outline:none;height:100%}
.search svg{flex:none;color:var(--muted)}
.tabs{display:flex;flex-wrap:wrap;gap:8px}
.tabs button,.ghost{flex:none;min-height:44px;padding:0 16px;font-size:15px!important;border-radius:999px;font:inherit;font-size:14px;font-weight:700;cursor:pointer;
 border:1px solid var(--line);background:var(--surface);color:var(--ink)}
.tabs button[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.tabs .ghost{margin-left:auto;color:var(--muted)}
.list{background:var(--surface);border-radius:20px;overflow:hidden}
.item{border-top:1px solid var(--line);scroll-margin-top:68px}
.item:first-child{border-top:0}
.item>summary{list-style:none;display:grid;grid-template-columns:36px minmax(0,1fr) 64px auto;align-items:center;gap:12px;padding:12px 16px;min-height:64px}
.item>summary:hover{background:var(--sunk)}
.item .ic{width:36px;height:36px;border-radius:10px;background:var(--sunk);display:grid;place-items:center;overflow:hidden}
.item .ic img{width:28px;height:28px}
.item .nm{display:flex;flex-direction:column;min-width:0;line-height:1.3}
.item .nm b{font-size:16px;font-weight:900;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.item .nm span{font-size:14px;color:var(--muted)}
.item .pr{display:flex;flex-direction:column;align-items:flex-end;gap:3px;min-width:92px}
.item .pr b{font-size:17px;font-weight:900;font-variant-numeric:tabular-nums}
.item .pr .chip{font-size:14px;padding:1px 8px}
.item[open]>summary{background:var(--sunk)}
.body{padding:6px 16px 18px 64px;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px 24px}
.body h4{margin:0 0 6px;font-size:15px;font-weight:700;color:var(--muted)}
.body .k{font-size:15px;color:var(--muted);margin:2px 0 0}
.lrow{display:grid;grid-template-columns:58px minmax(0,1fr) 78px;align-items:center;gap:8px;font-size:14px;min-height:24px}
.lrow .track{height:8px;background:var(--sunk);border-radius:4px;overflow:hidden}
.lrow .track i{display:block;height:100%;border-radius:4px;background:var(--brand-mid)}
.lrow.base .track i{background:var(--brand)}
.lrow.base span:first-child{color:var(--brand);font-weight:700}
.lrow.flag span:first-child{color:var(--warn);font-weight:700}
.lrow span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.facts{display:flex;flex-direction:column;gap:8px;font-size:15px;line-height:1.5}
.facts b{font-size:14px}
.alert{grid-column:1/-1;background:var(--warn-soft);border:1px solid var(--warn-line);border-radius:12px;padding:12px 14px;font-size:14px;line-height:1.6}
.alert>b{color:var(--warn)}
.alert ul{margin:6px 0 0;padding-left:18px}
.empty{padding:24px 16px;text-align:center;color:var(--muted);font-size:15px;display:none}
.alist{display:flex;flex-direction:column}
.aitem{display:grid;grid-template-columns:88px minmax(0,1fr);gap:10px;font-size:14px;line-height:1.55;border-top:1px solid var(--line);padding:10px 0}
.aitem:first-child{border-top:0;padding-top:0}
.aitem a{font-weight:900;color:var(--ink);display:flex;align-items:flex-start;min-height:44px}
.kind{display:inline-block;font-size:13px;font-weight:700;border-radius:6px;padding:1px 6px;margin-right:6px;background:var(--warn-soft);color:var(--warn)}
.mrow{display:grid;grid-template-columns:72px minmax(0,1fr) 84px;align-items:center;gap:10px;font-size:15px;font-weight:700;min-height:34px}
.mrow .tr{height:22px;background:var(--sunk);border-radius:6px;overflow:hidden}
.mrow .tr i{display:block;height:100%;border-radius:6px;background:var(--brand-mid)}
.mrow:first-of-type .tr i{background:var(--brand)}
.mrow span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.callout{font-size:15px;background:var(--brand-soft);border-radius:12px;padding:12px 14px;margin-top:10px}
.how>summary{list-style:none;font-weight:700;font-size:15px;color:var(--brand);min-height:44px;display:flex;align-items:center}
.how>summary::after{content:"▾";margin-left:6px}
.how[open]>summary::after{content:"▴"}
.how div{font-size:15px;line-height:1.7}
.totop{position:fixed;right:16px;bottom:20px;width:48px;height:48px;border-radius:50%;border:0;background:var(--ink);color:var(--bg);font-size:20px;font-weight:900;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.18);opacity:0;pointer-events:none;transition:opacity .2s}
.totop.on{opacity:.92;pointer-events:auto}
.off{font-size:14px;color:var(--muted);margin:10px 4px 0}
@media (max-width:520px){
 .hero{padding:22px 18px 18px;border-radius:20px}.hero h1{font-size:28px}.hero .lead{font-size:18px}
 .kpis{gap:6px}.kpi{padding:10px 10px}.kpi b{font-size:22px}
 .item>summary{grid-template-columns:32px minmax(0,1fr) auto;gap:10px;padding:12px 14px}
 .item .ic{width:32px;height:32px}.item .ic img{width:24px;height:24px}
 .item .spark.sm{display:none}
 .body{padding:6px 14px 16px}
 .top .logo span{display:none}
 .mv{grid-template-columns:minmax(0,1fr) 64px 66px}
}
"""


def _pct(v):
    return "–" if v is None else (f"+{v:.0f}%" if v >= 0 else f"{v:.0f}%")


def facts_html(c):
    rows = []
    if c.get("vol_prev") is not None or c.get("vol_ly") is not None:
        rows.append(f'<div><b>반입량(전체 등급)</b><br><span class="muted">전 거래일 대비 {_pct(c.get("vol_prev"))} · 작년 같은 요일 대비 {_pct(c.get("vol_ly"))}</span></div>')

    def lst(title, items):
        if not items:
            return ""
        body = " · ".join(f'{e(n)} {won(p)}' for n, p, _ in items)
        return f'<div><b>{title}</b><br><span class="muted">{body}</span></div>'
    rows.append(lst("품종별", c.get("vars")))
    rows.append(lst("물량 많은 법인", c.get("corps")))
    rows.append(lst("물량 많은 산지", c.get("orgs")))
    body = "".join(x for x in rows if x)
    return f'<div class="facts"><h4>거래 구성</h4>{body}</div>' if body else ""


def mine_section(r):
    if not r.get("mine") and not r.get("mine_off"):
        return ""
    fee = r.get("fee") or 0
    cost = f"위탁수수료 {fee * 100:g}%" + (" · 운송비" if r.get("has_freight") else "")
    cards = []
    for m in r["mine"]:
        stats = ""
        if m["best"]:
            b = m["best"]
            stats = (f'<div class="stats"><div class="stat"><span>가장 비싼 시장</span><em>{e(b["market"])}</em><b>{won(b["price"])}</b></div>'
                     f'<div class="stat"><span>손에 쥐는 돈 (추정)</span><em class="c">{e(cost)} 뺀 값</em><b>{won(b["net"])}</b></div></div>')
        org = ""
        o = m.get("origin")
        if o:
            sign = "+" if o["prem"] >= 0 else ""
            where = ", ".join(f'{e(x)} {won(p * m["unit_kg"])}' for x, p, _ in o["markets"])
            org = (f'<div class="org"><span class="pin">{e(r.get("my_origin") or "내 산지")}산</span><div>전국 평균보다 '
                   f'<b class="t-{"up" if o["prem"] >= 0 else "down"}">{sign}{o["prem"]:.0f}%</b> · kg당 {won(o["per_kg"])} ({o["kg"] / 1000:.1f}톤)<br>'
                   f'<span class="muted" style="font-size:14px">{where} ({m["unit_kg"]:g}kg 환산)</span></div></div>')
        rt = (r.get("retail") or {}).get(m["name"])
        if rt:
            org += (f'<p class="small" style="margin:0">마트 소매가 <b>{won(rt["price"])}</b>'
                    f'{" / " + e(rt["unit"]) if rt["unit"] else ""} (KAMIS {e(rt["day"])})</p>')
        rest = m["options"][1:]
        opts = "".join(f'<div><span>{e(x["market"])}</span><span>{won(x["price"])}</span></div>' for x in rest)
        opts = f'<details class="opts"><summary>다른 내 시장 {len(rest)}곳 값 보기</summary>{opts}</details>' if rest else ""
        badges = ('<span class="badge warn">⚠ 이상거래</span> ' if m["notes"] else "") + \
                 ('<span class="badge thin">물량 적음</span>' if m["thin"] else "")
        cards.append(
            f'<article class="mcard"><div class="hd"><div><div class="nm">{e(m["name"])}</div>'
            f'<div class="sp">기준 {e(m["base"])} · {m["unit_kg"]:g}kg</div></div><div>{badges}</div></div>'
            f'<div class="pr"><b>{won(m["price"])}</b>{chip(m["chg"], big=True)}</div>'
            f'{stats}{org}{opts}</article>')
    off = (f'<p class="off">제철이 아니라 오늘 거래가 없는 내 품목: {e(", ".join(r["mine_off"]))}</p>'
           if r.get("mine_off") else "")
    return (f'<section id="mine"><div class="sec-h"><h2>내 품목</h2><p>기준 등급 · 전 거래일 대비</p></div>'
            f'<div class="mine">{"".join(cards)}</div>{off}'
            f'<p class="small">손에 쥐는 금액은 경락가에서 {e(cost)}를 뺀 추정이에요. 실제 정산서와 다를 수 있어요.</p></section>')


def retail_section(r):
    """KAMIS 소매가가 있을 때만 보이는 표. 단위가 품목마다 달라 KAMIS 단위를 그대로 씁니다."""
    rt = r.get("retail") or {}
    if not rt:
        return ""
    rows = "".join(f'<tr><td>{e(n)}</td><td class="r"><b>{won(v["price"])}</b></td><td class="muted">{e(v["unit"])}</td>'
                   f'<td class="r muted">{won(v["month_ago"]) if v.get("month_ago") else "-"}</td></tr>' for n, v in rt.items())
    day = next(iter(rt.values())).get("day") or ""
    return (f'<section id="retail"><div class="sec-h"><h2>마트 소매가</h2><p>KAMIS {e(day)}</p></div>'
            f'<div class="panel"><table class="rt"><tr><th>품목</th><th class="r">소매가</th><th>단위</th><th class="r">한 달 전</th></tr>{rows}</table>'
            f'<p class="small" style="margin:10px 0 0">자료: KAMIS 농산물유통정보 소매가격. 도매가와 단위가 달라요.</p></div></section>')


def _item_id(c):
    return f"i-{zlib.crc32(c['name'].encode()):08x}"


def item_row(c):
    """품목 한 줄. 누르면 흐름·등급별 가격·거래 구성·이상거래 설명이 펼쳐집니다."""
    top = max(l["price"] for l in c["ladder"]) or 1
    ladder = "".join(
        f'<div class="lrow{" base" if l["base"] else ""}{" flag" if l["flag"] else ""}" title="거래 비중 {l["share"] * 100:.0f}%">'
        f'<span>{"⚠" if l["flag"] else ""}{e("미표기" if l["grade"] == "등급 미표기" else l["grade"])}</span>'
        f'<div class="track"><i style="width:{l["price"] / top * 100:.0f}%"></i></div>'
        f'<span>{won(l["price"])}</span></div>'
        for l in c["ladder"])
    hl = ""
    if c["hi"] and c["lo"]:
        hl = (f'<p class="k">주요 시장 최고 {e(c["hi"][0])} {won(c["hi"][1])} · 최저 {e(c["lo"][0])} {won(c["lo"][1])}</p>'
              f'<p class="k" style="font-size:14px">주요 시장은 기준 등급 물량 3% 이상인 곳이에요. 기준가는 전체 시장 평균이라 범위를 벗어날 수 있어요.</p>')
    alert = ""
    if c.get("notes"):
        items = "".join(f'<li><b>{e(n["title"])}</b><br>{"<br>".join(e(w) for w in n["why"])}</li>' for n in c["notes"])
        alert = f'<div class="alert"><b>⚠ 이상거래 분석</b><ul>{items}</ul></div>'
    badges = ('<span class="badge warn">⚠</span>' if c.get("notes") else "") + \
             ('<span class="badge thin">물량 적음</span>' if c.get("thin") else "")
    return (
        f'<details class="item" id="{_item_id(c)}" data-cat="{e(c["cat"])}" data-name="{e(c["name"])}">'
        f'<summary><span class="ic"><img src="art/{e(c["art"])}.svg" alt="" aria-hidden="true" loading="lazy"></span>'
        f'<span class="nm"><b>{e(c["name"])}{badges}</b><span>{e(spec(c))} · {c["volume_t"]:.1f}톤</span></span>'
        f'{spark_svg(c, small=True) or "<span></span>"}'
        f'<span class="pr"><b>{won(c["price"])}</b>{chip(c["chg"])}</span></summary>'
        f'<div class="body"><div><h4>최근 흐름</h4>{spark_svg(c)}<p class="k">kg당 {won(c["per_kg"])} · 기준 등급 거래 {c["volume_t"]:.1f}톤</p>{hl}</div>'
        f'<div><h4>등급별 가격 ({c["unit_kg"]:g}kg)</h4>{ladder}</div>'
        f'{facts_html(c)}{alert}</div></details>')


def report_html(r):
    def mover(c, maxabs):
        cls = chg_cls(c["chg"])
        return (f'<div class="mv"><span class="nm"><b>{e(c["name"])}</b><span>{e(spec(c))} · {won(c["price"])}</span></span>'
                f'<span class="bar"><i style="width:{abs(c["chg"]) / maxabs * 100:.0f}%;background:var(--{cls})"></i></span>'
                f'<span class="pc t-{cls}">{chg_text(c["chg"])}</span></div>')

    maxabs = max([abs(c["chg"]) for c in r["ranked"]] or [1]) or 1
    ups = "".join(mover(c, maxabs) for c in r["ups"][:5]) or '<p class="muted">오른 품목이 없어요.</p>'
    downs = "".join(mover(c, maxabs) for c in r["downs"][:5]) or '<p class="muted">내린 품목이 없어요.</p>'

    def rank_row(c):
        w = abs(c["chg"]) / maxabs * 100
        neg = f'<i style="width:{w:.1f}%;background:var(--down);border-radius:3px 0 0 3px"></i>' if c["chg"] < 0 else ""
        pos = f'<i style="width:{w:.1f}%;background:var(--up);border-radius:0 3px 3px 0"></i>' if c["chg"] > 0 else ""
        return (f'<div class="rank"><b>{e(c["name"])}</b>'
                f'<div style="display:flex"><div class="half l">{neg}</div><div class="half">{pos}</div></div>'
                f'<span class="t-{chg_cls(c["chg"])}" style="text-align:right;font-weight:700">{chg_text(c["chg"])}</span></div>')

    all_rank = ""
    if r["ranked"]:
        all_rank = (f'<details class="allrank"><summary>전체 {len(r["ranked"])}개 품목 순위 보기 ▾</summary>'
                    f'{"".join(map(rank_row, r["ranked"]))}</details>')
    movers = (f'<section id="rank"><div class="sec-h"><h2>많이 움직인 품목</h2><p>물량 적은 {r.get("thin_count", 0)}개는 뺐어요</p></div>'
              f'<div class="panel"><div class="movers"><div><h3 class="t-up">▲ 오른 품목</h3>{ups}</div>'
              f'<div><h3 class="t-down">▼ 내린 품목</h3>{downs}</div></div>{all_rank}</div></section>') if r["ranked"] else \
        '<section id="rank" class="panel muted">전일 데이터가 쌓이면 등락 순위가 표시돼요.</section>'

    cards = [c for c in r["cards"] if not c["missing"]]
    rows = "".join(item_row(c) for c in cards)

    feat = ""
    f = r["featured"]
    if f and f["markets"]:
        top = max(p for _, p, _ in f["markets"])
        mrows = "".join(
            f'<div class="mrow"><span>{e(m)}</span><div class="tr"><i style="width:{p / top * 100:.1f}%"></i></div>'
            f'<span>{won(p)}</span></div>' for m, p, _ in f["markets"])
        gap = ""
        if len(f["markets"]) > 1:
            a, b = f["markets"][0], f["markets"][-1]
            gap = (f'<div class="callout">{e(josa(a[0], "이", "가"))} {e(b[0])}보다 {f["unit_kg"]:g}kg당 <b>{won(a[1] - b[1])}</b> 높아요.</div>')
        feat = (f'<section id="market"><div class="sec-h"><h2>시장별 비교 · {e(f["name"])}</h2><p>{e(spec(f))}</p></div>'
                f'<div class="panel"><p class="muted" style="font-size:14px;margin:0 0 10px">거래량이 많은 시장만 골랐어요. 출하할 시장을 고를 때 보세요.</p>{mrows}{gap}</div></section>')

    alerts = ""
    if r.get("flagged"):
        arows = "".join(
            f'<div class="aitem"><a href="#{_item_id(c)}" data-open="{_item_id(c)}">{e(c["name"])}</a><div>' + "<br>".join(
                f'<span class="kind">{e(n["kind"])}</span>{e(n["title"])}' for n in c["notes"]) + '</div></div>'
            for c in r["flagged"])
        alerts = (f'<section id="alerts"><div class="sec-h"><h2>이상거래 {len(r["flagged"])}개 품목</h2><p>이름을 누르면 원인 분석</p></div>'
                  f'<div class="panel"><p class="muted" style="font-size:14px;margin:0 0 12px">아래 등급이 더 비싸거나, 하루 25% 넘게 움직였거나, 한 시장만 값이 튄 경우예요.</p>'
                  f'<div class="alist">{arows}</div></div></section>')

    tab_btns = '<button type="button" aria-pressed="true" data-f="전체">전체</button>' + "".join(
        f'<button type="button" aria-pressed="false" data-f="{e(cat)}">{e(cat)}</button>'
        for cat in CATS if any(c["cat"] == cat for c in cards))
    off_html = (f'<p class="off">제철이 아니라 오늘 거래가 없는 품목: {e(", ".join(r["off"]))}</p>' if r.get("off") else "")
    nav = (('<a href="#mine">내 품목</a>' if r.get("mine") else "") + '<a href="#rank">등락</a><a href="#items">전체</a>'
           + ('<a href="#alerts">이상거래</a>' if alerts else "") + ('<a href="#market">시장별</a>' if feat else "") + ('<a href="#retail">소매가</a>' if r.get("retail") else ""))
    avg_cls = {"up": "ku", "down": "kd"}.get(chg_cls(r["avg"]), "")
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(date_label(r['ymd']))} 농산물 시세</title>
<meta name="description" content="{e(r['headline'])}">
{FONT}<style>{CSS}</style></head>
<body>
<header class="top"><div class="in"><a class="logo" href="#"><i>시</i><span>농산물 시세</span></a><nav aria-label="바로가기">{nav}</nav></div></header>
<main class="wrap">
<section class="hero">
<div class="eyebrow">전국 공영도매시장 정산 가격 · {r['item_count']}개 품목</div>
<h1>{e(date_label(r['ymd']))}</h1>
<p class="lead">{e(r['headline'])}</p>
<div class="kpis">
<div class="kpi"><span>오른 품목</span><b class="ku">{r['up_count']}개</b></div>
<div class="kpi"><span>내린 품목</span><b class="kd">{r['down_count']}개</b></div>
<div class="kpi"><span>평균 등락</span><b class="{avg_cls}">{chg_text(r['avg'], False)}</b></div>
</div>
<p class="sub">전 거래일과 비교 · 품목마다 기준 등급 하나로 비교해요</p>
</section>
{mine_section(r)}
{movers}
<section id="items">
<div class="sec-h"><h2>품목별 시세</h2><p>누르면 등급별 가격과 흐름</p></div>
<div class="tools">
<label class="search"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
<input id="q" type="search" placeholder="품목 이름 찾기 (예: 밤, 사과)" aria-label="품목 이름 찾기" autocomplete="off"></label>
<div class="tabs" role="group" aria-label="품목 분류">{tab_btns}<button type="button" id="toggleAll" class="ghost">모두 펼치기</button></div>
</div>
<div class="list" id="list">{rows}<div class="empty" id="empty">찾는 품목이 없어요.</div></div>
{off_html}
</section>
{alerts}
{feat}
{retail_section(r)}
<details class="how panel"><summary>이 보고서 보는 법</summary>
<div><b>등락은 품목마다 정한 기준 등급 하나로만 계산해요.</b>
여러 등급을 섞어 평균을 내면, 그날 좋은 등급이 많이 나왔을 뿐인데 값이 오른 것처럼 보이기 때문이에요.
가격은 포장 단위가 달라도 비교할 수 있게 kg당 가격으로 바꾼 뒤 기준 단위로 환산했어요.
⚠ 표시는 등급 값이 거꾸로 됐거나 하루 25% 넘게 움직인 품목이에요. 품목을 누르면 이유가 나와요.
기준 등급 거래가 1톤 미만이면 "물량 적음"으로 표시하고 등락 순위에서 뺐어요.</div></details>
<footer>출처: 한국농수산식품유통공사 전국 공영도매시장 정산정보 (공공데이터포털)<br>
도매시장 경락 가격이라 소매 가격과는 달라요. 전날 정산이 다 들어오면 아침에 자동으로 바뀝니다.</footer>
</main>
<button type="button" class="totop" id="totop" aria-label="맨 위로">↑</button>
<script>
(function(){{
var tt=document.getElementById('totop');addEventListener('scroll',function(){{tt.classList.toggle('on',scrollY>900)}},{{passive:true}});tt.addEventListener('click',function(){{scrollTo({{top:0,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}})}});
var q=document.getElementById('q'),items=[].slice.call(document.querySelectorAll('.item')),f='전체',empty=document.getElementById('empty');
function apply(){{var s=q.value.trim(),n=0;items.forEach(function(c){{var ok=(f==='전체'||c.dataset.cat===f)&&(!s||c.dataset.name.indexOf(s)>=0);c.style.display=ok?'':'none';if(ok)n++;}});empty.style.display=n?'none':'block';}}
q.addEventListener('input',apply);
document.querySelectorAll('.tabs button[data-f]').forEach(function(b){{b.addEventListener('click',function(){{
f=b.dataset.f;document.querySelectorAll('.tabs button[data-f]').forEach(function(x){{x.setAttribute('aria-pressed',x===b?'true':'false')}});apply();}})}});
var tg=document.getElementById('toggleAll');tg.addEventListener('click',function(){{
var open=tg.textContent==='모두 펼치기';items.forEach(function(d){{if(d.style.display!=='none')d.open=open}});tg.textContent=open?'모두 접기':'모두 펼치기';}});
document.querySelectorAll('[data-open]').forEach(function(a){{a.addEventListener('click',function(){{
var d=document.getElementById(a.dataset.open);if(!d)return;q.value='';f='전체';document.querySelectorAll('.tabs button[data-f]').forEach(function(x){{x.setAttribute('aria-pressed',x.dataset.f==='전체'?'true':'false')}});apply();d.open=true;}})}});
}})();
</script></body></html>"""


def tone(c):
    if c is None:
        return "#ECE9E1", "#1C1B19"
    if c >= 10:
        return "#C62828", "#FFFFFF"
    if c >= 5:
        return "#E57373", "#1C1B19"
    if c > 0:
        return "#F6C9C9", "#1C1B19"
    if c == 0:
        return "#ECE9E1", "#1C1B19"
    if c > -5:
        return "#C9D9F2", "#1C1B19"
    if c > -10:
        return "#7FA3DC", "#1C1B19"
    return "#1E5BB8", "#FFFFFF"



def card_html(r):
    """카톡에 붙는 800x800 카드. 늘 밝은 색으로 그립니다."""
    top = r["ranked"][0] if r["ranked"] and r["ranked"][0]["chg"] > 0 else None
    maxabs = max([abs(c["chg"]) for c in r["ranked"]] or [1]) or 1
    soft = {UP: "#FCE9E8", DOWN: "#E6EEF9", MUTED: "#ECE9E1"}

    def pill(c, size):
        col = chg_color(c)
        return (f'<span style="display:inline-block;font-size:{size}px;font-weight:900;color:{col};background:{soft[col]};'
                f'border-radius:999px;padding:3px {size // 2}px;white-space:nowrap">{chg_text(c)}</span>')

    def rows(lst, col):
        out = []
        for c in lst[:3]:
            out.append(f'<div style="display:grid;grid-template-columns:96px 1fr 86px;align-items:center;gap:10px;font-size:18px;height:30px">'
                       f'<b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{e(c["name"].split("(")[0])}</b>'
                       f'<div style="height:10px;background:{PAPER};border-radius:5px;overflow:hidden">'
                       f'<div style="height:10px;border-radius:5px;width:{abs(c["chg"]) / maxabs * 100:.0f}%;background:{col}"></div></div>'
                       f'<b style="text-align:right;color:{col}">{chg_text(c["chg"])}</b></div>')
        return "".join(out) or f'<div style="font-size:16px;color:{MUTED}">해당 품목 없음</div>'

    mine = r.get("mine", [])[:5]
    tight = len(mine) > 3
    shown = r.get("by_volume", [c for c in r["cards"] if not c["missing"]])[:12 if mine else 24]
    nm_px, pr_px, pad = (24, 28, 6) if tight else (27, 32, 10)
    mine_rows = "".join(
        f'<div style="display:grid;grid-template-columns:150px 1fr 170px;align-items:center;gap:12px;padding:{pad}px 0;border-top:{"0" if i == 0 else "1px solid #E6E2D8"}">'
        f'<div style="display:flex;align-items:baseline;gap:8px;flex-wrap:wrap"><span style="font-size:{nm_px}px;font-weight:900;line-height:1.15">{e(m["name"])}</span><span style="font-size:14px;color:{MUTED}">{e(m["base"])} · {m["unit_kg"]:g}kg</span></div>'
        f'<div style="display:flex;align-items:center;gap:10px"><span style="font-size:{pr_px}px;font-weight:900;letter-spacing:-.02em">{won(m["price"])}</span>{pill(m["chg"], 18 if tight else 19)}</div>'
        f'<div style="text-align:right;font-size:15px;line-height:1.35;color:#2F4A28">{("최고 <b>" + e(m["best"]["market"]) + "</b><br><b style=\"font-size:17px\">" + won(m["best"]["price"]) + "</b>") if m["best"] else ""}</div></div>'
        for i, m in enumerate(mine))
    mine_box = (f'<div style="background:#fff;border:3px solid {BRAND};border-radius:22px;padding:10px 22px 6px">'
                f'<div style="font-size:16px;font-weight:900;color:{BRAND}">내 품목</div>{mine_rows}</div>') if mine else ""
    tiles = []
    for c in shown:
        bg, fg = tone(c["chg"])
        tiles.append(f'<div style="height:56px;border-radius:12px;background:{bg};color:{fg};display:flex;flex-direction:column;align-items:center;justify-content:center">'
                     f'<b style="font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:110px">{e(c["name"].split("(")[0])}</b><span style="font-size:13px">{chg_text(c["chg"], False)}</span></div>')
    top_box = (f'<div style="font-size:15px;color:#C7CCBF">가장 많이 오른</div><div style="font-size:30px;font-weight:900;line-height:1.2">{e(top["name"].split("(")[0])}</div>'
               f'<div style="font-size:20px;font-weight:900;color:#FF8F87">{chg_text(top["chg"])}</div>') if top else \
        '<div style="font-size:15px;color:#C7CCBF">가장 많이 오른</div><div style="font-size:24px;font-weight:900">없음</div>'
    legend = "".join(f'<span style="width:14px;height:10px;border-radius:2px;background:{c}"></span>'
                     for c in ["#1E5BB8", "#7FA3DC", "#C9D9F2", "#F6C9C9", "#E57373", "#C62828"])
    kpi = ('<div style="background:#fff;border-radius:18px;padding:16px 20px"><div style="font-size:15px;color:{m}">{t}</div>'
           '<div style="font-size:46px;font-weight:900;line-height:1.1;color:{c}">{n}<span style="font-size:20px">개</span></div></div>')
    up_lbl = f" · 오른 품목 {r['up_count']}개" if tight else ""
    down_lbl = f" · 내린 품목 {r['down_count']}개" if tight else ""
    flagged = f"⚠ 이상거래 {len(r.get('flagged', []))}건 분석 · " if r.get("flagged") else ""
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT}
<style>body{{margin:0}}</style></head><body>
<div id="card" style="width:800px;height:800px;box-sizing:border-box;background:{PAPER};padding:34px 36px;display:flex;flex-direction:column;gap:16px;font-family:'Noto Sans KR',sans-serif;color:{INK};word-break:keep-all">
<div style="display:flex;justify-content:space-between;align-items:flex-end">
<div><div style="display:flex;align-items:center;gap:8px;font-size:18px;font-weight:900;color:{BRAND}">
<span style="width:26px;height:26px;border-radius:8px;background:{BRAND};color:#fff;display:inline-grid;place-items:center;font-size:14px">시</span>오늘의 농산물 시세</div>
<div style="font-size:50px;font-weight:900;line-height:1.1;letter-spacing:-.03em;margin-top:6px">{e(date_label(r['ymd'], short=True))}</div></div>
<div style="text-align:right;font-size:15px;line-height:1.5;color:{MUTED}">전국 공영도매시장 정산 가격<br>전 거래일 대비 · {r['item_count']}개 품목</div></div>
{mine_box}
<div style="display:{"none" if tight else "grid"};grid-template-columns:repeat(3,minmax(0,1fr));gap:12px">
{kpi.format(m=MUTED, t="오른 품목", c=UP, n=r['up_count'])}
{kpi.format(m=MUTED, t="내린 품목", c=DOWN, n=r['down_count'])}
<div style="background:#1F2A1F;color:#F4F2EC;border-radius:18px;padding:16px 20px">{top_box}</div></div>
<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px">
<div style="background:#fff;border-radius:18px;padding:14px 20px;display:flex;flex-direction:column;gap:6px"><b style="font-size:16px;color:{UP}">▲ 상승 TOP 3{up_lbl}</b>{rows(r['ups'], UP)}</div>
<div style="background:#fff;border-radius:18px;padding:14px 20px;display:flex;flex-direction:column;gap:6px"><b style="font-size:16px;color:{DOWN}">▼ 하락 TOP 3{down_lbl}</b>{rows(r['downs'], DOWN)}</div></div>
<div style="display:{"none" if mine else "flex"};flex-direction:column;gap:8px">
<div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:16px">거래 많은 {len(shown)}개 품목 등락</b>
<div style="display:flex;align-items:center;gap:4px;font-size:12px;color:{MUTED}">크게 내림 {legend} 크게 오름</div></div>
<div style="display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px">{''.join(tiles)}</div></div>
<div style="margin-top:auto;display:flex;justify-content:space-between;font-size:14px;color:{MUTED};border-top:1px solid #DCD7CB;padding-top:12px">
<span>품목별 기준 등급 비교 · 출처 한국농수산식품유통공사</span><span>{flagged}전체 {r['item_count']}개는 링크에서</span></div>
</div></body></html>"""


def write_all(r, png=True):
    """docs/ 에 index.html, card.html, card-날짜.png 를 씁니다. PNG 경로(또는 None)를 돌려줍니다."""
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "index.html").write_text(report_html(r), encoding="utf-8")
    day_html = DOCS / "days" / f"{r['ymd']}.html"
    day_html.parent.mkdir(exist_ok=True)
    day_html.write_text(report_html(r).replace('src="art/', 'src="../art/'), encoding="utf-8")
    card = DOCS / "card.html"
    card.write_text(card_html(r), encoding="utf-8")
    if not png:
        return None
    out = DOCS / "cards" / f"card-{r['ymd']}.png"
    out.parent.mkdir(exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        import os
        exe = os.environ.get("CHROME_PATH")
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 800}, device_scale_factor=1)
        page.goto(card.as_uri())
        page.wait_for_timeout(1500)
        page.locator("#card").screenshot(path=str(out))
        browser.close()
    return out


def public_urls(r):
    base = SITE_URL.rstrip("/") + "/"
    return {"report": base + f"days/{r['ymd']}.html", "card": base + f"cards/card-{r['ymd']}.png"}
