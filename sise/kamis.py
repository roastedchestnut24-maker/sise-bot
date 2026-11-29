"""마트 소매가: KAMIS(농산물유통정보, kamis.or.kr) 일일 가격을 받아 보고서에 붙입니다.

필요한 GitHub Secrets (없으면 이 기능은 조용히 건너뜁니다)
  KAMIS_KEY : KAMIS 에서 발급받은 인증키 (p_cert_key)
  KAMIS_ID  : KAMIS 가입 아이디 (p_cert_id)

  python -m sise.kamis    # 오늘 KAMIS 에 나오는 소매 품목 이름을 data/kamis_catalog.json 에 적고 화면에 보여 줍니다

소매가는 품목마다 단위가 다릅니다(100g, 1kg, 10개 등). 도매가처럼 kg 으로 바꾸지 않고
KAMIS 가 적은 단위 그대로 보여 줍니다. 아직 실제 키로 확인하지 못했으니 처음 받을 때 catalog 를 꼭 보세요.
"""
import json
import os
import re
import sys
from pathlib import Path

import requests

from .config import ITEMS, RETAIL

URL = "https://www.kamis.or.kr/service/price/xml.do"
ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "kamis_catalog.json"


def _keys():
    k, i = os.environ.get("KAMIS_KEY", "").strip(), os.environ.get("KAMIS_ID", "").strip()
    return (k, i) if k and i else None


def _won(v):
    try:
        return int(re.sub(r"[^0-9]", "", str(v)) or 0) or None
    except ValueError:
        return None


def daily():
    """오늘 KAMIS 일일 가격 목록. 키가 없거나 실패하면 None."""
    keys = _keys()
    if not keys:
        return None
    r = requests.get(URL, params={"action": "dailySalesList", "p_cert_key": keys[0], "p_cert_id": keys[1],
                                  "p_returntype": "json"}, timeout=30)
    r.raise_for_status()
    body = r.json()
    if str(body.get("error_code", "000")) != "000":
        raise RuntimeError(f"KAMIS 오류 {body.get('error_code')}: 인증키·아이디를 확인해 주세요")
    rows = body.get("price") or []
    return rows if isinstance(rows, list) else []


def _name(row):
    return (row.get("productName") or row.get("item_name") or "").split("/")[0].strip()


def match(rows):
    """보고서 품목 이름 → 소매가. config.RETAIL 에 적은 KAMIS 이름, 없으면 보고서 이름과 똑같은 KAMIS 품목."""
    retail = {}
    for r in rows:
        if str(r.get("product_cls_code", "01")) != "01":   # 01 소매, 02 도매
            continue
        if _won(r.get("dpr1")):
            retail.setdefault(_name(r), r)
    out = {}
    for item in ITEMS:
        k = RETAIL.get(item["name"], item["name"])
        r = retail.get(k)
        if not r:
            continue
        out[item["name"]] = {"kamis": r.get("item_name") or k, "price": _won(r.get("dpr1")),
                             "unit": (r.get("unit") or "").strip(), "day": r.get("lastest_day") or "",
                             "month_ago": _won(r.get("dpr3"))}
    return out


def retail():
    """보고서에 붙일 소매가. 키가 없거나 실패해도 보고서는 그대로 만들어지도록 {} 를 돌려줍니다."""
    try:
        rows = daily()
    except Exception as e:  # 소매가가 없어도 보고서는 보냅니다
        print(f"  (소매가 못 받음: {e})")
        return {}
    if rows is None:
        return {}
    CATALOG.write_text(json.dumps(sorted({f"{r.get('product_cls_name', '')} / {r.get('item_name', '')} / {r.get('unit', '')}"
                                          for r in rows}), ensure_ascii=False, indent=1), encoding="utf-8")
    out = match(rows)
    print(f"소매가 {len(out)}개 품목")
    return out


def main():
    if not _keys():
        sys.exit("KAMIS_KEY, KAMIS_ID 가 없어요.")
    out = retail()
    print(CATALOG.read_text(encoding="utf-8"))
    for k, v in out.items():
        print(k, v)


if __name__ == "__main__":
    main()
