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
UP, DOWN, BRAND, INK, MUTED, PAPER = "#C4241C", "#1A56B0", "#7B3F1E", "#17191C", "#575D64", "#FFFFFF"
LINE, RULE = "#DCDEDA", "#B9BDB8"
WEEK = "월화수목금토일"

FONT = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700'
        '&family=Gowun+Batang:wght@700&display=swap">')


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
    return f"{c['base']} {c['unit_kg']:g}kg"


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


# 보고서와 속보가 함께 쓰는 색·글꼴·기본 모양. 흰 종이 장부처럼: 밤색 한 가지, 오름 빨강·내림 파랑.
BASE_CSS = """
:root{color-scheme:light;
 --bg:#ECEDEA;--surface:#FFFFFF;--sunk:#F4F4F2;--ink:#17191C;--muted:#575D64;--faint:#8B9096;--line:#DCDEDA;--rule:#B9BDB8;
 --brand:#7B3F1E;--brand-ink:#FFFFFF;--brand-soft:#F5ECE5;--brand-mid:#C8A48B;
 --up:#C4241C;--up-soft:#FBEAE8;--down:#1A56B0;--down-soft:#E7EEF8;--flat-soft:#EEEEEC;
 --warn:#865600;--warn-soft:#FBF1DC;--warn-line:#E7CF9C}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;
 --bg:#121416;--surface:#1B1E21;--sunk:#23272A;--ink:#ECEEF0;--muted:#A3A9AF;--faint:#7A8086;--line:#2D3135;--rule:#454A4F;
 --brand:#E2B48E;--brand-ink:#1B1E21;--brand-soft:#2C2520;--brand-mid:#7C5A43;
 --up:#FF7068;--up-soft:#3A1D1B;--down:#80A9F0;--down-soft:#1A2538;--flat-soft:#2A2D30;
 --warn:#EDB85E;--warn-soft:#33291A;--warn-line:#5A4622}}
:root[data-theme="dark"]{color-scheme:dark;
 --bg:#121416;--surface:#1B1E21;--sunk:#23272A;--ink:#ECEEF0;--muted:#A3A9AF;--faint:#7A8086;--line:#2D3135;--rule:#454A4F;
 --brand:#E2B48E;--brand-ink:#1B1E21;--brand-soft:#2C2520;--brand-mid:#7C5A43;
 --up:#FF7068;--up-soft:#3A1D1B;--down:#80A9F0;--down-soft:#1A2538;--flat-soft:#2A2D30;
 --warn:#EDB85E;--warn-soft:#33291A;--warn-line:#5A4622}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:'IBM Plex Sans KR',-apple-system,'Apple SD Gothic Neo',sans-serif;
 font-size:17px;line-height:1.6;word-break:keep-all;overflow-wrap:anywhere}
a{color:var(--brand)}
h1,h2,h3{margin:0;font-family:'Gowun Batang',serif;font-weight:700;letter-spacing:-.01em;line-height:1.3}
p{margin:0}
.num,b{font-variant-numeric:tabular-nums}
.muted{color:var(--muted)}
.chip{display:inline-block;font-size:16px;font-weight:700;white-space:nowrap;font-variant-numeric:tabular-nums}
.chip.big{font-size:19px}
.chip.up,.t-up{color:var(--up)}
.chip.down,.t-down{color:var(--down)}
.chip.flat,.t-flat{color:var(--muted)}
.badge{display:inline-block;font-size:14px;font-weight:700;border:1px solid currentColor;border-radius:3px;padding:0 5px;line-height:20px;white-space:nowrap;vertical-align:middle}
.badge.warn{color:var(--warn)}
.badge.thin{color:var(--muted)}
.badge.mine{color:var(--brand)}
.panel{background:var(--surface);border-radius:6px;padding:18px 20px;border:1px solid var(--line)}
.rt{width:100%;border-collapse:collapse;font-size:15px;font-variant-numeric:tabular-nums}
.rt th,.rt td{padding:9px 4px;border-bottom:1px solid var(--line);text-align:left}
.rt th{font-size:14px;font-weight:500;color:var(--muted);border-bottom-color:var(--rule)}
.rt .r{text-align:right}
.sec-h{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:0 2px 12px;padding-bottom:8px;border-bottom:2px solid var(--ink)}
.sec-h h2{font-size:22px}
.sec-h p{font-size:14px;color:var(--muted);text-align:right}
.spark{display:block;width:100%;max-width:340px;height:56px}
.spark.sm{width:64px;height:24px}
.spark polyline{stroke:var(--muted)}
.spark.up polyline{stroke:var(--up)}.spark.down polyline{stroke:var(--down)}
.spark .sdot{fill:var(--muted)}.spark.up .sdot{fill:var(--up)}.spark.down .sdot{fill:var(--down)}
.nospark{font-size:14px;color:var(--muted);padding:6px 0}
details>summary{cursor:pointer}
details>summary::-webkit-details-marker{display:none}
:focus-visible{outline:3px solid var(--brand);outline-offset:2px;border-radius:3px}
footer{font-size:14px;line-height:1.7;color:var(--muted);padding:8px 2px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""

CSS = BASE_CSS + """
.top{position:sticky;top:0;z-index:10;background:var(--bg);border-bottom:1px solid var(--rule)}
.top .in{max-width:860px;margin:0 auto;padding:0 16px;height:52px;display:flex;align-items:center;gap:14px}
.top .ttl{font-family:'Gowun Batang',serif;font-weight:700;font-size:17px;white-space:nowrap;color:var(--ink);text-decoration:none;min-height:44px;display:flex;align-items:center}
.top nav{margin-left:auto;display:flex;gap:0;overflow-x:auto;scrollbar-width:none}
.top nav a{font-size:15px;font-weight:500;color:var(--muted);text-decoration:none;padding:0 10px;min-height:44px;display:flex;align-items:center;white-space:nowrap}
.top nav a:hover{color:var(--ink);text-decoration:underline;text-underline-offset:4px}
.wrap{max-width:860px;margin:0 auto;padding:28px 16px 64px;display:flex;flex-direction:column;gap:40px}
section{scroll-margin-top:64px}
.head{display:flex;flex-direction:column;gap:10px;padding:0 2px}
.head h1{font-size:38px;line-height:1.2}
.head .lead{font-size:20px;font-weight:500;line-height:1.55;max-width:34em}
.head .sum{font-size:15px;color:var(--muted);max-width:40em}
.head .sum b{font-weight:700}
.mine{background:var(--surface);border:1px solid var(--line);border-radius:6px;display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}
.mi{padding:18px 20px 16px;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:8px;min-width:0}
.mi:first-child{border-top:0}
@media (min-width:720px){.mi:nth-child(2){border-top:0}.mi:nth-child(even){border-left:1px solid var(--line)}}
.mi .hd{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.mi h3{font-size:25px}
.mi .sp{font-size:15px;color:var(--muted)}
.mi .hd .badge{margin-left:auto}
.mi .hd .badge+.badge{margin-left:4px}
.mi .pr{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.mi .pr b{font-size:36px;font-weight:700;line-height:1.1;letter-spacing:-.02em}
.mi .say{font-size:16px;line-height:1.6}
.mi .say b{font-weight:700}
.mi .warn-note{color:var(--warn);font-size:15px}
.mi .org{font-size:15px;line-height:1.6;color:var(--muted);border-left:3px solid var(--brand);padding-left:10px}
.mi .org strong{color:var(--brand)}
.mi .org b{color:var(--ink)}
.mi .opts>summary{list-style:none;min-height:44px;display:flex;align-items:center;font-size:15px;color:var(--brand);text-decoration:underline;text-underline-offset:4px}
.mi .opts div{display:flex;justify-content:space-between;font-size:15px;padding:4px 0;border-top:1px dotted var(--line);font-variant-numeric:tabular-nums}
.small{font-size:14px;color:var(--muted);margin:10px 2px 0}
.movers{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px 40px}
.movers h3{font-size:18px;margin-bottom:4px}
.mv{display:grid;grid-template-columns:minmax(0,1fr) 84px 72px;align-items:center;gap:12px;padding:8px 0;border-top:1px solid var(--line)}
.mv .nm{display:flex;flex-direction:column;line-height:1.35}
.mv .nm b{font-size:16px;font-weight:700}
.mv .nm span{font-size:14px;color:var(--muted)}
.mv .bar{height:4px;background:var(--sunk);overflow:hidden}
.mv .bar i{display:block;height:100%}
.mv .pc{text-align:right;font-weight:700;font-size:16px;font-variant-numeric:tabular-nums}
.allrank{margin-top:12px;border-top:1px solid var(--rule)}
.allrank>summary{list-style:none;min-height:44px;display:flex;align-items:center;font-size:15px;color:var(--brand);text-decoration:underline;text-underline-offset:4px}
.rank{display:grid;grid-template-columns:96px minmax(0,1fr) 66px;align-items:center;gap:10px;min-height:32px;font-size:14px}
.rank .half{flex:1 1 0;display:flex;align-items:center;height:14px}
.rank .half.l{justify-content:flex-end;border-right:1px solid var(--rule)}
.rank .half i{display:block;height:8px}
.tools{padding:0 0 12px;display:flex;flex-direction:column;gap:10px}
.search{display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--rule);border-radius:4px;padding:0 12px;height:48px}
.search input{flex:1;min-width:0;border:0;background:transparent;font:inherit;font-size:16px;color:var(--ink);outline:none;height:100%}
.search svg{flex:none;color:var(--muted)}
.tabs{display:flex;flex-wrap:wrap;gap:6px}
.tabs button,.ghost{flex:none;min-height:44px;padding:0 14px;font:inherit;font-size:15px;font-weight:500;border-radius:4px;cursor:pointer;
 border:1px solid var(--rule);background:var(--surface);color:var(--ink)}
.tabs button[aria-pressed=true]{background:var(--ink);color:var(--surface);border-color:var(--ink)}
.tabs .ghost{margin-left:auto;color:var(--muted);border-color:transparent;background:transparent;text-decoration:underline;text-underline-offset:4px}
.list{background:var(--surface);border:1px solid var(--line);border-radius:6px;overflow:hidden}
.item{border-top:1px solid var(--line);scroll-margin-top:64px}
.item:first-child{border-top:0}
.item>summary{list-style:none;display:grid;grid-template-columns:minmax(0,1fr) 64px auto;align-items:center;gap:14px;padding:10px 16px;min-height:62px}
.item>summary:hover{background:var(--sunk)}
.item .ic{width:30px;height:30px;display:grid;place-items:center}
.item .ic img{width:28px;height:28px}
.item .nm{display:flex;flex-direction:column;min-width:0;line-height:1.35}
.item .nm b{font-size:17px;font-weight:700;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.item .nm span{font-size:14px;color:var(--muted)}
.item .pr{display:flex;flex-direction:column;align-items:flex-end;gap:0;min-width:92px}
.item .pr b{font-size:17px;font-weight:700}
.item .pr .chip{font-size:15px}
.item[open]>summary{background:var(--sunk)}
.body{padding:8px 16px 20px;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px 28px;background:var(--sunk)}
.body h4{margin:0 0 6px;font-size:15px;font-weight:700}
.body .k{font-size:15px;color:var(--muted);margin:4px 0 0}
.lrow{display:grid;grid-template-columns:58px minmax(0,1fr) 80px;align-items:center;gap:8px;font-size:15px;min-height:26px}
.lrow .track{height:6px;background:var(--line);overflow:hidden}
.lrow .track i{display:block;height:100%;background:var(--brand-mid)}
.lrow.base .track i{background:var(--brand)}
.lrow.base span:first-child{color:var(--brand);font-weight:700}
.lrow.flag span:first-child{color:var(--warn);font-weight:700}
.lrow span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.facts{display:flex;flex-direction:column;gap:8px;font-size:15px;line-height:1.55}
.facts b{font-size:15px}
.alert{grid-column:1/-1;background:var(--surface);border-left:3px solid var(--warn);padding:12px 14px;font-size:15px;line-height:1.65}
.alert>b{color:var(--warn)}
.alert ul{margin:6px 0 0;padding-left:18px}
.empty{padding:24px 16px;text-align:center;color:var(--muted);font-size:15px;display:none}
.alist{display:flex;flex-direction:column}
.aitem{display:grid;grid-template-columns:96px minmax(0,1fr);gap:12px;font-size:15px;line-height:1.6;border-top:1px solid var(--line);padding:10px 0}
.aitem:first-child{border-top:0;padding-top:0}
.aitem a{font-weight:700;color:var(--ink);display:flex;align-items:flex-start;min-height:44px;text-underline-offset:4px}
.kind{display:inline-block;font-size:14px;font-weight:700;color:var(--warn);margin-right:6px}
.mrow{display:grid;grid-template-columns:76px minmax(0,1fr) 88px;align-items:center;gap:12px;font-size:16px;min-height:36px}
.mrow .tr{height:14px;background:var(--sunk);overflow:hidden}
.mrow .tr i{display:block;height:100%;background:var(--brand-mid)}
.mrow:first-of-type .tr i{background:var(--brand)}
.mrow span:last-child{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
.callout{font-size:16px;border-top:1px solid var(--line);padding-top:12px;margin-top:12px}
.how>summary{list-style:none;font-weight:700;font-size:16px;min-height:44px;display:flex;align-items:center}
.how>summary::after{content:"＋";margin-left:auto;color:var(--muted)}
.how[open]>summary::after{content:"－"}
.how div{font-size:15px;line-height:1.75}
.totop{position:fixed;right:16px;bottom:20px;width:48px;height:48px;border-radius:4px;border:1px solid var(--rule);background:var(--surface);color:var(--ink);font-size:20px;cursor:pointer;opacity:0;pointer-events:none;transition:opacity .2s}
.totop.on{opacity:1;pointer-events:auto}
.off{font-size:14px;color:var(--muted);margin:10px 2px 0}
@media (max-width:520px){
 .wrap{padding-top:22px;gap:34px}
 .head h1{font-size:30px}.head .lead{font-size:18px}
 .mi{padding:16px}.mi .pr b{font-size:32px}
 .item>summary{grid-template-columns:minmax(0,1fr) auto;gap:10px;padding:10px 14px}
 .item .spark.sm{display:none}
 .body{padding:8px 14px 18px}
 .mv{grid-template-columns:minmax(0,1fr) 56px 70px}
 .top .ttl{font-size:16px}
}
"""


def _pct(v):
    return "–" if v is None else (f"+{v:.0f}%" if v >= 0 else f"{v:.0f}%")


def facts_html(c):
    rows = []
    if c.get("vol_prev") is not None or c.get("vol_ly") is not None:
        rows.append(f'<div><b>반입량(전체 등급)</b><br><span class="muted">전 거래일보다 {_pct(c.get("vol_prev"))}, 작년 같은 요일보다 {_pct(c.get("vol_ly"))}</span></div>')

    def lst(title, items):
        if not items:
            return ""
        body = ", ".join(f'{e(n)} {won(p)}' for n, p, _ in items)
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
    cost = f"수수료 {fee * 100:g}%" + ("와 운송비" if r.get("has_freight") else "")
    rows = []
    for m in r["mine"]:
        shaky = m["thin"]
        say = ""
        if m["best"]:
            b = m["best"]
            say = (f'<p class="say">내 시장 최고는 {e(b["market"])} <b>{won(b["price"])}</b>. '
                   f'{e(cost)} 빼면 <b>{won(b["net"])}</b> 남음.</p>')
        if shaky:
            say = '<p class="say warn-note">기준 등급 거래가 1톤이 안 돼서 값이 크게 튈 수 있어요.</p>' + say
        org = ""
        o = m.get("origin")
        if o:
            more = "높음" if o["prem"] >= 0 else "낮음"
            where = ", ".join(f'{e(x)} {won(p * m["unit_kg"])}' for x, p, _ in o["markets"])
            org = (f'<p class="org"><strong>{e(r.get("my_origin") or "내 산지")}산</strong> kg당 {won(o["per_kg"])}, 전국 평균보다 '
                   f'<b class="t-{"up" if o["prem"] >= 0 else "down"}">{abs(o["prem"]):.0f}% {more}</b> ({o["kg"] / 1000:.1f}톤)<br>'
                   f'시장별 {m["unit_kg"]:g}kg 값: {where}</p>')
        rt = (r.get("retail") or {}).get(m["name"])
        if rt:
            org += (f'<p class="say muted">마트 소매가 {won(rt["price"])}'
                    f'{" (" + e(rt["unit"]) + ")" if rt["unit"] else ""}, KAMIS {e(rt["day"])} 기준</p>')
        rest = m["options"][1:]
        opts = "".join(f'<div><span>{e(x["market"])}</span><span>{won(x["price"])}</span></div>' for x in rest)
        opts = f'<details class="opts"><summary>다른 내 시장 {len(rest)}곳 값</summary>{opts}</details>' if rest else ""
        badges = ('<span class="badge warn">이상거래</span>' if m["notes"] else "") + \
                 ('<span class="badge thin">물량 적음</span>' if m["thin"] else "")
        # 물량이 적으면 등락을 회색으로 낮춰 크게 강조하지 않습니다
        chg_html = f'<span class="chip big flat">{chg_text(m["chg"])}</span>' if shaky else chip(m["chg"], big=True)
        rows.append(
            f'<article class="mi"><div class="hd"><h3>{e(m["name"])}</h3><span class="sp">{e(m["base"])} {m["unit_kg"]:g}kg</span>{badges}</div>'
            f'<div class="pr"><b>{won(m["price"])}</b>{chg_html}</div>'
            f'{say}{org}{opts}</article>')
    off = (f'<p class="off">오늘 거래가 없는 내 품목: {e(", ".join(r["mine_off"]))}</p>'
           if r.get("mine_off") else "")
    return (f'<section id="mine"><div class="sec-h"><h2>내 품목</h2><p>기준 등급, 전 거래일과 비교</p></div>'
            f'<div class="mine">{"".join(rows)}</div>{off}'
            f'<p class="small">남는 금액은 경락가에서 {e(cost)}를 뺀 추정이라 실제 정산서와 다를 수 있어요.</p></section>')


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
        f'<span>{e("미표기" if l["grade"] == "등급 미표기" else l["grade"])}</span>'
        f'<div class="track"><i style="width:{l["price"] / top * 100:.0f}%"></i></div>'
        f'<span>{won(l["price"])}</span></div>'
        for l in c["ladder"])
    hl = ""
    if c["hi"] and c["lo"]:
        hl = (f'<p class="k">주요 시장 중 가장 높은 곳은 {e(c["hi"][0])} {won(c["hi"][1])}, 가장 낮은 곳은 {e(c["lo"][0])} {won(c["lo"][1])}</p>'
              f'<p class="k" style="font-size:14px">주요 시장은 기준 등급 물량 3% 이상인 곳이에요. 기준가는 전체 시장 평균이라 범위를 벗어날 수 있어요.</p>')
    alert = ""
    if c.get("notes"):
        items = "".join(f'<li><b>{e(n["title"])}</b><br>{"<br>".join(e(w) for w in n["why"])}</li>' for n in c["notes"])
        alert = f'<div class="alert"><b>이상거래 분석</b><ul>{items}</ul></div>'
    badges = ('<span class="badge warn">이상</span>' if c.get("notes") else "") + \
             ('<span class="badge thin">물량 적음</span>' if c.get("thin") else "")
    return (
        f'<details class="item" id="{_item_id(c)}" data-cat="{e(c["cat"])}" data-name="{e(c["name"])}">'
        f'<summary>'
        f'<span class="nm"><b>{e(c["name"])}{badges}</b><span>{e(spec(c))}, {c["volume_t"]:.1f}톤</span></span>'
        f'{spark_svg(c, small=True) or "<span></span>"}'
        f'<span class="pr"><b>{won(c["price"])}</b>{chip(c["chg"])}</span></summary>'
        f'<div class="body"><div><h4>최근 흐름</h4>{spark_svg(c)}<p class="k">kg당 {won(c["per_kg"])}, 기준 등급 거래 {c["volume_t"]:.1f}톤</p>{hl}</div>'
        f'<div><h4>등급별 가격 ({c["unit_kg"]:g}kg)</h4>{ladder}</div>'
        f'{facts_html(c)}{alert}</div></details>')


def report_html(r):
    def mover(c, maxabs):
        cls = chg_cls(c["chg"])
        return (f'<div class="mv"><span class="nm"><b>{e(c["name"])}</b><span>{e(spec(c))}, {won(c["price"])}</span></span>'
                f'<span class="bar"><i style="width:{abs(c["chg"]) / maxabs * 100:.0f}%;background:var(--{cls})"></i></span>'
                f'<span class="pc t-{cls}">{chg_text(c["chg"])}</span></div>')

    maxabs = max([abs(c["chg"]) for c in r["ranked"]] or [1]) or 1
    ups = "".join(mover(c, maxabs) for c in r["ups"][:5]) or '<p class="muted">오른 품목 없음</p>'
    downs = "".join(mover(c, maxabs) for c in r["downs"][:5]) or '<p class="muted">내린 품목 없음</p>'

    def rank_row(c):
        w = abs(c["chg"]) / maxabs * 100
        neg = f'<i style="width:{w:.1f}%;background:var(--down);border-radius:3px 0 0 3px"></i>' if c["chg"] < 0 else ""
        pos = f'<i style="width:{w:.1f}%;background:var(--up);border-radius:0 3px 3px 0"></i>' if c["chg"] > 0 else ""
        return (f'<div class="rank"><b>{e(c["name"])}</b>'
                f'<div style="display:flex"><div class="half l">{neg}</div><div class="half">{pos}</div></div>'
                f'<span class="t-{chg_cls(c["chg"])}" style="text-align:right;font-weight:700">{chg_text(c["chg"])}</span></div>')

    all_rank = ""
    if r["ranked"]:
        all_rank = (f'<details class="allrank"><summary>{len(r["ranked"])}개 품목 순위 모두 보기</summary>'
                    f'{"".join(map(rank_row, r["ranked"]))}</details>')
    movers = (f'<section id="rank"><div class="sec-h"><h2>많이 움직인 품목</h2><p>물량 1톤 미만 {r.get("thin_count", 0)}개 제외</p></div>'
              f'<div class="panel"><div class="movers"><div><h3>오른 품목</h3>{ups}</div>'
              f'<div><h3>내린 품목</h3>{downs}</div></div>{all_rank}</div></section>') if r["ranked"] else \
        '<section id="rank" class="panel muted">전 거래일 기록이 쌓이면 등락 순위가 나와요.</section>'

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
        feat = (f'<section id="market"><div class="sec-h"><h2>{e(f["name"])} 시장별 값</h2><p>{e(spec(f))}</p></div>'
                f'<div class="panel"><p class="muted" style="font-size:15px;margin:0 0 10px">거래가 많은 시장만 골랐어요.</p>{mrows}{gap}</div></section>')

    alerts = ""
    if r.get("flagged"):
        arows = "".join(
            f'<div class="aitem"><a href="#{_item_id(c)}" data-open="{_item_id(c)}">{e(c["name"])}</a><div>' + "<br>".join(
                f'<span class="kind">{e(n["kind"])}</span>{e(n["title"])}' for n in c["notes"]) + '</div></div>'
            for c in r["flagged"])
        alerts = (f'<section id="alerts"><div class="sec-h"><h2>이상거래 {len(r["flagged"])}개 품목</h2><p>품목 이름을 누르면 원인</p></div>'
                  f'<div class="panel"><p class="muted" style="font-size:15px;margin:0 0 12px">낮은 등급이 더 비싸거나, 하루 25% 넘게 움직였거나, 한 시장만 값이 튄 품목이에요.</p>'
                  f'<div class="alist">{arows}</div></div></section>')

    tab_btns = '<button type="button" aria-pressed="true" data-f="전체">전체</button>' + "".join(
        f'<button type="button" aria-pressed="false" data-f="{e(cat)}">{e(cat)}</button>'
        for cat in sorted(CATS, key=lambda x: x != "특작") if any(c["cat"] == cat for c in cards))   # 내 품목이 있는 특작을 앞에
    off_html = (f'<p class="off">오늘 거래가 없는 품목: {e(", ".join(r["off"]))}</p>' if r.get("off") else "")
    nav = (('<a href="#mine">내 품목</a>' if r.get("mine") else "") + '<a href="#rank">등락</a><a href="#items">전체</a>'
           + ('<a href="#alerts">이상거래</a>' if alerts else "") + ('<a href="#market">시장별</a>' if feat else "") + ('<a href="#retail">소매가</a>' if r.get("retail") else ""))
    d = datetime.strptime(r["ymd"], "%Y-%m-%d")
    day_long = f"{d.month}월 {d.day}일 {WEEK[d.weekday()]}요일"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(date_label(r['ymd']))} 농산물 시세</title>
<meta name="description" content="{e(r['headline'])}">
{FONT}<style>{CSS}</style></head>
<body>
<header class="top"><div class="in"><a class="ttl" href="#">{e(day_long)} 도매시세</a><nav aria-label="바로가기">{nav}</nav></div></header>
<main class="wrap">
<header class="head">
<h1>{e(day_long)}<br>농산물 도매시세</h1>
<p class="lead">{e(r['headline'])}</p>
<p class="sum">전국 공영도매시장 {r['item_count']}개 품목 중 <b class="t-up">{r['up_count']}개 오름</b>, <b class="t-down">{r['down_count']}개 내림</b>, 평균 <b class="t-{chg_cls(r['avg'])}">{chg_text(r['avg'], False)}</b>.
전 거래일과 같은 등급끼리 비교했어요.</p>
</header>
{mine_section(r)}
{movers}
<section id="items">
<div class="sec-h"><h2>품목별 시세</h2><p>품목을 누르면 등급별 값과 7일 흐름</p></div>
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
<details class="how panel"><summary>값을 이렇게 계산했어요</summary>
<div><b>등락은 품목마다 정한 기준 등급 하나로만 계산해요.</b>
여러 등급을 섞어 평균을 내면, 그날 좋은 등급이 많이 나왔을 뿐인데 값이 오른 것처럼 보이기 때문이에요.
가격은 포장 단위가 달라도 비교할 수 있게 kg당 가격으로 바꾼 뒤 기준 단위로 환산했어요.
"이상" 표시는 등급 값이 거꾸로 됐거나 하루 25% 넘게 움직인 품목이에요. 품목을 누르면 이유가 나와요.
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
    """카톡에 붙는 800x800 카드. 늘 밝은 색(흰 종이)으로 그립니다."""
    maxabs = max([abs(c["chg"]) for c in r["ranked"]] or [1]) or 1
    d = datetime.strptime(r["ymd"], "%Y-%m-%d")
    day_long = f"{d.month}월 {d.day}일 {WEEK[d.weekday()]}요일"

    def rows(lst, col):
        out = []
        for c in lst[:3]:
            out.append(f'<div style="display:grid;grid-template-columns:110px 1fr 92px;align-items:center;gap:12px;font-size:19px;height:38px;border-top:1px solid {LINE}">'
                       f'<b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:700">{e(c["name"].split("(")[0])}</b>'
                       f'<div style="height:5px;background:#F0F1EF"><div style="height:5px;width:{abs(c["chg"]) / maxabs * 100:.0f}%;background:{col}"></div></div>'
                       f'<b style="text-align:right;color:{col}">{chg_text(c["chg"])}</b></div>')
        return "".join(out) or f'<div style="font-size:17px;color:{MUTED};border-top:1px solid {LINE};padding-top:8px">없음</div>'

    mine = r.get("mine", [])[:5]
    tight = len(mine) > 3
    shown = r.get("by_volume", [c for c in r["cards"] if not c["missing"]])[:12 if mine else 24]
    nm_px, pr_px, h = (27, 31, 62) if tight else (30, 34, 76)
    mine_rows = "".join(
        f'<div style="display:grid;grid-template-columns:200px 1fr 190px;align-items:center;gap:14px;height:{h}px;border-top:{"0" if i == 0 else "1px solid " + LINE}">'
        f'<div style="display:flex;align-items:baseline;gap:10px;white-space:nowrap"><span style="font-family:\'Gowun Batang\',serif;font-size:{nm_px}px;font-weight:700">{e(m["name"])}</span>'
        f'<span style="font-size:15px;color:{MUTED}">{e(m["base"])} {m["unit_kg"]:g}kg</span></div>'
        f'<div style="display:flex;align-items:baseline;gap:14px"><span style="font-size:{pr_px}px;font-weight:700;letter-spacing:-.02em">{won(m["price"])}</span>'
        + (f'<span style="font-size:18px;color:{MUTED};white-space:nowrap">물량 적음</span></div>' if m["thin"] else
           f'<span style="font-size:20px;font-weight:700;color:{chg_color(m["chg"])};white-space:nowrap">{chg_text(m["chg"])}</span></div>')
        + f'<div style="text-align:right;font-size:15px;line-height:1.4;color:{MUTED}">'
        f'{("최고 " + e(m["best"]["market"]) + "<br><b style=\"font-size:18px;color:" + INK + "\">" + won(m["best"]["price"]) + "</b>") if m["best"] else ""}</div></div>'
        for i, m in enumerate(mine))
    mine_box = (f'<div style="display:flex;flex-direction:column">'
                f'<div style="font-size:16px;font-weight:700;color:{BRAND};margin-bottom:2px">내 품목</div>{mine_rows}</div>') if mine else ""
    tiles = []
    for c in shown:
        bg, fg = tone(c["chg"])
        tiles.append(f'<div style="height:56px;border-radius:3px;background:{bg};color:{fg};display:flex;flex-direction:column;align-items:center;justify-content:center">'
                     f'<b style="font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:110px">{e(c["name"].split("(")[0])}</b><span style="font-size:14px">{chg_text(c["chg"], False)}</span></div>')
    legend = "".join(f'<span style="width:14px;height:10px;background:{c}"></span>'
                     for c in ["#1A56B0", "#7FA3DC", "#C9D9F2", "#F6C9C9", "#E57373", "#C4241C"])
    flagged = f"이상거래 {len(r.get('flagged', []))}건은 보고서에서 원인을 볼 수 있어요" if r.get("flagged") else "품목별 같은 등급끼리 비교"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT}
<style>body{{margin:0}}</style></head><body>
<div id="card" style="width:800px;height:800px;box-sizing:border-box;background:{PAPER};padding:38px 42px 30px;display:flex;flex-direction:column;gap:20px;font-family:'IBM Plex Sans KR',sans-serif;color:{INK};word-break:keep-all;font-variant-numeric:tabular-nums">
<div style="display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px solid {INK};padding-bottom:16px">
<div><div style="font-size:19px;font-weight:500;color:{MUTED}">{e(day_long)}</div>
<div style="font-family:'Gowun Batang',serif;font-size:46px;font-weight:700;line-height:1.15;letter-spacing:-.01em">농산물 도매시세</div></div>
<div style="text-align:right;font-size:16px;line-height:1.55;color:{MUTED}">전국 공영도매시장 {r['item_count']}개 품목<br>
<b style="color:{UP}">{r['up_count']}개 오름</b>, <b style="color:{DOWN}">{r['down_count']}개 내림</b></div></div>
{mine_box}
<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:36px;{"" if mine else ""}">
<div><div style="font-size:16px;font-weight:700;color:{UP};margin-bottom:4px">많이 오른 품목</div>{rows(r['ups'], UP)}</div>
<div><div style="font-size:16px;font-weight:700;color:{DOWN};margin-bottom:4px">많이 내린 품목</div>{rows(r['downs'], DOWN)}</div></div>
<div style="display:{"none" if mine else "flex"};flex-direction:column;gap:8px">
<div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:16px">거래 많은 {len(shown)}개 품목</b>
<div style="display:flex;align-items:center;gap:4px;font-size:13px;color:{MUTED}">내림 {legend} 오름</div></div>
<div style="display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:5px">{''.join(tiles)}</div></div>
<div style="margin-top:auto;display:flex;justify-content:space-between;font-size:14px;color:{MUTED};border-top:1px solid {RULE};padding-top:12px">
<span>{flagged}</span><span>자료: 한국농수산식품유통공사</span></div>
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
