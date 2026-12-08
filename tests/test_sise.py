"""계산 규칙 점검. 실행: python -m pytest -q

인터넷·키 없이 작은 표본 자료로 돌립니다. 숫자가 바뀌면 일부러 바꾼 것인지 확인하세요.
"""
from sise import analyze, flash, render, run
from sise.config import NO_GRADE


def sale(mid, small, grade, kg, won, unit="kg", pack=4, origin="경남 진주시", market="진주도매시장"):
    return {"gds_mclsf_nm": mid, "gds_sclsf_nm": small, "grd_nm": grade, "unit_nm": unit, "unit_qty": pack,
            "unit_tot_qty": kg, "totprc": won, "plor_nm": origin, "whsl_mrkt_nm": market, "corp_nm": "중앙청과"}


# ── 정식 보고서 집계 ──────────────────────────────

def test_kg당_가격은_총가격_나누기_총물량():
    s = analyze.summarize([sale("밤", "밤", "특", 100, 500_000), sale("밤", "밤", "특", 300, 900_000)])
    assert s["밤"]["grades"]["특"]["per_kg"] == 1_400_000 / 400
    assert s["밤"]["grades"]["특"]["kg"] == 400


def test_kg_아닌_거래_0원_거래는_뺀다():
    s = analyze.summarize([sale("밤", "밤", "특", 100, 500_000),
                           sale("밤", "밤", "특", 10, 999_999, unit="개"),
                           sale("밤", "밤", "특", 50, 0)])
    assert s["밤"]["grades"]["특"]["kg"] == 100


def test_수입과_품목별_제외는_뺀다():
    s = analyze.summarize([sale("밤", "밤", "특", 100, 500_000),
                           sale("밤", "수입밤", "특", 100, 100_000),
                           sale("밤", "생율", "특", 100, 2_000_000)])
    assert s["밤"]["grades"]["특"]["kg"] == 100


def test_소분류로_품목을_나눈다():
    s = analyze.summarize([sale("고사리", "건고사리", "상", 10, 300_000),
                           sale("고사리", "생고사리", "상", 10, 50_000)])
    assert s["건고사리"]["grades"]["상"]["per_kg"] == 30_000
    assert s["생고사리"]["grades"]["상"]["per_kg"] == 5_000


def test_빈_등급은_미표기로_묶는다():
    s = analyze.summarize([sale("밤", "밤", "", 10, 50_000), sale("밤", "밤", "-", 10, 50_000)])
    assert s["밤"]["grades"][NO_GRADE]["kg"] == 20


def test_하동산은_내_산지로_따로_센다():
    s = analyze.summarize([sale("밤", "밤", "특", 100, 600_000, origin="경남 하동군"),
                           sale("밤", "밤", "특", 100, 400_000)])
    assert s["밤"]["mine"]["all"]["per_kg"] == 6_000
    assert s["밤"]["grades"]["특"]["per_kg"] == 5_000


def _day(price_tuk, price_sang, kg_tuk=5000, kg_sang=5000):
    return analyze.summarize([sale("밤", "밤", "특", kg_tuk, price_tuk * kg_tuk),
                              sale("밤", "밤", "상", kg_sang, price_sang * kg_sang)])


def _card(r, name):
    return next(c for c in r["cards"] if c["name"] == name)


def test_등락은_기준_등급끼리만_비교한다():
    # 어제는 상품이 많고 오늘은 특품이 많아도, 같은 등급 값이 그대로면 등락 0%
    prev = _day(6000, 4000, kg_tuk=1000, kg_sang=9000)
    today = _day(6000, 4000, kg_tuk=9000, kg_sang=1000)
    r = analyze.build("2026-11-27", today, prev, [("2026-11-26", prev), ("2026-11-27", today)])
    c = _card(r, "밤")
    assert c["base"] == "특"
    assert c["chg"] == 0
    assert c["price"] == 6000 * 4          # 밤은 4kg 기준


def test_물량_적은_품목은_순위에서_뺀다():
    prev = _day(5000, 4000, kg_tuk=500, kg_sang=100)
    today = _day(7000, 4000, kg_tuk=500, kg_sang=100)
    r = analyze.build("2026-11-27", today, prev, [("2026-11-26", prev), ("2026-11-27", today)])
    assert _card(r, "밤")["thin"]
    assert all(c["name"] != "밤" for c in r["ups"])


def test_평소의_0점6배_미만이면_확인_표시():
    hist = [(f"2026-11-2{i}", _day(5000, 4000)) for i in range(4)]
    today = _day(2000, 4000)
    hist.append(("2026-11-27", today))
    r = analyze.build("2026-11-27", today, hist[-2][1], hist)
    assert any(n["kind"] == "확인" for n in _card(r, "밤")["notes"])


def test_손에_쥐는_금액은_수수료를_뺀다(monkeypatch):
    monkeypatch.setitem(analyze.MY, "freight", {"진주": 100})
    today = _day(5000, 4000)
    r = analyze.build("2026-11-27", today, None, [("2026-11-27", today)])
    m = next(x for x in r["mine"] if x["name"] == "밤")
    assert m["best"]["market"] == "진주"
    assert round(m["best"]["net"]) == round((5000 * (1 - analyze.MY["commission"]) - 100) * 4)


def test_예시_자료로_보고서_전체가_만들어진다():
    hist = run.demo_history()
    r = analyze.build(hist[-1][0], hist[-1][1], hist[-2][1], hist)
    assert r["item_count"] > 50
    assert r["ups"] == sorted(r["ups"], key=lambda c: -c["chg"])
    assert r["flagged"], "예시 자료에는 이상거래가 섞여 있어야 해요"
    assert "매실" in r["mine_off"]
    page = render.report_html(r)
    card = render.card_html(r)
    assert "내 품목" in page and "</html>" in page
    assert len(card) > 1000


# ── 오늘 경매 속보 ──────────────────────────────

def live(prc, each=4, n=10, origin="경남 진주시", market="진주", t="2026-11-28 08:10:00", unit="kg"):
    return {"gds_mclsf_nm": "밤", "gds_sclsf_nm": "밤", "unit_nm": unit, "unit_qty": each, "qty": n,
            "scsbd_prc": prc, "plor_nm": origin, "whsl_mrkt_nm": market, "corp_nm": "중앙청과",
            "corp_gds_vrty_nm": "옥광", "scsbd_dt": t}


def _flash_item(rows, prev):
    return next(x for x in flash.summarize(rows, prev) if x["name"] == "밤")


def test_속보는_0원과_kg아닌_줄을_뺀다():
    it = _flash_item([live(20_000), live(0), live(99_999, unit="개")], [])
    assert it["n"] == 1 and it["pk"] == 5_000


def test_속보는_단위_실수로_보이는_줄을_뺀다():
    rows = [live(20_000) for _ in range(5)] + [live(20_000_000)]
    it = _flash_item(rows, [])
    assert it["n"] == 5 and it["pk"] == 5_000


def test_속보_등락과_하동산():
    it = _flash_item([live(24_000, origin="경남 하동군"), live(16_000)] * 5, [live(16_000)] * 10)
    assert it["pk"] == 5_000 and it["prev"] == 4_000
    assert it["chg"] == 25.0
    assert it["mine"]["pk"] == 6_000


def test_속보는_거래가_적으면_등락을_숨기고_같은_시각까지만_비교한다():
    it = _flash_item([live(24_000)] * 2, [live(16_000)] * 10)
    assert it["chg"] is None                          # 2건뿐이면 등락 숫자를 내지 않음
    now = [live(20_000, t="2026-11-28 08:00:00")] * 5
    prev = [live(16_000, t="2026-11-27 07:00:00")] * 5 + [live(40_000, t="2026-11-27 11:00:00")] * 5
    assert _flash_item(now, prev)["prev"] == 4_000     # 어제 11시 거래는 비교에서 뺌


def test_속보_카톡_글은_200자_이내():
    items = [{"name": f"품목{i}이름이긴편", "pk": 12345, "chg": 12.3, "mine": {"pk": 13000},
              "markets": [{"name": "서울가락"}, {"name": "진주"}]} for i in range(12)]
    assert len(flash.text_message("2026-11-28", "10:00", items)) <= 200


def test_속보는_하동산_값을_맨_앞에():
    rows = [live(24_000, origin="경남 하동군"), live(16_000),
            live(28_000, origin="경남 하동군", market="부산반여"), live(16_000, market="부산반여")] * 3
    prev = [live(20_000, origin="경남 하동군"), live(16_000)] * 5
    it = _flash_item(rows, prev)
    assert it["mine_prev"] == 5_000 and it["mine_chg"] == 30.0
    assert it["markets"][0]["name"] == "부산반여"       # 하동산이 더 비싸게 팔린 시장이 먼저
    line = flash.text_message("2026-11-28", "10:00", [it]).splitlines()[1]
    assert line.startswith("밤 하동 6,500원 ▲30.0%")
    page = flash.page("2026-11-28", "10:00", "2026-11-27", [it])
    assert page.index("하동산") < page.index("모든 산지 평균")


# ── 마트 소매가 (KAMIS) ──────────────────────────────

def test_소매가는_소매_줄만_이름으로_붙인다(monkeypatch):
    from sise import kamis
    rows = [{"product_cls_code": "02", "productName": "단감", "item_name": "단감", "unit": "10개", "dpr1": "9,000"},
            {"product_cls_code": "01", "productName": "단감", "item_name": "단감", "unit": "10개", "dpr1": "18,500",
             "dpr3": "17,000", "lastest_day": "2026-11-27"},
            {"product_cls_code": "01", "productName": "사과", "item_name": "사과", "unit": "10개", "dpr1": "-"}]
    out = kamis.match(rows)
    assert out["단감"]["price"] == 18_500 and out["단감"]["month_ago"] == 17_000
    assert "사과" not in out                      # 값이 없는 품목은 붙이지 않음
    monkeypatch.delenv("KAMIS_KEY", raising=False)
    assert kamis.retail() == {}                   # 키가 없으면 조용히 건너뜀


def test_소매가가_있으면_보고서에_표가_생긴다():
    hist = run.demo_history()
    r = analyze.build(hist[-1][0], hist[-1][1], hist[-2][1], hist)
    assert "마트 소매가" not in render.report_html(r)
    r["retail"] = {"밤": {"kamis": "밤", "price": 12000, "unit": "1kg", "day": "2026-11-27", "month_ago": None}}
    page = render.report_html(r)
    assert page.count("마트 소매가") == 2          # 내 품목 상자 + 소매가 표


# ── 화면 점검 (오해하기 쉬운 숫자) ──────────────────────────────

def test_한줄_요약에_이상거래_품목은_안_쓴다():
    hist = run.demo_history()
    r = analyze.build(hist[-1][0], hist[-1][1], hist[-2][1], hist)
    flagged = {c["name"] for c in r["flagged"]}
    assert not any(n in r["headline"] for n in flagged if n in {c["name"] for c in r["ups"][:2] + r["downs"][:2]})


def test_물량_적은_내_품목은_아래에_한_줄로_회색_등락():
    prev = _day(5000, 4000, kg_tuk=500, kg_sang=100)
    today = _day(9000, 4000, kg_tuk=500, kg_sang=100)
    r = analyze.build("2026-11-27", today, prev, [("2026-11-26", prev), ("2026-11-27", today)])
    page = render.report_html(r)
    assert 'chip flat">▲ 80.0%' in page and "500kg뿐이라 참고만" in page
    assert page.index("거래가 적은 내 품목") < page.index("품목별 시세")
    assert "물량 적음" in render.card_html(r)


def test_포털_관문_오류는_빈_자료가_아니라_장애로_본다(monkeypatch):
    import pytest
    from sise import api

    class R:
        status_code = 200
        text = ""

        def json(self):
            return {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "HTTP_ERROR", "returnAuthMsg": "HTTP 에러",
                                                                 "returnReasonCode": "04"}}}
    monkeypatch.setenv("DATA_GO_KR_KEY", "x")
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: R())
    monkeypatch.setattr(api.time, "sleep", lambda s: None)
    with pytest.raises(api.ServerDown):
        api._get(api.SALE_URL, {})


def test_시장_한두_곳만_연_일요일은_비교_기준에서_뺀다(monkeypatch):
    from datetime import date
    from sise import run
    days = {"2026-12-07": {"_markets": 30, "_kg": 1}, "2026-12-06": {"_markets": 1, "_kg": 1},
            "2026-12-05": {"_markets": 32, "_kg": 1}}
    monkeypatch.setattr(run, "fetch_day", lambda d, m, fresh=False: days.get(d))
    got = [d for d, _ in run.trading_days(date(2026, 12, 7), [], need=2, keep_first=True)]
    assert got == ["2026-12-07", "2026-12-05"]


def test_속보_건별_목록은_시장_산지로_골라_볼_수_있게_담긴다():
    rows = [live(24_000, origin="경남 하동군", t="2026-11-28 09:00:00"), live(16_000, t="2026-11-28 08:00:00"),
            live(0)]
    it = _flash_item(rows, [])
    assert [r["h"] for r in it["rows"]] == [1, 0]          # 최근 낙찰부터, 0원 줄은 빠짐
    assert it["rows"][0]["prc"] == 24_000 and it["rows"][0]["each"] == 4
    page = flash.page("2026-11-28", "10:00", "2026-11-27", [it])
    assert "경매 건별로 보기 (2건)" in page and "하동산만" in page


def test_이상거래_내_품목은_제목에서_빼고_확인_안내():
    from sise import render
    mk = lambda name, chg, notes: {"name": name, "thin": False, "chg": chg, "price": 4_900, "notes": notes}
    r = {"mine": [mk("밤", 6.0, []), mk("건고사리", -32.5, [{"title": "x"}])]}
    line = render.mine_line(r)
    assert "밤은 6.0% 올라" in line
    assert "32.5" not in line and "건고사리는 거래가 고르지 않아" in line
    assert 'chip flat' in render.chip(-32.5, dim=True)
