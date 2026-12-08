"""보고서 HTML(웹 리포트)과 카톡용 카드 이미지(800x800 PNG)를 만듭니다.

색과 글꼴은 BASE_CSS 한 곳에 모아 두었습니다. 속보(flash.py)도 같은 것을 씁니다.
웹 화면은 휴대폰 어두운 화면 설정을 따르고, 카드 PNG 는 늘 밝은 색으로 그립니다.
"""
import html
import json
import zlib
from datetime import datetime
from pathlib import Path

from .config import SITE_URL, CATS, MY
from .analyze import josa, _and

DOCS = Path(__file__).resolve().parent.parent / "docs"
# 카드 PNG(밝은 색 고정)에 쓰는 색. 웹 화면은 아래 CSS 변수(--up, --down)를 씁니다.
UP, DOWN, BRAND, INK, MUTED, PAPER = "#C4241C", "#1A56B0", "#1F5D3D", "#17251D", "#4F5D55", "#FFFFFF"
LINE, RULE = "#DCDEDA", "#B9BDB8"
WEEK = "월화수목금토일"

FONT = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gabarito:wght@800&display=swap">'
        '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">')


def e(s):
    return html.escape(str(s))


def won(v):
    return f"{round(v / 100) * 100:,.0f}원"


def chg_text(c, space=True):
    if c is None:
        return "비교 없음"
    if c == 0:
        return "변동 없음"
    arrow = "▲" if c > 0 else "▼"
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


def chip(c, big=False, dim=False):
    """등락 표시. dim 이면 물량 적음·이상거래라 색을 빼고 회색으로."""
    return f'<span class="chip {"flat" if dim else chg_cls(c)}{" big" if big else ""}">{chg_text(c)}</span>'


def date_label(ymd, short=False):
    d = datetime.strptime(ymd, "%Y-%m-%d")
    if short:
        return f"{d.month}.{d.day} {WEEK[d.weekday()]}"
    return f"{d.month}월 {d.day}일({WEEK[d.weekday()]})"


def ton(t):
    """톤 수를 읽기 쉽게: 1톤 이상은 '2,171톤', 미만은 '300kg'."""
    return f"{t:,.0f}톤" if t >= 10 else (f"{t:.1f}톤" if t >= 1 else f"{t * 1000:,.0f}kg")


def spec(c):
    return f"{c['base']} {c['unit_kg']:g}kg"


def spark_svg(c, small=False):
    pts = [p for _, p in c["spark"]]
    if len(pts) < 2:
        return "" if small else '<div class="nospark">기록이 쌓이면 7일 흐름이 보여요</div>'
    mn, mx = min(pts), max(pts)
    rng = (mx - mn) or 1
    n = len(pts)
    w, h = (64, 24) if small else (300, 80)
    xy = [(3 + i * ((w - 6) / (n - 1)), 3 + (1 - (p - mn) / rng) * (h - 6)) for i, p in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    lx, ly = xy[-1]
    label = f"{c['name']} 최근 {n}일 가격 흐름"
    dot = f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{2.5 if small else 3.5}" class="sdot"/>'
    return (f'<svg class="spark{" sm" if small else ""} {chg_cls(c["chg"])}" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}">'
            f'<polyline points="{line}" fill="none" stroke-width="{1.75 if small else 2}" stroke-linejoin="round" '
            f'stroke-linecap="round" vector-effect="non-scaling-stroke"/>{dot}</svg>'
            + ("" if small else f'<p class="spark-v">{date_label(c["spark"][0][0], True)} {won(pts[0])}에서 오늘 <b>{won(pts[-1])}</b>로. '
               f'그동안 가장 높을 때 {won(mx)}, 낮을 때 {won(mn)}.</p>'))


# 보고서와 속보가 함께 쓰는 색·글꼴·기본 모양. 앱 화면: 숲색 바탕 위 흰 카드, 아래 탭 막대.
# 보고서와 속보가 함께 쓰는 색·글꼴·기본 모양. 앱 화면: 숲색 바탕 위 흰 카드, 아래 탭 막대.
BASE_CSS = """
/* Hallmark · redesign: full · scope: app · theme: squeeze (dealt 2/3, palette and surfaces only; Korean faces swapped in) · shape: app screen
   critique: a phone app for one farm family; the signature is the my-crops board, white cards on a forest-green ground */
/* Hallmark · waive 26b · no control on these pages can be disabled · search, filter chips and links only */
:root{color-scheme:light;
 --g:#1F5D3D;--g2:#2A6B4A;--g3:#174B31;--on-g:#FFFFFF;--on-g-muted:#D3E6D9;
 --bg:#F2F4F2;--surface:#FFFFFF;--sunk:#F4F6F4;--ink:#17251D;--muted:#4F5D55;--faint:#6F7B74;--line:#E3E7E4;--rule:#C5CCC7;
 --brand:#1F5D3D;--brand-ink:#FFFFFF;--brand-soft:#E8F1EA;--brand-mid:#8FB89C;
 --focus:#E9A800;
 --up:#C4241C;--up-soft:#FBE9E7;--down:#1A56B0;--down-soft:#E6EEF9;--flat-soft:#EEEBE3;
 --warn:#865600;--warn-soft:#FBF0D9;--warn-line:#E7CF9C;
 --shadow-card:0 12px 28px -18px rgb(10 40 25 / .55);
 --font-display:"Gabarito","Pretendard Variable","Pretendard",-apple-system,"Apple SD Gothic Neo",system-ui,sans-serif;
 --font-body:"Pretendard Variable","Pretendard",-apple-system,"Apple SD Gothic Neo",system-ui,sans-serif;
 --radius-card:12px;--radius-control:8px;--radius-pill:999px;--dur-micro:90ms;--dur-short:160ms}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;
 --g:#0F2819;--g2:#183824;--g3:#0A1D12;--on-g:#EAF2EC;--on-g-muted:#AFC7B7;
 --bg:#0D1310;--surface:#18201B;--sunk:#202A24;--ink:#E9EFEA;--muted:#A9B5AD;--faint:#8A968E;--line:#26352C;--rule:#3A4B40;
 --brand:#9FD3AE;--brand-ink:#0F2819;--brand-soft:#1E3326;--brand-mid:#3F6B4E;
 --up:#FF7B71;--up-soft:#3A1D1B;--down:#8AB0F6;--down-soft:#1A2538;--flat-soft:#25302A;
 --warn:#EDB85E;--warn-soft:#33291A;--warn-line:#5A4622;--shadow-card:none}}
:root[data-theme="dark"]{color-scheme:dark;
 --g:#0F2819;--g2:#183824;--g3:#0A1D12;--on-g:#EAF2EC;--on-g-muted:#AFC7B7;
 --bg:#0D1310;--surface:#18201B;--sunk:#202A24;--ink:#E9EFEA;--muted:#A9B5AD;--faint:#8A968E;--line:#26352C;--rule:#3A4B40;
 --brand:#9FD3AE;--brand-ink:#0F2819;--brand-soft:#1E3326;--brand-mid:#3F6B4E;
 --up:#FF7B71;--up-soft:#3A1D1B;--down:#8AB0F6;--down-soft:#1A2538;--flat-soft:#25302A;
 --warn:#EDB85E;--warn-soft:#33291A;--warn-line:#5A4622;--shadow-card:none}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;overflow-x:clip}
body{margin:0;overflow-x:clip;background:var(--bg);color:var(--ink);font-family:var(--font-body);font-size:17px;line-height:1.55;
 word-break:keep-all;overflow-wrap:anywhere;padding-bottom:calc(80px + env(safe-area-inset-bottom))}
a{color:var(--brand)}
h1,h2,h3{margin:0;font-family:var(--font-display);font-weight:800;letter-spacing:-.02em;line-height:1.2;text-wrap:balance;min-width:0;overflow-wrap:break-word}
p{margin:0}
.num,b{font-variant-numeric:tabular-nums}
.muted{color:var(--muted)}
.fig{font-family:var(--font-display);font-weight:800;letter-spacing:-.03em;font-variant-numeric:lining-nums tabular-nums}
.chip{display:inline-flex;align-items:center;font-size:16px;font-weight:700;white-space:nowrap;font-variant-numeric:tabular-nums}
.chip.big{font-size:20px}
.chip.up{color:var(--up)}
.chip.down{color:var(--down)}
.chip.flat{color:var(--muted)}
.t-up{color:var(--up)}.t-down{color:var(--down)}.t-flat{color:var(--muted)}
.badge{display:inline-block;font-size:14px;font-weight:700;border-radius:6px;padding:0 8px;line-height:24px;white-space:nowrap;vertical-align:middle}
.badge.warn{color:var(--warn);background:transparent;padding:0}
.badge.thin{color:var(--muted);background:transparent;padding:0}
.badge.mine{color:var(--brand-ink);background:var(--brand)}
.card,.panel{background:var(--surface);color:var(--ink);border-radius:var(--radius-card);padding:20px;border:1px solid var(--line)}
.rt{width:100%;border-collapse:collapse;font-size:15px;font-variant-numeric:tabular-nums}
.rt th,.rt td{padding:8px 4px;border-bottom:1px solid var(--line);text-align:left}
.rt th{font-size:14px;font-weight:500;color:var(--muted)}
.rt .r{text-align:right}
.sec-h{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 12px;margin:0 4px 12px;color:var(--ink)}
.sec-h h2{font-size:22px;white-space:nowrap}
.sec-h p{font-size:14px;color:var(--muted)}
.spark{display:block;width:100%;max-width:340px;height:80px}
.spark-v{font-size:15px;color:var(--muted);max-width:340px;font-variant-numeric:tabular-nums;margin-top:4px}
.spark.sm{width:64px;height:24px}
.spark polyline{stroke:var(--faint)}
.spark .sdot{fill:var(--muted)}.spark.up .sdot{fill:var(--up)}.spark.down .sdot{fill:var(--down)}
.nospark{font-size:14px;color:var(--muted);padding:8px 0}
details>summary{cursor:pointer}
details>summary::-webkit-details-marker{display:none}
a:focus-visible,button:focus-visible,summary:focus-visible,input:focus-visible{outline:3px solid var(--focus);outline-offset:2px;border-radius:12px;transition:none}
.appbar{position:sticky;top:0;z-index:10;background:var(--g);color:var(--on-g)}
.appbar .in{max-width:760px;margin:0 auto;padding:4px 16px 0;display:flex;flex-direction:column}
.appbar .ttl{display:flex;align-items:center;justify-content:space-between;min-height:44px;gap:12px}
.appbar .ttl b{font-family:var(--font-display);font-size:20px;font-weight:800;letter-spacing:-.02em}
.appbar .ttl span{font-size:15px;color:var(--on-g-muted)}
.seg{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;margin:0 -8px}
.seg a{flex:none;min-height:44px;display:flex;align-items:center;padding:0 8px;color:var(--on-g-muted);border-bottom:3px solid transparent;
 font-size:16px;font-weight:700;text-decoration:none;transition:color var(--dur-short),border-color var(--dur-short)}
.seg a:hover{color:var(--on-g)}
.seg a.on{color:var(--on-g);border-bottom-color:var(--on-g)}
.seg a:active{transform:translateY(1px)}
.tabbar{position:fixed;left:0;right:0;bottom:0;z-index:20;background:var(--surface);border-top:1px solid var(--line);padding-bottom:env(safe-area-inset-bottom)}
.tabbar .in{max-width:760px;margin:0 auto;display:grid;grid-template-columns:1fr 1fr}
.tabbar a{min-height:64px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;font-size:16px;font-weight:700;color:var(--muted);text-decoration:none;border-top:3px solid transparent}
.tabbar a svg{width:24px;height:24px}
.tabbar a[aria-current=page]{color:var(--brand);border-top-color:var(--brand)}
.tabbar a:active{transform:translateY(1px)}
.wrap{max-width:760px;margin:0 auto;padding:8px 16px 40px;display:flex;flex-direction:column;gap:32px}
section{scroll-margin-top:120px}
footer{font-size:14px;line-height:1.7;color:var(--muted);padding:0 4px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""

CSS = BASE_CSS + """
.head{background:var(--g);color:var(--on-g);display:flex;flex-direction:column;gap:12px;margin:-8px -16px 0;padding:16px 20px 24px;border-radius:0 0 var(--radius-card) var(--radius-card)}
.head h1{font-size:26px;line-height:1.35}
.head .lead{font-size:16px;color:var(--on-g-muted)}
.head .sub{font-size:14px;color:var(--on-g-muted)}
.mine{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,330px),1fr));gap:12px}
.mi{display:flex;flex-direction:column;gap:12px;min-width:0}
.mi .hd{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.mi h3{font-size:22px}
.mi .sp{font-size:15px;color:var(--muted)}
.mi .hd .badges{margin-left:auto;display:flex;gap:4px}
.mi .pr{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.mi .pr .fig{font-size:36px;line-height:1.05}
.mi .lbl{font-size:14px;color:var(--muted);margin-bottom:-8px}
.mi.thin .pr .fig{font-size:26px;color:var(--muted)}
.kv{display:flex;flex-direction:column;border-top:1px solid var(--line)}
.kv div{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:8px 0;border-bottom:1px solid var(--line);font-size:16px}
.kv div span{color:var(--muted);font-size:15px}
.kv div b{font-weight:700;text-align:right}
.kv .net b{color:var(--ink)}
.mi .org strong{color:var(--brand)}
.mi .note{font-size:15px;color:var(--ink);border-top:1px solid var(--line);padding-top:12px}.mi .note b{color:var(--warn)}
.mi .say{font-size:15px;color:var(--muted)}
.mi .opts>summary,.allrank>summary,.how>summary,.alerts-d>summary{list-style:none;min-height:44px;display:flex;align-items:center;justify-content:space-between;font-size:15px;font-weight:700;color:var(--brand)}
.mi .opts>summary::after,.allrank>summary::after,.how>summary::after,.alerts-d>summary::after{content:"";width:9px;height:9px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(45deg) translateY(-3px);margin-right:4px}
.mi .opts[open]>summary::after,.allrank[open]>summary::after,.how[open]>summary::after,.alerts-d[open]>summary::after{transform:rotate(225deg)}
.mi .opts div{display:flex;justify-content:space-between;font-size:15px;padding:8px 0;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}
.off{font-size:14px;color:var(--muted);margin:12px 4px 0}
.small{font-size:14px;color:var(--muted);margin:8px 4px 0}
.movers{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:16px 32px}
.movers h3{font-size:17px;margin-bottom:4px}
.mv{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:12px;padding:8px 0;border-top:1px solid var(--line)}
.mv .nm{display:flex;flex-direction:column;line-height:1.35;min-width:0}
.mv .nm b{font-size:16px;font-weight:700}
.mv .nm span{font-size:15px;color:var(--muted)}
.mv .bar{display:none}
.allrank{margin-top:8px;border-top:1px solid var(--line)}
.rank{display:grid;grid-template-columns:88px minmax(0,1fr) 72px;align-items:center;gap:8px;min-height:32px;font-size:14px}
.rank .half{flex:1 1 0;display:flex;align-items:center;height:20px}
.rank .half.l{justify-content:flex-end;border-right:1px solid var(--rule)}
.rank .half i{display:block;height:10px}
.rank .half i.cut{background-image:linear-gradient(135deg,transparent 40%,var(--surface) 40%,var(--surface) 60%,transparent 60%)!important;background-size:8px 8px}
.tools{display:flex;flex-direction:column;gap:12px;margin-bottom:12px}
.search{display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--rule);border-radius:var(--radius-control);scroll-margin-top:140px;padding:0 16px;height:52px;color:var(--muted)}
.search input{flex:1;min-width:0;border:0;background:transparent;font:inherit;font-size:17px;color:var(--ink);outline:none;height:100%}
.tabs{display:flex;gap:4px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;align-items:center;border-bottom:1px solid var(--line)}
.tabs button,.ghost{flex:none;min-height:44px;padding:0 12px;font:inherit;font-size:16px;font-weight:700;border-radius:0;cursor:pointer;
 border:0;border-bottom:3px solid transparent;background:transparent;color:var(--muted);transition:color var(--dur-short)}
.tabs button:hover{color:var(--ink)}
.tabs button:active,.ghost:active{transform:translateY(1px)}
.tabs button[aria-pressed=true]{border-bottom-color:var(--brand);color:var(--ink)}
.tabs .ghost{background:transparent;border-color:transparent;color:var(--brand);text-decoration:underline;text-underline-offset:4px;margin-left:auto}
.list{background:var(--surface);border-radius:var(--radius-card);overflow:hidden;border:1px solid var(--line)}
.item{border-top:1px solid var(--line);scroll-margin-top:120px}
.item:first-child{border-top:0}
.item>summary{list-style:none;display:grid;grid-template-columns:minmax(0,1fr) 64px auto 12px;align-items:center;gap:12px;padding:12px 16px 12px 20px;min-height:64px;transition:background-color var(--dur-short)}
.item>summary::after{content:"";width:8px;height:8px;border-right:2px solid var(--faint);border-bottom:2px solid var(--faint);transform:rotate(-45deg)}
.item[open]>summary::after{transform:rotate(45deg)}
.item>summary:hover,.item[open]>summary{background:var(--sunk)}
.item>summary:active{background:var(--line)}
.item .nm{display:flex;flex-direction:column;min-width:0;line-height:1.35}
.item .nm b{font-size:17px;font-weight:700;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.item .nm span{font-size:15px;color:var(--muted)}
.item .pr{display:flex;flex-direction:column;align-items:flex-end;gap:2px;min-width:88px}
.item .pr b{font-family:var(--font-display);font-size:18px;font-weight:800;letter-spacing:-.02em}
.item .pr .chip{font-size:15px}
.body{padding:8px 20px 20px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:20px 28px;background:var(--sunk)}
.body h3{margin:0 0 8px;font-size:15px;font-weight:700}
.body .k{font-size:15px;color:var(--muted);margin:4px 0 0}
.lrow{display:grid;grid-template-columns:56px minmax(0,1fr) 84px;align-items:center;gap:8px;font-size:15px;min-height:28px}
.lrow .track{height:8px;background:var(--line);border-radius:4px;overflow:hidden}
.lrow .track i{display:block;height:100%;border-radius:4px;background:var(--brand-mid)}
.lrow.base .track i{background:var(--brand)}
.lrow.base span:first-child{color:var(--brand);font-weight:700}
.lrow.flag span:first-child{color:var(--warn);font-weight:700}
.lrow span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.facts{display:flex;flex-direction:column;gap:8px;font-size:15px;line-height:1.55}
.facts b{font-size:15px}
.alert{grid-column:1/-1;border-top:1px solid var(--line);padding-top:12px;font-size:15px;line-height:1.65}.alert>b{color:var(--warn)}
.alert>b{color:var(--warn)}
.alert ul{margin:8px 0 0;padding-left:20px}
.empty{padding:24px 16px;text-align:center;color:var(--muted);font-size:15px;display:none}
.alist{display:flex;flex-direction:column}
.aitem{display:grid;grid-template-columns:88px minmax(0,1fr);gap:12px;font-size:15px;line-height:1.6;border-top:1px solid var(--line);padding:8px 0}
.aitem:first-child{border-top:0;padding-top:0}
.aitem a{font-weight:700;color:var(--ink);display:flex;align-items:flex-start;min-height:44px;text-underline-offset:4px}
.kind{display:inline-block;font-size:14px;font-weight:700;color:var(--warn);margin-right:8px}
.mrow{display:grid;grid-template-columns:76px minmax(0,1fr) 92px;align-items:center;gap:12px;font-size:16px;min-height:40px}
.mrow .tr{height:16px;background:var(--sunk);border-radius:8px;overflow:hidden}
.mrow .tr i{display:block;height:100%;border-radius:8px;background:var(--brand-mid)}
.mrow.my .tr i{background:var(--brand)}
.mrow.my span:first-child{font-weight:700;color:var(--brand)}
.mine-tag{font-size:14px;font-weight:700;color:var(--brand)}
.mrow span:last-child{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
.lede{font-size:15px;margin:0 0 12px}
.mi .lbl2{font-size:14px;color:var(--muted);margin-bottom:4px}
.mbars{display:flex;flex-direction:column}
.mb{display:grid;grid-template-columns:72px minmax(0,1fr) auto;align-items:center;gap:12px;min-height:40px;font-size:16px}
.mb .tr{height:10px;background:var(--sunk);border-radius:5px;overflow:hidden}
.mb .tr i{display:block;height:100%;border-radius:5px;background:var(--brand-mid)}
.mb.best .tr i{background:var(--brand)}
.mb.best span:first-child{font-weight:700}
.mb>span:last-child{text-align:right;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.mb small{display:block;font-size:14px;font-weight:400;color:var(--muted)}
.mb.few span:first-child,.mb.few>span:last-child{color:var(--muted)}
.mi .memo{font-size:17px;line-height:1.6}
.mi .org{font-size:16px;line-height:1.65;border-top:1px solid var(--line);padding-top:12px}
.mi .org strong{color:var(--brand)}
.mi .org span{display:block;font-size:15px;color:var(--muted)}
.thinlist{margin-top:12px;padding:16px 20px}
.thinlist h3{font-size:17px;margin-bottom:4px}
.thinlist ul{list-style:none;margin:0;padding:0}
.thinlist li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;padding:12px 0;border-top:1px solid var(--line);align-items:baseline}
.thinlist li p{grid-column:1/-1;font-size:15px;color:var(--muted)}
.thinlist .v{display:flex;gap:8px;align-items:baseline}
.thinlist .sp{font-size:15px;color:var(--muted)}
.mood{font-size:16px;color:var(--on-g-muted)}
.mood b{color:var(--on-g)}
.dnav{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:48px}
.dnav a,.dnav span.nav-off{width:48px;height:48px;display:flex;align-items:center;justify-content:center;border-radius:8px;color:var(--on-g);text-decoration:none}
.dnav span.nav-off{opacity:.35}
.dnav a:hover{background:var(--g3)}
.dnav b{font-size:17px;font-weight:700}
.dnav svg{width:22px;height:22px}

.callout{font-size:16px;border-top:1px solid var(--line);padding-top:12px;margin-top:12px}
.how div{font-size:15px;line-height:1.75;padding-top:4px}
@media (max-width:520px){
 .head h1{font-size:22px}
 .mi .pr .fig{font-size:32px}
 .item>summary{grid-template-columns:minmax(0,1fr) auto 12px;padding:12px 16px}
 .item .spark.sm{display:none}
 .body{padding:8px 16px 20px}
}
"""


def _pct(v):
    return "기록 없음" if v is None else (f"+{v:.0f}%" if v >= 0 else f"{v:.0f}%")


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
    return f'<div class="facts"><h3>거래 구성</h3>{body}</div>' if body else ""


def mine_line(r):
    """맨 위 제목: 물량이 넉넉한 내 품목의 등락을 한 문장으로."""
    parts, odd = [], []
    for m in r.get("mine", []):
        if m["thin"] or m["chg"] is None:
            continue
        if m["notes"]:
            odd.append(m["name"])
            continue
        if m["chg"] == 0:
            parts.append(f'{m["name"]} {won(m["price"])}로 그대로')
        else:
            parts.append(f'{josa(m["name"], "은", "는")} {abs(m["chg"]):.1f}% {"올라" if m["chg"] > 0 else "내려"} {won(m["price"])}')
    out = (", ".join(parts[:3]) + ".") if parts else ""
    if odd:
        out += f' {josa(_and(odd[:2]), "은", "는")} 거래가 고르지 않아 아래에서 확인하세요.'
    return out.strip()


def mine_section(r):
    """내 품목. 물량이 넉넉한 품목은 큰 카드(시장별 막대, 하동산 비교), 물량 적은 품목은 아래에 한 줄씩."""
    if not r.get("mine") and not r.get("mine_off"):
        return ""
    fee = r.get("fee") or 0
    cost = f"수수료 {fee * 100:g}%" + ("와 운송비" if r.get("has_freight") else "")
    origin_nm = r.get("my_origin") or "내 산지"
    full, small = [], []
    for m in r["mine"]:
        u = m["unit_kg"]
        if m["thin"]:
            small.append(f'<li><div><b>{e(m["name"])}</b> <span class="sp">{e(m["base"])} {u:g}kg</span></div>'
                         f'<div class="v"><b>{won(m["price"])}</b><span class="chip flat">{chg_text(m["chg"])}</span></div>'
                         f'<p>기준 등급 거래가 {ton(m.get("volume_t") or 0)}뿐이라 참고만 하세요.</p></li>')
            continue
        opts = m["options"]
        bars = ""
        if opts:
            main = [o for o in opts if not o["few"]]
            few = [o for o in opts if o["few"]]
            top = max([o["price"] for o in main] or [1]) or 1
            bars = "".join(
                f'<div class="mb{" few" if o["few"] else ""}{" best" if m["best"] and o is m["best"] else ""}"><span>{e(o["market"])}</span>'
                f'<div class="tr"><i style="width:{min(o["price"] / top, 1) * 100:.0f}%"></i></div>'
                f'<span>{won(o["price"])}</span></div>'
                for o in main[:4])
            fewl = (f'<p class="lbl2">물량이 적어 참고만: ' + ", ".join(f'{e(o["market"])} {won(o["price"])} ({ton(o["kg"] / 1000)})' for o in few[:3]) + '</p>') if few else ""
            bars = f'<div class="mbars"><p class="lbl2">내가 보내는 시장 기준 등급 {u:g}kg 값</p>{bars}{fewl}</div>'
        best = ""
        main_n = len([o for o in opts if not o["few"]])
        if m["best"]:
            b = m["best"]
            if main_n == 1:
                head = f'내 시장 중 거래된 곳은 <b>{e(b["market"])}</b> 한 곳, <b>{won(b["price"])}</b>.'
            else:
                head = f'내 시장 중 경락가가 가장 높은 곳은 <b>{e(b["market"])} {won(b["price"])}</b>.'
            if r.get("has_freight"):
                tail = f' {e(cost)} 빼면 <b>{won(b["net"])}</b> 남아요.'
            else:
                tail = f' 수수료 {fee * 100:g}%만 빼면 <b>{won(b["net"])}</b>이고, 운송비는 아직 안 뺐어요.'
                second = next((o for o in opts if not o["few"] and o is not b), None)
                if second and b["price"] > second["price"]:
                    tail += (f' {e(josa(b["market"], "이", "가"))} {e(second["market"])}보다 {won(b["price"] - second["price"])} 높아요. '
                             f'운송비 차이가 이보다 크면 {e(josa(second["market"], "이", "가"))} 나아요.')
            best = f'<p class="memo">{head}{tail}</p>'
        vp = m.get("vol_prev")
        if vp is not None and abs(vp) >= 50:
            best += (f'<p class="say">물량이 전 거래일보다 {abs(vp):.0f}% {"줄어든" if vp < 0 else "늘어난"} 날 값이에요. '
                     f'다음 거래일 값도 같이 보고 판단하세요.</p>')
        org = ""
        o = m.get("origin")
        if o:
            nat = o["per_kg"] / (1 + o["prem"] / 100)
            diff = (o["per_kg"] - nat) * u
            word = "비싸요" if diff >= 0 else "싸요"
            few_o = o["kg"] < (m.get("thin_kg") or 1000)
            org = (f'<p class="org"><strong>{e(origin_nm)}산</strong> {u:g}kg <b>{won(o["per_kg"] * u)}</b>, '
                   f'같은 날 전국 모든 등급 평균 {won(nat * u)}보다 <b>{won(abs(diff))} {word}</b>({abs(o["prem"]):.0f}%). '
                   f'<span>등급을 가리지 않은 값이라 위 기준 등급 값과 바로 비교하면 안 돼요. '
                   f'{ton(o["kg"] / 1000)} 거래{"뿐이라 참고만 하세요" if few_o else ""}.</span></p>')
        rt = (r.get("retail") or {}).get(m["name"])
        if rt:
            org += (f'<p class="say">마트 소매가 {won(rt["price"])}'
                    f'{" (" + e(rt["unit"]) + ")" if rt["unit"] else ""}, KAMIS {e(rt["day"])} 기준</p>')
        note = ""
        if m["notes"]:
            note = f'<p class="note"><b>확인 필요.</b> {e(m["notes"][0]["title"])}. 아래 품목 목록에서 이유를 볼 수 있어요.</p>'
        full.append(
            f'<article class="mi card"><div class="hd"><h3>{e(m["name"])}</h3><span class="sp">{e(m["base"])} 등급 {u:g}kg 전국 평균</span></div>'
            f'<div class="pr"><b class="fig">{won(m["price"])}</b>{chip(m["chg"], big=True, dim=bool(m["notes"]))}</div>'
            f'{best}{bars}{org}{note}</article>')
    small_html = (f'<div class="card thinlist"><h3>거래가 적은 내 품목</h3><ul>{"".join(small)}</ul></div>' if small else "")
    off = (f'<p class="off">오늘 거래가 없는 내 품목: {e(", ".join(r["mine_off"]))}</p>'
           if r.get("mine_off") else "")
    return (f'<section id="mine"><div class="sec-h"><h2>내 품목</h2><p>기준 등급, 전 거래일과 비교</p></div>'
            f'<div class="mine">{"".join(full)}</div>{small_html}{off}'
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
            f'<div class="card"><table class="rt"><tr><th>품목</th><th class="r">소매가</th><th>단위</th><th class="r">한 달 전</th></tr>{rows}</table>'
            f'<p class="muted lede" style="margin:12px 0 0">자료: KAMIS 농산물유통정보 소매가격. 도매가와 단위가 달라요.</p></div></section>')


# 검색 때 같이 찾을 다른 이름 (예: '알밤'으로 찾아도 밤이 나오게)
ALIAS = {"밤": ["알밤", "옥광"], "대봉감": ["대봉", "감", "홍시"], "곶감": ["감", "반건시", "건시"],
         "건고사리": ["고사리"], "생고사리": ["고사리"], "매실": ["청매실", "황매실"]}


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
    badges = ('<span class="badge warn">확인 필요</span>' if c.get("notes") else "") + \
             ('<span class="badge thin">물량 적음</span>' if c.get("thin") else "")
    return (
        f'<details class="item" id="{_item_id(c)}" data-cat="{e(c["cat"])}" data-name="{e(" ".join(dict.fromkeys([c["name"], c.get("mid") or "", c.get("small") or "", *ALIAS.get(c["name"], [])])))}">'
        f'<summary>'
        f'<span class="nm"><b>{e(c["name"])}{" <small class=mine-tag>내 품목</small>" if c["name"] in MY.get("items", []) else ""}{badges}</b><span>{e(spec(c))}, {ton(c["volume_t"])}</span></span>'
        f'{spark_svg(c, small=True) or "<span></span>"}'
        f'<span class="pr"><b>{won(c["price"])}</b>{chip(c["chg"], dim=bool(c.get("thin") or c.get("notes")))}</span></summary>'
        f'<div class="body"><div><h3>최근 흐름</h3>{spark_svg(c)}<p class="k">kg당 {won(c["per_kg"])}, 기준 등급 거래 {ton(c["volume_t"])}</p>{hl}</div>'
        f'<div><h3>등급별 가격 ({c["unit_kg"]:g}kg)</h3>{ladder}</div>'
        f'{facts_html(c)}{alert}</div></details>')


def report_html(r):
    def mover(c, maxabs):
        cls = chg_cls(c["chg"])
        odd = bool(c.get("notes"))
        if odd:
            cls = "flat"
        return (f'<div class="mv"><span class="nm"><b>{e(c["name"])}{" <span class=\"badge warn\">확인 필요</span>" if odd else ""}</b><span>{e(spec(c))}, {won(c["price"])}</span></span>'
                f'<span class="bar"><i style="width:{abs(c["chg"]) / maxabs * 100:.0f}%;background:var(--{"faint" if odd else cls})"></i></span>'
                f'<span class="pc t-{cls}">{chg_text(c["chg"])}</span></div>')

    maxabs = max([abs(c["chg"]) for c in r["ranked"]] or [1]) or 1
    ups = "".join(mover(c, maxabs) for c in r["ups"][:5]) or '<p class="muted">오른 품목 없음</p>'
    downs = "".join(mover(c, maxabs) for c in r["downs"][:5]) or '<p class="muted">내린 품목 없음</p>'

    def rank_row(c):
        clip = 30   # 큰 값 하나에 눈금이 맞춰져 작은 막대가 점이 되지 않게 ±30%에서 자릅니다
        w = min(abs(c["chg"]), clip) / min(maxabs, clip) * 100
        cut = ' class="cut"' if abs(c["chg"]) > clip else ""
        neg = f'<i{cut} style="width:{w:.1f}%;background:var(--down);border-radius:3px 0 0 3px"></i>' if c["chg"] < 0 else ""
        pos = f'<i{cut} style="width:{w:.1f}%;background:var(--up);border-radius:0 3px 3px 0"></i>' if c["chg"] > 0 else ""
        return (f'<div class="rank"><b>{e(c["name"])}</b>'
                f'<div style="display:flex"><div class="half l">{neg}</div><div class="half">{pos}</div></div>'
                f'<span class="t-{chg_cls(c["chg"])}" style="text-align:right;font-weight:700">{chg_text(c["chg"])}</span></div>')

    all_rank = ""
    if r["ranked"]:
        all_rank = (f'<details class="allrank"><summary>{len(r["ranked"])}개 품목 순위 모두 보기</summary>'
                    f'{"".join(map(rank_row, r["ranked"]))}</details>')
    movers = (f'<section id="rank"><div class="sec-h"><h2>많이 움직인 품목</h2><p>물량 적은 {r.get("thin_count", 0)}개 제외</p></div>'
              f'<div class="card"><div class="movers"><div><h3>오른 품목</h3>{ups}</div>'
              f'<div><h3>내린 품목</h3>{downs}</div></div>{all_rank}</div></section>') if r["ranked"] else \
        '<section id="rank"><div class="card muted">전 거래일 기록이 쌓이면 등락 순위가 나와요.</div></section>'

    my = MY.get("items", [])
    cards = sorted([c for c in r["cards"] if not c["missing"]], key=lambda c: (c["name"] not in my, my.index(c["name"]) if c["name"] in my else 0))
    rows = "".join(item_row(c) for c in cards)

    feat = ""
    f = r["featured"]
    if f and f["markets"]:
        top = max(p for _, p, _ in f["markets"])
        mrows = "".join(
            f'<div class="mrow{" my" if m in MY.get("markets", []) else ""}"><span>{e(m)}</span><div class="tr"><i style="width:{p / top * 100:.1f}%"></i></div>'
            f'<span>{won(p)}</span></div>' for m, p, _ in f["markets"])
        gap = ""
        if len(f["markets"]) > 1:
            a, b = f["markets"][0], f["markets"][-1]
            gap = (f'<div class="callout">{e(josa(a[0], "이", "가"))} {e(b[0])}보다 {f["unit_kg"]:g}kg당 <b>{won(a[1] - b[1])}</b> 높아요.</div>')
        feat = (f'<section id="market"><div class="sec-h"><h2>{e(f["name"])} 시장별 값</h2><p>{e(spec(f))}</p></div>'
                f'<div class="card"><p class="muted lede">거래가 많은 시장만 골랐어요. 진한 막대가 내가 보내는 시장이에요.</p>{mrows}{gap}</div></section>')

    alerts = ""
    if r.get("flagged"):
        arows = "".join(
            f'<div class="aitem"><a href="#{_item_id(c)}" data-open="{_item_id(c)}">{e(c["name"])}</a><div>' + "<br>".join(
                f'<span class="kind">{e(n["kind"])}</span>{e(n["title"])}' for n in c["notes"]) + '</div></div>'
            for c in r["flagged"])
        alerts = (f'<section id="alerts"><div class="sec-h"><h2>이상거래</h2><p>품목 이름을 누르면 원인</p></div>'
                  f'<details class="card alerts-d"><summary>이상거래가 있는 {len(r["flagged"])}개 품목 보기</summary><p class="muted lede">낮은 등급이 더 비싸거나, 하루 25% 넘게 움직였거나, 한 시장만 값이 튄 품목이에요.</p>'
                  f'<div class="alist">{arows}</div></details></section>')

    tab_btns = '<button type="button" aria-pressed="true" data-f="전체">전체</button>' + "".join(
        f'<button type="button" aria-pressed="false" data-f="{e(cat)}">{e(cat)}</button>'
        for cat in sorted(CATS, key=lambda x: x != "특작") if any(c["cat"] == cat for c in cards))   # 내 품목이 있는 특작을 앞에
    off_html = (f'<p class="off">오늘 거래가 없는 품목: {e(", ".join(r["off"]))}</p>' if r.get("off") else "")
    nav = (('<a href="#mine">내 품목</a>' if r.get("mine") else "") + '<a href="#rank">등락</a><a href="#items">전체 품목</a>'
           + ('<a href="#alerts">이상거래</a>' if alerts else "") + ('<a href="#market">시장별</a>' if feat else "") + ('<a href="#retail">소매가</a>' if r.get("retail") else ""))
    d = datetime.strptime(r["ymd"], "%Y-%m-%d")
    day_long = f"{d.month}월 {d.day}일 {WEEK[d.weekday()]}요일"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#1F5D3D">
<title>{e(date_label(r['ymd']))} 농산물 시세</title>
<meta name="description" content="{e(r['headline'])}">
{FONT}<style>{CSS}</style></head>
<body>
<header class="appbar"><div class="in">
<div class="dnav" data-ymd="{r['ymd']}" data-base="days/">
<span class="nav-off" data-dir="-1" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg></span>
<b>{e(date_label(r['ymd']))} 경매 결과</b>
<span class="nav-off" data-dir="1" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg></span></div>
<nav class="seg" aria-label="바로가기">{nav}</nav></div></header>
<main class="wrap">
<header class="head">
<h1>{e(mine_line(r) or r['headline'])}</h1>
{('<p class="lead">' + e(r['headline']) + '</p>') if mine_line(r) else ''}
<p class="mood">시장 분위기: 전국 공영도매시장 {r['item_count']}개 품목 중 <b>{r['up_count']}개 오름</b>, <b>{r['down_count']}개 내림</b>. 같은 등급끼리 전 거래일과 비교했어요.</p>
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
<details class="how card"><summary>값을 이렇게 계산했어요</summary>
<div><b>등락은 품목마다 정한 기준 등급 하나로만 계산해요.</b>
여러 등급을 섞어 평균을 내면, 그날 좋은 등급이 많이 나왔을 뿐인데 값이 오른 것처럼 보이기 때문이에요.
가격은 포장 단위가 달라도 비교할 수 있게 kg당 가격으로 바꾼 뒤 기준 단위로 환산했어요.
"이상" 표시는 등급 값이 거꾸로 됐거나 하루 25% 넘게 움직인 품목이에요. 품목을 누르면 이유가 나와요.
기준 등급 거래가 1톤(건고사리 100kg, 생고사리 300kg, 곶감 500kg) 미만이면 "물량 적음"으로 표시하고 등락 순위에서 뺐어요.</div></details>
<footer>출처: 한국농수산식품유통공사 전국 공영도매시장 정산정보 (공공데이터포털)<br>
도매시장 경락 가격이라 소매 가격과는 달라요. 전날 정산이 다 들어오면 아침에 자동으로 바뀝니다.</footer>
</main>
<nav class="tabbar" aria-label="화면 바꾸기"><div class="in">
<a href="index.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>정산 보고서</a>
<a href="flash.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/></svg>오늘 경매 속보</a>
</div></nav>
<script>
(function(){{
var seg=[].slice.call(document.querySelectorAll('.seg a'));if('IntersectionObserver' in window&&seg.length){{var io=new IntersectionObserver(function(es){{es.forEach(function(x){{if(x.isIntersecting)seg.forEach(function(a){{a.classList.toggle('on',a.getAttribute('href')==='#'+x.target.id)}})}})}},{{rootMargin:'-45% 0px -50% 0px'}});seg.forEach(function(a){{var t=document.querySelector(a.getAttribute('href'));if(t)io.observe(t)}})}}
var dn=document.querySelector('.dnav');if(dn&&window.fetch){{fetch(dn.dataset.base+'list.json').then(function(r){{return r.json()}}).then(function(days){{
var i=days.indexOf(dn.dataset.ymd);[].slice.call(dn.querySelectorAll('[data-dir]')).forEach(function(el){{var t=days[i+parseInt(el.dataset.dir,10)];if(i<0||!t)return;
var a=document.createElement('a');a.href=dn.dataset.base+t+'.html';a.innerHTML=el.innerHTML;a.setAttribute('aria-label',(el.dataset.dir==='-1'?'이전 거래일 ':'다음 거래일 ')+t);el.replaceWith(a);}})}}).catch(function(){{}})}}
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

    allmine = r.get("mine", [])
    # 이상거래 없는 품목을 먼저, 그다음 물량 많은 순 (12월 대봉감처럼 주력 품목이 잘리지 않게)
    mine = sorted([m for m in allmine if not m["thin"]], key=lambda m: (bool(m["notes"]), -(m.get("volume_t") or 0)))[:5]
    thin = [m for m in allmine if m["thin"]]
    shown = r.get("by_volume", [c for c in r["cards"] if not c["missing"]])[:12 if mine else 24]
    pad = 18 if len(mine) <= 3 else 12 if len(mine) == 4 else 8
    num = "font-family:'Gabarito','Pretendard Variable',sans-serif;font-variant-numeric:tabular-nums"

    def money(v, size):
        """숫자는 Gabarito, '원'은 본문 글꼴로 작게."""
        return (f'<span style="white-space:nowrap"><span style="{num};font-size:{size}px;font-weight:800;letter-spacing:-.02em">{won(v)[:-1]}</span>'
                f'<span style="font-size:{size * .62:.0f}px;font-weight:700;margin-left:2px">원</span></span>')

    def right(m):
        """오른쪽 칸: 하동산 값이 있으면 하동산, 없으면 내 시장 최고."""
        o = m.get("origin")
        if o:
            return (f'<div style="font-size:20px;color:{MUTED}">{e(r.get("my_origin") or "내 산지")}산 (모든 등급)</div>'
                    f'<div>{money(o["per_kg"] * m["unit_kg"], 32)}</div>')
        if m["best"]:
            return (f'<div style="font-size:20px;color:{MUTED}">내 시장 최고 {e(m["best"]["market"])}</div>'
                    f'<div>{money(m["best"]["price"], 32)}</div>')
        return ""
    mine_rows = "".join(
        f'<div style="display:grid;grid-template-columns:minmax(0,1fr) 230px;align-items:center;gap:16px;padding:{pad}px 0;line-height:1.15;border-top:{"0" if i == 0 else "1px solid " + LINE}">'
        f'<div><div style="display:flex;align-items:baseline;gap:12px;white-space:nowrap"><span style="font-size:{30 if len(mine) == 5 else 34}px;font-weight:800">{e(m["name"])}</span>'
        f'<span style="font-size:20px;color:{MUTED}">{e(m["base"])} {m["unit_kg"]:g}kg</span></div>'
        f'<div style="display:flex;align-items:baseline;gap:16px;white-space:nowrap">{money(m["price"], 40 if len(mine) == 5 else 44)}'
        + (f'<span style="font-size:24px;font-weight:700;color:{MUTED}">{chg_text(m["chg"])} 확인 필요</span>' if m["notes"] else
           f'<span style="font-size:30px;font-weight:700;color:{chg_color(m["chg"])}">{chg_text(m["chg"])}</span>')
        + '</div></div>'
        f'<div style="text-align:right;line-height:1.25">{right(m)}</div></div>'
        for i, m in enumerate(mine))
    thin_line = (f'<div style="font-size:20px;color:{MUTED};border-top:1px solid {LINE};padding-top:12px">물량 적음: '
                 + ", ".join(f'{e(m["name"])} {won(m["price"])}' for m in thin) + '</div>') if thin else ""
    mine_box = (f'<div style="display:flex;flex-direction:column">'
                f'<div style="font-size:20px;font-weight:700;color:{BRAND};margin-bottom:4px">내 품목, 전 거래일과 비교</div>{mine_rows}{thin_line}</div>') if (mine or thin) else ""
    tiles = []
    for c in shown:
        bg, fg = tone(c["chg"])
        tiles.append(f'<div style="height:56px;border-radius:3px;background:{bg};color:{fg};display:flex;flex-direction:column;align-items:center;justify-content:center">'
                     f'<b style="font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:110px">{e(c["name"].split("(")[0])}</b><span style="font-size:14px">{chg_text(c["chg"], False)}</span></div>')
    legend = "".join(f'<span style="width:14px;height:10px;background:{c}"></span>'
                     for c in ["#1A56B0", "#7FA3DC", "#C9D9F2", "#F6C9C9", "#E57373", "#C4241C"])
    flagged = "같은 등급끼리 전 거래일과 비교"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT}
<style>body{{margin:0}}</style></head><body>
<div id="card" style="width:800px;height:800px;box-sizing:border-box;background:{PAPER};padding:38px 42px 30px;display:flex;flex-direction:column;gap:20px;font-family:'Pretendard Variable',Pretendard,sans-serif;color:{INK};word-break:keep-all;font-variant-numeric:tabular-nums">
<div style="display:flex;justify-content:space-between;align-items:center;background:{BRAND};color:#FFFFFF;margin:-38px -42px 0;padding:24px 42px">
<div style="font-size:38px;font-weight:800;letter-spacing:-.02em">{e(day_long)} 경매</div>
<div style="text-align:right;font-size:20px;color:#E3EFE6">{r['up_count']}개 오름, {r['down_count']}개 내림</div></div>
{mine_box}
<div style="display:{"none" if mine else "grid"};grid-template-columns:repeat(2,minmax(0,1fr));gap:36px">
<div><div style="font-size:16px;font-weight:700;color:{UP};margin-bottom:4px">많이 오른 품목</div>{rows(r['ups'], UP)}</div>
<div><div style="font-size:16px;font-weight:700;color:{DOWN};margin-bottom:4px">많이 내린 품목</div>{rows(r['downs'], DOWN)}</div></div>
<div style="display:{"none" if mine else "flex"};flex-direction:column;gap:8px">
<div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:16px">거래 많은 {len(shown)}개 품목</b>
<div style="display:flex;align-items:center;gap:4px;font-size:13px;color:{MUTED}">내림 {legend} 오름</div></div>
<div style="display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:5px">{''.join(tiles)}</div></div>
<div style="margin-top:auto;display:flex;justify-content:space-between;gap:16px;font-size:18px;color:{MUTED};border-top:1px solid {RULE};padding-top:12px">
<span>{flagged}</span><span>자료: 한국농수산식품유통공사</span></div>
</div></body></html>"""


def write_all(r, png=True):
    """docs/ 에 index.html, card.html, card-날짜.png 를 씁니다. PNG 경로(또는 None)를 돌려줍니다."""
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "index.html").write_text(report_html(r), encoding="utf-8")
    day_html = DOCS / "days" / f"{r['ymd']}.html"
    day_html.parent.mkdir(exist_ok=True)
    days = sorted({p.stem for p in day_html.parent.glob("20*.html")} | {r["ymd"]})
    (day_html.parent / "list.json").write_text(json.dumps(days), encoding="utf-8")   # 날짜 이동(‹ ›)에 씀
    day_html.write_text(report_html(r).replace('src="art/', 'src="../art/').replace('href="index.html"', 'href="../index.html"')
                        .replace('data-base="days/"', 'data-base=""')
                        .replace('href="flash.html"', 'href="../flash.html"'), encoding="utf-8")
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
