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


def summarize(rows, prev_rows):
    items = {i["name"]: i for i in ITEMS}
    out = []
    for name in MY["items"]:
        item = items.get(name)
        if not item:
            continue
        rs, ps = _rows_for(item, rows), _rows_for(item, prev_rows)
        a, p = _agg(rs), _agg(ps)
        chg = round((a["pk"] / p["pk"] - 1) * 100, 1) if a["pk"] and p["pk"] else None
        mk = defaultdict(list)
        for r in rs:
            mk[r["whsl_mrkt_nm"]].append(r)
        markets = []
        for m in MY["markets"]:
            g = mk.get(m, [])
            if g:
                mine = [r for r in g if _origin(r)]
                markets.append({"name": m, **_agg(g), "mine": _agg(mine)["pk"] if mine else None})
        markets.sort(key=lambda x: (-(x["mine"] or 0), -(x["pk"] or 0)))   # 하동산 값이 높은 시장부터
        mine = [r for r in rs if _origin(r)]
        pmine = [r for r in ps if _origin(r)]
        m_now, m_prev = (_agg(mine)["pk"] if mine else None), (_agg(pmine)["pk"] if pmine else None)
        recent = sorted(mine, key=lambda r: r.get("scsbd_dt") or "", reverse=True)[:10]
        out.append({
            "name": name, "unit_kg": item.get("unit_kg"), **a, "prev": p["pk"], "chg": chg,
            "mine": _agg(mine) if mine else None, "markets": markets, "mine_prev": m_prev,
            "mine_chg": round((m_now / m_prev - 1) * 100, 1) if m_now and m_prev else None,
            "last": max((r.get("scsbd_dt") or "" for r in rs), default="")[11:16],
            "recent": [{"t": (r.get("scsbd_dt") or "")[11:16], "m": r.get("whsl_mrkt_nm"), "c": r.get("corp_nm"),
                        "v": r.get("corp_gds_vrty_nm"), "each": _num(r.get("unit_qty")), "n": round(_num(r.get("qty"))),
                        "prc": round(_num(r.get("scsbd_prc"))), "pk": round(r["_pk"])} for r in recent],
        })
    return out


def _won(x):
    return f"{x:,.0f}원" if x else "-"


def _arrow(c):
    if c is None:
        return ""
    return f"▲{c:.1f}%" if c > 0 else (f"▼{abs(c):.1f}%" if c < 0 else "-0.0%")


def text_message(day, at, items):
    """카톡 글자 템플릿은 200자까지라 짧게 씁니다."""
    lines = [f"오늘 경매 속보 {day[5:].replace('-', '/')} {at} 기준 (kg당, 등급 무관)"]
    for it in items:
        if not it["pk"]:
            continue
        if it.get("mine"):   # 하동산 값을 맨 앞에, 전체 평균은 괄호 안에
            s = f"{it['name']} 하동 {_won(it['mine']['pk'])} {_arrow(it.get('mine_chg'))}".rstrip()
            s += f" (전체 {it['pk']:,})"
        else:
            s = f"{it['name']} 전체 {_won(it['pk'])} {_arrow(it['chg'])}".rstrip()
        if len(it["markets"]) > 1:
            s += f" · 최고 {it['markets'][0]['name']}"
        lines.append(s)
    none = [it["name"] for it in items if not it["pk"]]
    if none:
        lines.append("거래 없음: " + "·".join(none))
    text = "\n".join(lines)
    while len(text) > 200 and len(lines) > 2:
        lines = [l.split(" · ")[0] for l in lines] if any(" · " in l for l in lines) else lines[:-1]
        text = "\n".join(lines)
    return text[:200]


CSS = BASE_CSS + """
.wrap{max-width:680px;margin:0 auto;padding:16px 16px 56px;display:flex;flex-direction:column;gap:14px}
.hero{background:var(--hero);color:var(--hero-ink);border-radius:22px;padding:22px 20px 18px;display:flex;flex-direction:column;gap:8px}
.hero .eyebrow{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700;color:var(--hero-muted)}
.live{display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,.1);color:var(--hero-ink);border-radius:999px;padding:2px 10px;font-size:14px}
.live i{width:8px;height:8px;border-radius:50%;background:#FF7B73}
.hero h1{font-size:28px;font-weight:900;line-height:1.25}
.hero p{margin:0;font-size:14px;line-height:1.6;color:var(--hero-muted)}
.how>summary{list-style:none;font-size:15px;font-weight:700;color:var(--hero-ink);min-height:44px;display:flex;align-items:center}
.how>summary::after{content:"▾";margin-left:6px}
.how[open]>summary::after{content:"▴"}
.how p{margin-top:2px}
.fcard{background:var(--surface);border-radius:20px;padding:18px;display:flex;flex-direction:column;gap:12px}
.fcard .hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
.fcard h2{font-size:22px;font-weight:900}
.fcard .meta{font-size:14px;color:var(--muted)}
.big{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}
.big b{font-size:34px;font-weight:900;line-height:1.1;font-variant-numeric:tabular-nums}
.big span{font-size:15px;color:var(--muted)}
.mine{border-radius:14px;padding:12px 14px;font-size:16px;line-height:1.5;background:var(--brand-soft)}
.mine.none{background:var(--sunk);color:var(--muted);font-size:15px}
.mine .t{font-size:14px;font-weight:700;color:var(--brand);display:block}
.mine.none .t{color:var(--muted)}
.mine small{font-size:14px;color:var(--muted)}
.lead{display:inline-block;font-size:14px;font-weight:700;color:var(--brand);background:var(--brand-soft);border-radius:999px;padding:2px 10px;margin-bottom:4px}
.mk{display:flex;flex-direction:column}
.mk .h,.mk .r{display:grid;grid-template-columns:68px minmax(0,1fr) 80px 76px;gap:10px;align-items:center}
.mk .n{white-space:nowrap}
.mk .h{font-size:14px;color:var(--muted);padding-bottom:4px;border-bottom:1px solid var(--line)}
.mk .r{font-size:15px;min-height:38px;border-bottom:1px solid var(--line)}
.mk .r:last-child{border-bottom:0}
.mk .bar{height:8px;border-radius:4px;background:var(--sunk);overflow:hidden}
.mk .bar i{display:block;height:100%;border-radius:4px;background:var(--brand-mid)}
.mk .n,.mk .h span:nth-child(n+3){text-align:right;font-variant-numeric:tabular-nums}
.mk .n small{display:block;font-size:13px;color:var(--muted)}
.mk .my{color:var(--brand);font-weight:700}
.recent{border-top:1px solid var(--line)}
.recent>summary{list-style:none;min-height:44px;display:flex;align-items:center;font-size:14px;font-weight:700;color:var(--brand)}
.recent>summary::after{content:"▾";margin-left:6px}
.recent[open]>summary::after{content:"▴"}
table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:7px 4px;border-bottom:1px solid var(--line);text-align:right;vertical-align:top}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{color:var(--muted);font-weight:500;font-size:14px}
td small{color:var(--muted);font-size:14px}
.quiet{background:var(--surface);border-radius:16px;padding:14px 18px;font-size:15px;color:var(--muted)}
.quiet b{color:var(--ink)}
.cta{display:block;text-align:center;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px;font-weight:700;text-decoration:none}
@media (max-width:420px){.mk .h,.mk .r{grid-template-columns:60px minmax(0,1fr) 76px 72px;gap:8px}.big b{font-size:30px}}
"""


def page(day, at, prev_day, items):
    e = html.escape
    d = datetime.strptime(day, "%Y-%m-%d")
    when = f"{d.month}월 {d.day}일({'월화수목금토일'[d.weekday()]})"
    live = f"<span class='live'><i></i>{e(at)} 기준</span>" if at != "마감" else "<span class='live'>마감</span>"
    prev = datetime.strptime(prev_day, "%Y-%m-%d") if prev_day else None
    prev_txt = f"직전 경매일({prev.month}/{prev.day})" if prev else "직전 경매일"
    out = [f"<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
           f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>오늘 경매 속보 {day}</title>{FONT}<style>{CSS}</style></head><body><main class='wrap'>",
           f"<section class='hero'><div class='eyebrow'>오늘 경매 속보 {live}</div><h1>{when}</h1>"
           f"<p>내 시장 {len(MY['markets'])}곳의 오늘 낙찰가 · 등급 섞인 kg당 평균 · {prev_txt}과 비교</p>"
           f"<details class='how'><summary>이 속보 보는 법</summary><p>실시간 경매 자료에는 등급·크기가 나오지 않아서 "
           f"모든 등급을 섞은 kg당 평균을 보여 드려요. 그래서 정식 보고서보다 등락이 크게 나올 수 있어요. "
           f"등급별 정확한 시세는 내일 아침 정식 보고서에서 확인하세요.</p></details></section>"]
    quiet = []
    for it in items:
        if not it["pk"]:
            quiet.append(it["name"])
            continue
        def cls(c):
            return "up" if (c or 0) > 0 else ("down" if (c or 0) < 0 else "flat")

        def box(pk):
            return f"<span>· {it['unit_kg']:g}kg {_won(pk * it['unit_kg'])}</span>" if it.get("unit_kg") else ""
        meta = (f"물량 {it['kg']:,}kg · {it['n']}건 · 마지막 낙찰 {it['last'] or '-'}"
                f"{' · 직전 ' + _won(it['prev']) if it['prev'] else ''}")
        mn = it["mine"]
        lead_chg = it.get("mine_chg") if mn else it["chg"]   # 하동산이 있으면 하동산 등락을 크게
        chip = f"<span class='chip big {cls(lead_chg)}'>{_arrow(lead_chg)}</span>" if lead_chg is not None else ""
        out.append(f"<article class='fcard'><div class='hd'><h2>{e(it['name'])}</h2>{chip}</div>")
        if mn:   # 하동산 값을 맨 앞에 크게, 전체 평균은 그 아래 작게
            gap = round((mn["pk"] / it["pk"] - 1) * 100, 1)
            out.append(f"<div><span class='lead'>하동산</span><div class='big'><b>{_won(mn['pk'])}</b><span>/kg</span>{box(mn['pk'])}</div>"
                       f"<div class='meta'>하동산 {mn['kg']:,}kg · 전체 평균보다 <b class='t-{cls(gap)}'>{'+' if gap >= 0 else ''}{gap}%</b>"
                       f"{' · 직전 하동산 ' + _won(it['mine_prev']) if it.get('mine_prev') else ''}</div></div>")
            ach = f" <b class='t-{cls(it['chg'])}'>{_arrow(it['chg'])}</b>" if it["chg"] is not None else ""
            out.append(f"<div class='mine none'><span class='t'>전체 평균 (모든 산지)</span><b class='num'>{_won(it['pk'])}</b>/kg{ach}"
                       f"<br><small>{meta}</small></div>")
        else:
            out.append(f"<div><div class='big'><b>{_won(it['pk'])}</b><span>/kg</span>{box(it['pk'])}</div>"
                       f"<div class='meta'>전체 평균 · {meta}</div></div>")
            out.append("<div class='mine none'>오늘 하동산 거래는 아직 없어요.</div>")
        top = max((m["pk"] for m in it["markets"]), default=1) or 1
        out.append("<div class='mk'><div class='h'><span>시장</span><span></span><span>하동산</span><span>전체</span></div>")
        for m in it["markets"]:
            out.append(f"<div class='r'><span>{e(m['name'])}</span><span class='bar'><i style='width:{m['pk'] / top * 100:.0f}%'></i></span>"
                       f"<span class='n{' my' if m['mine'] else ''}'>{_won(m['mine'])}</span>"
                       f"<span class='n'>{_won(m['pk'])}<small>{m['kg']:,}kg</small></span></div>")
        out.append("</div>")
        if it["recent"]:
            out.append("<details class='recent'><summary>하동산 최근 낙찰 보기</summary><table>"
                       "<tr><th>시각</th><th>시장·법인</th><th>포장</th><th>상자당</th><th>kg당</th></tr>")
            for r in it["recent"]:
                out.append(f"<tr><td>{r['t']}</td><td>{e(r['m'] or '')}<br><small>{e(r['c'] or '')} "
                           f"{e(r['v'] or '')}</small></td><td>{r['each']:g}kg×{r['n']}</td>"
                           f"<td>{_won(r['prc'])}</td><td>{_won(r['pk'])}</td></tr>")
            out.append("</table></details>")
        out.append("</article>")
    if quiet:
        out.append(f"<div class='quiet'>오늘 내 시장에서 아직 거래가 없는 품목: <b>{e(', '.join(quiet))}</b></div>")
    out.append(f"<a class='cta' href='./'>전체 품목 정식 보고서 보기 →</a>"
               "<footer>자료: 한국농수산식품유통공사 실시간 경매정보 (공공데이터포털)</footer></main></body></html>")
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
    markets = _market_list()
    rows = _fetch(day, markets)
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
