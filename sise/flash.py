"""오늘 경매 속보: 실시간 경매정보로 '내 품목'의 오늘 낙찰가를 아침에 카톡으로 보냅니다.

  python -m sise.flash build [--date 2026-11-28]   # 자료 받기 → docs/flash.html, docs/flash.json
  python -m sise.flash send  [--force]             # 카톡 보내기 (같은 날 두 번 보내지 않음)

실시간 경매정보에는 등급·크기가 없어서, 등급을 가리지 않은 kg당 평균입니다.
정확한 등급별 시세는 다음 날 아침 정식 보고서에서 확인하세요.
"""
import argparse
import html
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from . import api
from .analyze import _match, _num
from .config import ITEMS, MY, SITE_URL
from .render import BASE_CSS, FONT

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SENT = ROOT / "data" / "flash_sent.json"
KST = timezone(timedelta(hours=9))
COLS = ("trd_clcln_ymd,whsl_mrkt_nm,gds_mclsf_nm,gds_sclsf_nm,corp_nm,corp_gds_vrty_nm,plor_nm,"
        "pkg_nm,unit_qty,unit_nm,qty,scsbd_prc,scsbd_dt,trd_se")


def _market_list():
    by_name = {m["name"]: m for m in api.markets(datetime.now(KST).strftime("%Y-%m-%d"))}
    return [by_name[n] for n in MY["markets"] if n in by_name]


def _count(day, code):
    body = api._get(api.REALTIME_URL, {"cond[trd_clcln_ymd::EQ]": day, "cond[whsl_mrkt_cd::EQ]": code,
                                       "pageNo": 1, "numOfRows": 1})
    return int(body.get("totalCount") or 0)


def _fetch(day, markets):
    def one(m):
        try:
            return api._paged(api.REALTIME_URL, {"cond[trd_clcln_ymd::EQ]": day, "cond[whsl_mrkt_cd::EQ]": m["code"],
                                                 "selectable": COLS}, max_pages=90)
        except api.ApiError as e:
            print(f"  ! {m['name']} {day}: {e}")
            return []
    with ThreadPoolExecutor(6) as ex:
        return [r for rows in ex.map(one, markets) for r in rows]


def _rows_for(item, rows):
    """품목에 맞는 kg 거래만, 낙찰가 0원과 단위가 이상한 줄은 뺍니다."""
    out = []
    for r in rows:
        if not _match(item, r) or (r.get("unit_nm") or "").strip() != "kg":
            continue
        each, n, prc = _num(r.get("unit_qty")), _num(r.get("qty")), _num(r.get("scsbd_prc"))
        if each <= 0 or n <= 0 or prc <= 0:
            continue
        out.append({**r, "_kg": each * n, "_won": prc * n, "_pk": prc / each})
    if len(out) >= 5:   # 단위 입력 실수로 보이는 줄(중앙값의 1/5 미만, 5배 초과)은 뺍니다
        mid = median(x["_pk"] for x in out)
        out = [x for x in out if mid / 5 <= x["_pk"] <= mid * 5]
    return out


def _agg(rows):
    kg = sum(r["_kg"] for r in rows)
    return {"pk": round(sum(r["_won"] for r in rows) / kg) if kg else None, "kg": round(kg), "n": len(rows)}


def _origin(r):
    return MY["origin"] in (r.get("plor_nm") or "")


def _main_pack(rows):
    kg = defaultdict(float)
    for r in rows:
        kg[_num(r.get("unit_qty"))] += r["_kg"]
    return max(kg, key=kg.get) if kg else None


def summarize(rows, prev_rows):
    items = {i["name"]: i for i in ITEMS}
    out = []
    for name in MY["items"]:
        item = items.get(name)
        if not item:
            continue
        rs, ps = _rows_for(item, rows), _rows_for(item, prev_rows)
        # 직전 경매일도 오늘 마지막 낙찰 시각까지만 잘라 비교합니다 (오늘 일부를 어제 하루 전체와 견주지 않게)
        cut = max((r.get("scsbd_dt") or "")[11:19] for r in rs) if rs else ""
        if cut:
            ps = [r for r in ps if (r.get("scsbd_dt") or "")[11:19] <= cut]
        a, p = _agg(rs), _agg(ps)
        # 5건 미만이거나 100kg 미만이면 등락이 크게 튀어 숫자를 숨깁니다
        enough = lambda x: x["n"] >= 5 and x["kg"] >= 100
        chg = round((a["pk"] / p["pk"] - 1) * 100, 1) if a["pk"] and p["pk"] and enough(a) and enough(p) else None
        mk = defaultdict(list)
        for r in rs:
            mk[r["whsl_mrkt_nm"]].append(r)
        markets = []
        for m in MY["markets"]:
            g = mk.get(m, [])
            if g:
                mine = [r for r in g if _origin(r)]
                ag = _agg(g)
                markets.append({"name": m, **ag, "mine": _agg(mine)["pk"] if mine else None,
                                "few": ag["n"] < 3 or ag["kg"] < 100})   # 몇 건뿐이면 '최고'로 뽑지 않음
        markets.sort(key=lambda x: (-(x["mine"] or 0), -(x["pk"] or 0)))   # 하동산 값이 높은 시장부터
        mine = [r for r in rs if _origin(r)]
        pmine = [r for r in ps if _origin(r)]
        m_now, m_prev = (_agg(mine)["pk"] if mine else None), (_agg(pmine)["pk"] if pmine else None)
        recent = sorted(mine, key=lambda r: r.get("scsbd_dt") or "", reverse=True)[:10]
        out.append({
            # 포장 단위: config 에 없으면 정식 보고서처럼 그날 물량이 가장 많은 포장(곶감·대봉감 등)
            "name": name, "unit_kg": item.get("unit_kg") or _main_pack(rs), **a, "prev": p["pk"], "chg": chg,
            "mine": _agg(mine) if mine else None, "markets": markets, "mine_prev": m_prev,
            "mine_chg": (round((m_now / m_prev - 1) * 100, 1)
                         if m_now and m_prev and enough(_agg(mine)) and enough(_agg(pmine)) else None),
            "last": max((r.get("scsbd_dt") or "" for r in rs), default="")[11:16],
            "recent": [{"t": (r.get("scsbd_dt") or "")[11:16], "m": r.get("whsl_mrkt_nm"), "c": r.get("corp_nm"),
                        "v": r.get("corp_gds_vrty_nm"), "each": _num(r.get("unit_qty")), "n": round(_num(r.get("qty"))),
                        "prc": round(_num(r.get("scsbd_prc"))), "pk": round(r["_pk"])} for r in recent],
            # 건별 낙찰 목록 (화면에서 시장·산지·품종·포장으로 골라 봄). 최근 300건까지.
            "rows": [{"t": (r.get("scsbd_dt") or "")[11:16], "m": r.get("whsl_mrkt_nm") or "", "c": r.get("corp_nm") or "",
                      "o": (r.get("plor_nm") or "").strip(), "v": (r.get("corp_gds_vrty_nm") or "").strip(),
                      "each": _num(r.get("unit_qty")), "n": round(_num(r.get("qty"))), "prc": round(_num(r.get("scsbd_prc"))),
                      "h": 1 if _origin(r) else 0}
                     for r in sorted(rs, key=lambda r: r.get("scsbd_dt") or "", reverse=True)[:300]],
        })
    return out


def _won(x):
    """1,000원 넘으면 100원 단위로 (끝자리까지 쓰면 실제보다 정확해 보여서)."""
    if not x:
        return "-"
    return f"{round(x, -2) if x >= 1000 else round(x, -1):,.0f}원"


def _arrow(c):
    if c is None:
        return ""
    return f"▲{c:.1f}%" if c > 0 else (f"▼{abs(c):.1f}%" if c < 0 else "변동 없음")


def text_message(day, at, items):
    """카톡 글자 템플릿은 200자까지라 짧게 씁니다."""
    lines = [f"오늘 경매 속보 {day[5:].replace('-', '/')} {at} 기준 (kg당, 등급 무관)"]
    for it in items:
        if not it["pk"]:
            continue
        if it.get("mine"):   # 하동산 값을 맨 앞에, 전체 평균은 괄호 안에
            s = f"{it['name']} 하동 {_won(it['mine']['pk'])} {_arrow(it.get('mine_chg'))}".rstrip()
            s += f" (전체 {_won(it['pk'])})"
        else:
            s = f"{it['name']} 전체 {_won(it['pk'])} {_arrow(it['chg'])}".rstrip()
        solid = [m for m in it["markets"] if not m.get("few")]
        if len(solid) > 1:
            best = max(solid, key=lambda m: ((m.get("mine") or 0), m.get("pk") or 0))
            s += f", 최고 {best['name']}"
        lines.append(s)
    none = [it["name"] for it in items if not it["pk"]]
    if none:
        lines.append("거래 없음: " + ", ".join(none))
    text = "\n".join(lines)
    while len(text) > 200 and len(lines) > 2:
        lines = [l.split(", 최고")[0] for l in lines] if any(", 최고" in l for l in lines) else lines[:-1]
        text = "\n".join(lines)
    return text[:200]


CSS = BASE_CSS + """
.head{background:var(--g);color:var(--on-g);display:flex;flex-direction:column;gap:12px;margin:-8px -16px 0;padding:16px 20px 20px;border-radius:0 0 var(--radius-card) var(--radius-card)}
.head h1{font-size:26px;line-height:1.3}
.head p{font-size:15px;color:var(--on-g-muted);line-height:1.65}
.head .live{align-self:flex-start;color:var(--on-g-muted);font-size:15px;font-weight:700}
.how{background:var(--g2);border-radius:var(--radius-control);padding:0 16px}
.how>summary{list-style:none;min-height:48px;display:flex;align-items:center;justify-content:space-between;font-size:15px;font-weight:700;color:var(--on-g)}
.how>summary::after,.recent>summary::after{content:"";width:9px;height:9px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(45deg) translateY(-3px);margin-right:4px}
.how[open]>summary::after,.recent[open]>summary::after{transform:rotate(225deg)}
.how p{padding:0 0 16px}
.fcard{display:flex;flex-direction:column;gap:16px;scroll-margin-top:120px}
.fcard .hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
.fcard h2{font-size:26px}
.lead{font-size:15px;font-weight:700;color:var(--brand)}
.big{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.big b{font-family:var(--font-display);font-size:40px;font-weight:800;line-height:1.05;letter-spacing:-.03em}
.big span{font-size:16px;color:var(--muted)}
.perkg{font-size:15px;color:var(--muted);margin-top:4px}
.meta{font-size:15px;color:var(--muted);margin-top:4px}
.avg{border-top:1px solid var(--line);padding-top:12px;font-size:16px;line-height:1.6}
.avg .t{font-size:14px;color:var(--muted);display:block}
.avg small{font-size:14px;color:var(--muted)}
.avg.none{color:var(--muted);font-size:15px}
.mk{display:flex;flex-direction:column}
.mk .h,.mk .r{display:grid;grid-template-columns:minmax(0,1fr) 96px 96px;gap:12px;align-items:center}
.mk.solo .h,.mk.solo .r{grid-template-columns:minmax(0,1fr) 120px}
.mk .r>span:first-child{white-space:nowrap}
.mk .n{white-space:nowrap}
.mk .h{font-size:14px;color:var(--muted);padding-bottom:4px;border-bottom:1px solid var(--rule)}
.mk .r{font-size:16px;min-height:48px;border-bottom:1px solid var(--line)}
.mk .r:last-child{border-bottom:0}
.mk .n,.mk .h span:nth-child(n+2){text-align:right;font-variant-numeric:tabular-nums}
.mk .n small{display:block;font-size:14px;color:var(--muted)}
.mk .my{color:var(--ink);font-weight:700}
.mk .r.few>span{color:var(--muted)}.mk .r.few .my{color:var(--muted);font-weight:500}
.recent{border-top:1px solid var(--line)}
.recent>summary{list-style:none;min-height:48px;display:flex;align-items:center;justify-content:space-between;font-size:15px;font-weight:700;color:var(--brand)}
.recent .scroll{overflow-x:auto}
.filters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 12px;padding-bottom:12px}
.filters label{display:flex;flex-direction:column;gap:4px;font-size:14px;color:var(--muted);min-width:0}
.filters select{min-height:44px;font:inherit;font-size:16px;color:var(--ink);background:var(--surface);border:1px solid var(--rule);border-radius:8px;padding:0 8px;min-width:0}
.dsum{font-size:15px;padding:8px 12px;background:var(--sunk);border-radius:8px;font-variant-numeric:tabular-nums}
.dlist{list-style:none;margin:0;padding:0}
.dlist li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;padding:12px 0;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}
.dlist li:last-child{border-bottom:0}
.dlist b{font-size:17px}
.dlist .pk{text-align:right;font-size:15px;color:var(--muted)}
.dlist .w{grid-column:1/-1;font-size:14px;color:var(--muted)}
.dlist .hg{color:var(--brand);font-weight:700}
.dmore{min-height:44px;width:100%;font:inherit;font-size:15px;font-weight:700;color:var(--brand);background:transparent;border:1px solid var(--rule);border-radius:8px;margin-top:8px;cursor:pointer}
table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:8px 4px;border-bottom:1px solid var(--line);text-align:right;vertical-align:top}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{color:var(--muted);font-weight:500;font-size:14px;border-bottom-color:var(--rule)}
td small{color:var(--muted);font-size:14px}
.quiet{font-size:15px;color:var(--muted);padding:0 4px}
.quiet b{color:var(--ink);font-weight:700}
@media (max-width:420px){.mk .h,.mk .r{grid-template-columns:minmax(0,1fr) 88px 92px;gap:8px}.big b{font-size:34px}.head h1{font-size:22px}}
"""

TABBAR = ('<nav class="tabbar" aria-label="화면 바꾸기"><div class="in">'
          '<a href="index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>정산 보고서</a>'
          '<a href="flash.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/></svg>오늘 경매 속보</a>'
          '</div></nav>')


DRILL_JS = """<script>
(function(){
function won(x){return Math.round(x).toLocaleString('ko-KR')+'원'}
document.querySelectorAll('details.drill').forEach(function(d){
 var rows=JSON.parse(d.dataset.rows),unit=parseFloat(d.dataset.unit)||1,shown=40,ready=false;
 var sels=[].slice.call(d.querySelectorAll('select')),list=d.querySelector('.dlist'),sum=d.querySelector('.dsum');
 function fill(sel,k){if(k==='h')return;var c={};rows.forEach(function(r){c[r[k]]=(c[r[k]]||0)+1});
  var ks=Object.keys(c).sort(function(a,b){return c[b]-c[a]});
  sel.innerHTML='<option value="">전체</option>'+ks.map(function(v){return '<option value="'+v.replace(/"/g,'&quot;')+'">'+(k==='each'?v+'kg':(v||'미표기'))+' ('+c[v]+')</option>'}).join('');}
 function pick(){var f={};sels.forEach(function(s){if(s.value!=='')f[s.dataset.k]=s.value});
  return rows.filter(function(r){for(var k in f){if(String(r[k])!==f[k])return false}return true});}
 function draw(){var rs=pick(),kg=0,w=0;rs.forEach(function(r){kg+=r.each*r.n;w+=r.prc*r.n});
  sum.textContent=rs.length?(rs.length+'건, '+Math.round(kg).toLocaleString('ko-KR')+'kg, kg당 평균 '+won(w/kg)+(unit!==1?' ('+unit+'kg로 '+won(w/kg*unit)+')':'')):'고른 조건에 맞는 경매가 없어요.';
  list.innerHTML=rs.slice(0,shown).map(function(r){return '<li><b>'+won(r.prc)+'</b><span class="pk">kg당 '+won(r.prc/r.each)+'</span>'+
   '<span class="w">'+r.each+'kg 상자 '+r.n+'개, '+(r.h?'<span class="hg">'+(r.o||'하동')+'</span>':(r.o||'산지 미표기'))+', '+r.m+' '+r.c+(r.v?', '+r.v:'')+', '+r.t+'</span></li>'}).join('')+
   (rs.length>shown?'<li style="display:block"><button type="button" class="dmore">더 보기 ('+(rs.length-shown)+'건 남음)</button></li>':'');
  var mb=list.querySelector('.dmore');if(mb)mb.addEventListener('click',function(){shown+=60;draw()});}
 d.addEventListener('toggle',function(){if(d.open&&!ready){ready=true;sels.forEach(function(s){fill(s,s.dataset.k);s.addEventListener('change',function(){shown=40;draw()})});draw()}});
});
})();
</script>"""


def page(day, at, prev_day, items):
    e = html.escape
    d = datetime.strptime(day, "%Y-%m-%d")
    when = f"{d.month}월 {d.day}일({'월화수목금토일'[d.weekday()]})"
    live = f"{e(at)} 현재" if at != "마감" else "경매 마감"
    prev = datetime.strptime(prev_day, "%Y-%m-%d") if prev_day else None
    prev_txt = f"직전 경매일({prev.month}/{prev.day})" if prev else "직전 경매일"
    shown = [(i, it) for i, it in enumerate(items) if it["pk"]]
    nav = "".join(f"<a href='#f{i}'>{e(it['name'])}</a>" for i, it in shown)
    out = [f"<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
           f"<meta name='viewport' content='width=device-width,initial-scale=1,viewport-fit=cover'><meta name='theme-color' content='#1F5D3D'>"
           f"<title>오늘 경매 속보 {day}</title>"
           f"<meta name='description' content='내 시장 {len(MY['markets'])}곳의 오늘 경매 낙찰값, 하동산 먼저'>{FONT}<style>{CSS}</style></head><body>"
           f"<header class='appbar'><div class='in'><div class='ttl'><b>경매 속보</b><span>{when}</span></div>"
           + (f"<nav class='seg' aria-label='품목 바로가기'>{nav}</nav>" if nav else "") + "</div></header><main class='wrap'>",
           f"<header class='head'><span class='live'>{live}</span><h1>오늘 내 시장 경매값</h1>"
           f"<p>내 시장 {len(MY['markets'])}곳, 등급 가리지 않은 평균. {prev_txt} 같은 시각까지와 비교.</p>"
           f"<details class='how'><summary>정식 보고서와 왜 다른가요</summary><p>실시간 경매 자료에는 등급과 크기가 나오지 않아요. "
           f"그래서 모든 등급을 섞어 평균을 냈고, 정식 보고서보다 등락이 크게 나올 수 있어요. "
           f"등급별 값은 내일 아침 정식 보고서에서 확인하세요.</p></details></header>"]
    quiet = [it["name"] for it in items if not it["pk"]]
    for i, it in shown:
        def cls(c):
            return "up" if (c or 0) > 0 else ("down" if (c or 0) < 0 else "flat")

        uk = it.get("unit_kg") or 1

        def big(pk):
            """상자 값을 크게(정식 보고서와 같은 단위), kg당 값은 작게."""
            if uk != 1:
                return (f"<div class='big'><b>{_won(pk * uk)}</b><span>{uk:g}kg 상자</span></div>"
                        f"<p class='perkg'>kg당 {_won(pk)}</p>")
            return f"<div class='big'><b>{_won(pk)}</b><span>/kg</span></div>"
        meta = (f"물량 {it['kg']:,}kg, {it['n']}건, 마지막 낙찰 {it['last'] or '기록 없음'}"
                f"{', 직전 경매일 같은 시각까지 ' + (format(uk, 'g') + 'kg ' if uk != 1 else 'kg당 ') + _won(it['prev'] * uk) if it['prev'] else ''}")
        mn = it["mine"]
        lead_chg = it.get("mine_chg") if mn else it["chg"]   # 하동산이 있으면 하동산 등락을 크게
        wild = lead_chg is not None and abs(lead_chg) > 50   # 반 넘게 움직이면 거래 구성 차이일 때가 많아 회색으로
        chip = (f"<span class='chip big {'flat' if wild else cls(lead_chg)}'>{_arrow(lead_chg)}</span>" if lead_chg is not None else "")
        out.append(f"<section class='fcard card' id='f{i}'><div class='hd'><h2>{e(it['name'])}</h2>{chip}</div>"
                   + ("<p class='meta'>직전 경매일과 거래 구성이 달라 크게 움직였을 수 있어요. 참고만 하세요.</p>" if wild else ""))
        if mn:   # 하동산 값을 맨 앞에 크게, 전체 평균은 그 아래 작게
            gap = round((mn["pk"] / it["pk"] - 1) * 100, 1)
            out.append(f"<div><span class='lead'>하동산</span>{big(mn['pk'])}"
                       f"<p class='meta'>하동산 {mn['kg']:,}kg, 모든 산지 평균보다 <b>{abs(gap)}% {'높음' if gap >= 0 else '낮음'}</b>"
                       f"{', 직전 경매일 하동산 ' + _won(it['mine_prev'] * uk) if it.get('mine_prev') else ''}</p></div>")
            ach = f" <b class='t-{cls(it['chg'])}'>{_arrow(it['chg'])}</b>" if it["chg"] is not None else ""
            out.append(f"<div class='avg'><span class='t'>모든 산지 평균</span><b class='num'>{_won(it['pk'] * uk)}</b>{' (' + format(uk, 'g') + 'kg)' if uk != 1 else '/kg'}{ach}"
                       f"<br><small>{meta}</small></div>")
        else:
            out.append(f"<div>{big(it['pk'])}"
                       f"<p class='meta'>모든 산지 평균. {meta}</p></div>")
            out.append("<div class='avg none'>오늘 하동산 거래는 아직 없어요.</div>")
        any_mine = any(m["mine"] for m in it["markets"])
        unit_h = f"{uk:g}kg" if uk != 1 else "kg당"
        out.append(f"<div class='mk{'' if any_mine else ' solo'}'><div class='h'><span>시장</span>"
                   + (f"<span>하동산 {unit_h}</span>" if any_mine else "") + f"<span>전체 {unit_h}</span></div>")
        for m in it["markets"]:
            mine_cell = (f"<span class='n{' my' if m['mine'] else ''}'>{_won(m['mine'] * uk) if m['mine'] else '없음'}</span>"
                         if any_mine else "")
            out.append(f"<div class='r{' few' if m.get('few') else ''}'><span>{e(m['name'])}</span>{mine_cell}"
                       f"<span class='n'>{_won(m['pk'] * uk)}<small>{'참고, ' if m.get('few') else ''}{m['kg']:,}kg</small></span></div>")
        out.append("</div>")
        if it.get("rows"):
            rows_json = e(json.dumps(it["rows"], ensure_ascii=False, separators=(",", ":")))
            has_mine = any(r["h"] for r in it["rows"])
            out.append(f"<details class='recent drill' data-rows=\"{rows_json}\" data-unit='{uk:g}'>"
                       f"<summary>경매 건별로 보기 ({len(it['rows'])}건)</summary>"
                       "<div class='filters'>"
                       + ("<label>산지<select data-k='h'><option value=''>전체</option><option value='1'>하동산만</option></select></label>" if has_mine else "")
                       + "<label>시장<select data-k='m'></select></label><label>품종<select data-k='v'></select></label>"
                       "<label>포장<select data-k='each'></select></label></div>"
                       "<p class='dsum'></p><ol class='dlist'></ol></details>")
        elif it["recent"]:
            out.append("<details class='recent'><summary>하동산 최근 낙찰 10건</summary><div class='scroll'><table>"
                       "<tr><th>시각</th><th>시장, 법인</th><th>포장</th><th>상자당</th><th>kg당</th></tr>")
            for r in it["recent"]:
                out.append(f"<tr><td>{r['t']}</td><td>{e(r['m'] or '')}<br><small>{e(r['c'] or '')} "
                           f"{e(r['v'] or '')}</small></td><td>{r['each']:g}kg×{r['n']}</td>"
                           f"<td>{_won(r['prc'])}</td><td>{_won(r['pk'])}</td></tr>")
            out.append("</table></div></details>")
        out.append("</section>")
    if quiet:
        out.append(f"<p class='quiet'>오늘 아직 거래가 없는 품목: <b>{e(', '.join(quiet))}</b></p>")
    out.append("<footer>자료: 한국농수산식품유통공사 실시간 경매정보 (공공데이터포털)</footer></main>" + TABBAR + DRILL_JS + "</body></html>")
    return "".join(out)


def prev_trading_day(day, markets):
    d = datetime.strptime(day, "%Y-%m-%d").date()
    for back in range(1, 6):
        p = (d - timedelta(days=back)).isoformat()
        if _count(p, markets[0]["code"]) > 0:
            return p
    return None


def build(day=None):
    now = datetime.now(KST)
    day = day or now.strftime("%Y-%m-%d")
    try:
        markets = _market_list()
        rows = _fetch(day, markets)
    except api.ServerDown as e:
        print(f"{e}. 자료를 받을 수 없어 다음 확인 때 다시 볼게요.")
        (DOCS / "flash.json").write_text(json.dumps({"day": day, "items": []}, ensure_ascii=False), encoding="utf-8")
        return None
    print(f"{day} 실시간 경매 {len(rows):,}줄")
    if not rows:
        print("오늘 경매 자료가 없어요 (휴장일일 수 있어요).")
        (DOCS / "flash.json").write_text(json.dumps({"day": day, "items": []}, ensure_ascii=False), encoding="utf-8")
        return None
    prev_day = prev_trading_day(day, markets)
    prev_rows = _fetch(prev_day, markets) if prev_day else []
    print(f"비교일 {prev_day} {len(prev_rows):,}줄")
    items = summarize(rows, prev_rows)
    at = now.strftime("%H:%M") if day == now.strftime("%Y-%m-%d") else "마감"
    DOCS.mkdir(exist_ok=True)
    (DOCS / "flash.html").write_text(page(day, at, prev_day, items), encoding="utf-8")
    data = {"day": day, "at": at, "prev_day": prev_day, "items": items, "text": text_message(day, at, items),
            "url": SITE_URL + "flash.html"}
    (DOCS / "flash.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(data["text"])
    return data


def send(force=False):
    from . import kakao
    data = json.loads((DOCS / "flash.json").read_text(encoding="utf-8"))
    if not data.get("items"):
        print("보낼 내용이 없어요.")
        return
    sent = json.loads(SENT.read_text(encoding="utf-8")) if SENT.exists() else []
    if data["day"] in sent and not force:
        print("오늘은 이미 보냈어요.")
        return
    kakao.send_text(data["text"], data["url"] + "?d=" + data["day"], "자세히 보기")
    SENT.write_text(json.dumps((sent + [data["day"]])[-60:], ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "send"])
    ap.add_argument("--date")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.date)
    else:
        send(a.force)


if __name__ == "__main__":
    sys.exit(main())
