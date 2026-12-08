# sise-bot 개발 노트

하동 춘희네(밤·고사리·매실·곶감·대봉감 농가)를 위한 농산물 도매시세 알림 봇입니다.
매일 아침 전날 정산 시세 보고서를, 오전 10시쯤 오늘 경매 속보를 카카오톡 '나에게 보내기'로 보냅니다.

- 저장소: `roastedchestnut24-maker/sise-bot` (main 브랜치)
- 공개 페이지: https://roastedchestnut24-maker.github.io/sise-bot/ (GitHub Pages, `docs/` 폴더)
- 실행: GitHub Actions 만 사용. 서버 없음.

## 사용자와 일하는 규칙

- **반드시 한국어로 답합니다.** 영어로 답하면 사용자가 불편해합니다.
- 사용자는 개발자가 아닙니다. 쉬운 말로 설명하고, 코드 용어는 풀어서 씁니다.
- 보고서 문구도 같은 원칙입니다. 농가가 읽는 글이라 "기준 등급", "손에 쥐는 금액" 같은 말을 씁니다.
- 숫자는 지어내지 않습니다. 가정한 값은 "가정"이라고 적습니다.

## 폴더 구조

```
sise/
  config.py      품목(ITEMS 약 70개), 내 품목·내 시장(MY), 기준값
  api.py         공공데이터포털 호출 (정산정보, 실시간 경매정보)
  analyze.py     품목·등급별 kg당 가격 집계, 이상거래 설명, 보고서 자료 만들기
  render.py      보고서 HTML, 카드 HTML → PNG (playwright)
  run.py         정식 보고서 명령: check / build / send
  flash.py       오늘 경매 속보 명령: build / send
  kakao.py       카카오 토큰 갱신, 나에게 보내기
  kamis.py       KAMIS 마트 소매가 (키 없으면 건너뜀)
  item_fetch.py  한 품목의 원자료를 기간으로 모으기 (data/items/품목.csv)
  maesil.py      매실 원자료 모으기 (item_fetch 의 초기 버전)
  probe.py       실시간 경매정보 응답 항목 확인용
.github/workflows/
  daily.yml        매일 시세 보고서 (05:00~11:30, 30분마다 확인 후 한 번만 발송)
  flash.yml        오늘 경매 속보 (매일 10:00)
  item.yml         품목 원자료 모으기 (수동)
  maesil.yml       매실 원자료 모으기 (수동)
  probe.yml        실시간 경매 항목 확인 (수동)
  test.yml         계산 규칙 점검 (sise/·tests/ 바뀔 때 자동)
  kakao-setup.yml  카카오 연결 (처음 한 번)
data/
  history/       날짜별 집계 요약 (2일 이상 지난 날만 저장)
  items/         품목 원자료 CSV (매실.csv 14,507줄)
  sent.json      정식 보고서를 보낸 날짜
  flash_sent.json  속보를 보낸 날짜
  timing.csv     정산 자료가 언제 다 들어왔는지 기록
  catalog.json   API 에 실제로 나오는 품목 이름
  markets.json   도매시장 32곳 코드
docs/            GitHub Pages 로 공개되는 결과물 (index.html, days/, cards/, flash.html, latest.json, flash.json)
```

## 명령

```bash
pip install requests playwright && playwright install chromium

python -m sise.run build --demo          # 가짜 자료로 화면만 만들기 (키 없이 가능)
python -m sise.run check [--force] [--date 2026-11-27]   # 어제 정산이 다 들어왔는지 확인
python -m sise.run build [--date ...]    # 보고서·카드 만들기 → docs/
python -m sise.run send                  # 카톡 보내기
python -m sise.flash build [--date ...]  # 오늘 경매 속보 만들기 → docs/flash.html
python -m sise.flash send [--force]
python -m sise.probe [날짜]              # 실시간 경매정보 항목 보기
```

환경변수(GitHub Secrets 와 같은 이름): `DATA_GO_KR_KEY`, `KAKAO_REST_KEY`, `KAKAO_REFRESH_TOKEN`,
`KAKAO_CLIENT_SECRET`(카카오 앱에서 켠 경우만), `KAMIS_KEY`·`KAMIS_ID`(소매가, 없으면 건너뜀), `GH_PAT`(Actions 에서 새 카카오 토큰을 Secrets 에 다시 저장할 때 씀).
카드 PNG 는 `CHROME_PATH` 가 있으면 그 크롬을 씁니다.

## 자료 출처 (공공데이터포털, 이용허락범위 제한 없음)

| 자료 | 주소 | 특징 |
|---|---|---|
| 정산정보 | `https://apis.data.go.kr/B552845/katSale/trades` | 등급·크기·법인·산지 있음. 다음 날 새벽~오전에 채워짐 |
| 실시간 경매정보 | `https://apis.data.go.kr/B552845/katRealTime2/trades2` | **등급·크기 없음.** 낙찰가·시각·산지(시군)·법인·품종·포장 있음 |

- 정산정보 주요 항목: `trd_clcln_ymd, whsl_mrkt_nm, gds_mclsf_nm, gds_sclsf_nm, grd_nm, sz_nm, corp_nm, plor_nm, unit_qty, unit_nm, unit_tot_qty, totprc`
- 실시간 주요 항목: `scsbd_prc`(낙찰가, 포장 1개당), `scsbd_dt`, `qty`, `unit_qty`, `unit_nm`, `plor_nm`, `corp_nm`, `corp_gds_vrty_nm`, `trd_se`
- 조건은 `cond[항목::EQ]=값`, 받을 항목은 `selectable=a,b,c` 로 줍니다.
- 정산정보에서 `sz_nm, corp_nm, plor_nm` 은 거부될 때가 있어 `api.sale_day` 가 하나씩 빼고 다시 받습니다.
- 정산 자료는 발표 시각이 따로 없고 조금씩 채워집니다. 새벽 1시 반에는 32곳 중 29곳, 평소 물량의 69% 수준이었습니다.
- 실시간 자료에는 낙찰가 0원인 줄이 섞여 있어 걸러야 합니다.
- 정산정보와 실시간의 품목 코드는 서로 다릅니다. 실시간은 시장 단위로 통째로 받아 이름으로 고릅니다.

## 계산 규칙 (바꾸면 숫자가 달라지니 주의)

- 가격은 **kg 단위 거래만** 쓰고 `totprc / unit_tot_qty` 로 kg당 값을 낸 뒤, 품목의 기준 포장 단위(`unit_kg`)로 환산합니다.
- 등락은 **품목마다 기준 등급 하나**로만 비교합니다. 등급을 섞어 평균을 내면 좋은 등급이 많이 나온 날 값이 오른 것처럼 보입니다.
- 소분류명에 "수입"이 들어간 거래는 모든 품목에서 뺍니다. 품목별 `exclude` 도 있습니다(밤의 생율 등).
- 기준 등급은 지난 기록 전체에서 물량이 가장 많은 등급으로 고정합니다(`_base_grade`). 날마다 등급이 바뀌어 등락이 튀는 것을 막습니다.
- 기준 등급 거래가 1톤(`THIN_KG`) 미만이면 "물량 적음"으로 표시하고 등락 순위에서 뺍니다. 원래 물량이 적은 품목은 `thin_kg` 로 따로 둡니다(건고사리 100kg, 생고사리 300kg, 곶감 500kg — 가정값).
- 거래 시장이 8곳(`run.MIN_MARKETS`) 미만인 날(일요일 등)은 비교 대상 거래일로 치지 않습니다.
- 내 품목의 "가장 비싼 곳"은 그 시장 물량이 100kg 이상이고 전국 물량의 3% 이상일 때만 고릅니다.
- 가격이 최근 7일 중앙값의 0.6배 미만이거나 1.6배 초과면 "확인" 표시를 붙입니다.
- 이상거래: 등급 역전(비중 5% 이상, 차이 12% 이상), 등급 미표기 30% 이상, 하루 25% 이상 변동, 시장별 2배/0.5배 이탈. 카드를 펼치면 품종·크기·포장·시장 구성으로 이유를 설명합니다.
- 내 품목(`MY`): 산지(`plor_nm`)에 "하동"이 들어간 거래를 내 산지로 봅니다. 손에 쥐는 금액 = 경락가 × (1 − 수수료 7%) − 운송비.
- 속보(flash)는 등급이 없어 **등급을 가리지 않은 kg당 평균**입니다. 중앙값의 1/5 미만, 5배 초과인 줄은 단위 입력 실수로 보고 뺍니다. 정식 보고서보다 등락이 크게 나옵니다(예: 밤 +11.5% vs +27.1%).

## 발송 흐름

- **정식 보고서 (daily.yml):** 05:00~11:30 에 30분마다 실행합니다. 어제 정산이 "시장 수 평소−1 이상, 물량 중앙값의 75% 이상"이면 만들고 보냅니다. `data/sent.json` 에 기록해 하루 한 번만 보냅니다. 11시(`SEND_DEADLINE_HOUR`)가 되면 덜 찼어도 보냅니다. 안 보낸 실행은 `data/history`, `data/timing.csv` 만 커밋합니다.
- **경매 속보 (flash.yml):** 10:00 에 내 시장 6곳의 오늘 실시간 자료와 직전 경매일 자료를 받아 비교합니다. 자료가 없으면(휴장일) 보내지 않습니다.
- 카카오 refresh token 은 쓸 때마다 바뀔 수 있어, 새 값이 나오면 `.new_refresh_token` 에 적고 워크플로가 `GH_PAT` 로 Secrets 에 다시 저장합니다.
- 두 워크플로가 같은 저장소에 커밋하므로 push 전에 `git pull --rebase` 를 합니다.
- 카카오 글자 템플릿은 200자까지입니다. 카드 이미지는 Pages 에 올라간 뒤(약 60초) 보내야 미리보기가 뜹니다.

## 겪은 문제와 주의점

- **`analyze.SIG`:** 품목 목록이나 집계 형식이 바뀌면 값이 달라져 과거 기록을 다시 받습니다. 첫 실행이 10~20분 걸립니다. 형식을 바꾸면 SIG 뒤의 `-v4` 숫자를 올리세요.
- **같은 이름의 함수 두 개(`_top`)** 때문에 보고서가 통째로 실패한 적이 있습니다. 지금은 `_top` / `_share` 로 나눴습니다. 올리기 전에 `python -m sise.run build --demo` 와 실제 자료로 한 번 돌려 보세요. `python -m pytest -q` 로 계산 규칙 점검도 돌리세요.
- **2026-12-03 공공데이터포털 장애:** 정산·실시간 둘 다 `{"OpenAPI_ServiceResponse":{"cmmMsgHeader":{"returnReasonCode":"04","returnAuthMsg":"HTTP 에러"}}}` 만 돌려줬습니다. 예전 코드는 이걸 "자료 없음"으로 읽어 11시에 휴장일로 처리했습니다. 지금은 `api.ServerDown` 으로 구분해 휴장일로 보지 않고, 보고서는 12~18시 매시, 속보는 11~13시에 다시 확인합니다. 원래 응답은 `probe.yml` 로 볼 수 있습니다. 테스트 발송은 daily.yml 수동 실행에서 "저장된 기록으로 만들기"를 켜면 API 없이 됩니다.
- 저장소는 봇이 매일 커밋합니다. 작업 전에 `git pull` 부터 하세요.
- 카드 PNG 가 넘치지 않게, 내 품목 상자가 있을 때는 타일을 숨깁니다.
- 디자인 방향(2026-12 개편): 휴대폰 앱 화면. 짙은 초록(`--g:#1F5D3D`) 한 가지, 오름 빨강·내림 파랑만 의미색, 숫자는 Gabarito, 글은 Pretendard. 위 초록 머리띠에 날짜 이동(‹ ›, `days/list.json`)과 탭, 아래 탭바(정산 보고서/오늘 경매 속보). 크림색 바탕·둥근 상자 반복·알약 모양 칩·가운뎃점(·)으로 이은 글·"TOP 3"·"→"·클립아트 아이콘은 사용자가 "AI 날림 느낌"이라고 해서 뺐습니다. 작은 칸 대신 문장으로 씁니다.
- 2026-12 플러그인 점검(dashboard-design:review, ui-ux-pro-max, humanizer) 반영: 물량 적은 내 품목은 등락을 회색으로 낮추고 경고 문장, 카드엔 "물량 적음". 한 줄 요약에는 이상거래 품목을 쓰지 않음. 글자 14px 이상·대비 4.5:1 이상. 문장은 장부 메모체("내 시장 최고는 ○○ ○원. 수수료 7% 빼면 ○원 남음.").
- 화면 색·글꼴은 `render.BASE_CSS` 한 곳에 있고 속보(`flash.py`)도 같이 씁니다. 웹 화면은 휴대폰 어두운 모드를 따르고, 카드 PNG 는 늘 밝은 색(`render.UP/DOWN/BRAND` 등)으로 그립니다.
- 보고서의 품목은 한 줄 목록이고 누르면 등급별 가격·흐름·이상거래 설명이 펼쳐집니다. 이름 찾기 칸(별칭 `render.ALIAS`)과 분류 버튼이 있고 내 품목이 맨 위입니다.
- 내 품목 카드: 기준 등급 전국 평균, 가장 비싼 시장과 수수료 뺀 금액, 내 시장 막대, 하동산 값(같은 포장 단위, 등급 섞인 값). 물량 적은 내 품목은 아래 "거래가 적은 내 품목" 목록으로 내립니다.
- 카톡 글: 물량 많은 내 품목부터 한 줄씩 `대봉감 10kg 12,000원 ▼7.8%, 하동산(전 등급) 15,100원`, 그다음 물량 적음, 값 확인 필요(이상거래), 시장 분위기, 정산이 75% 미만이면 그 안내.
- 이상거래가 붙은 품목은 등락을 회색으로 낮추고 "확인 필요"를 붙입니다(제목 문장·카드·순위·목록 모두). 카드는 이상거래 없는 품목, 물량 많은 순으로 5개까지.
- 운송비(`MY["freight"]`)가 비어 있는 동안은 "수수료 7%만 뺀 값, 운송비는 아직 안 뺐어요"와 1·2위 시장 차이를 같이 씁니다.
- 하동산 값은 모든 등급을 합친 값이라 비교 대상(전국 모든 등급 평균)을 문장에 같이 적습니다. 같은 등급끼리 비교하려면 집계 형식을 바꿔야 합니다(SIG 올림).
- 2026-12 2차 전문가 평가 반영: 둥근 모서리 12px/8px, 그림자 대신 얇은 선, 카드 안 색 상자 없앰, 분류는 밑줄 글자 탭.
- 속보: 직전 경매일은 오늘 마지막 낙찰 시각까지만 잘라 비교, 5건·100kg 미만이면 등락을 안 보여 줌, 50% 넘는 등락은 회색. "경매 건별로 보기"에서 산지(하동산만)·시장·품종·포장으로 골라 볼 수 있습니다(최대 300건).
- 카카오 로그인(redirect `https://localhost:3000`)은 주소창이 있는 일반 브라우저에서 해야 code 를 복사할 수 있습니다.
- Actions 에서 `actions/checkout@v4`, `actions/setup-python@v5` 의 Node 20 경고가 뜹니다. 아직 동작합니다.
- 제철 품목 중 두릅·쑥·머위·블루베리·옥수수는 API 의 실제 이름을 아직 확인하지 못했습니다. 철이 오면 `data/catalog.json` 을 보고 `mid`/`small` 을 맞추세요.

## 남은 일

1. **운송비·수수료 입력:** `config.MY["freight"]` 가 비어 있습니다. 시장별 원/kg 을 사용자에게 받아 넣으면 실수령 추정이 정확해집니다.
2. **농협 수매가 붙이기:** 공개 창구가 없습니다. 후보는 ① 임산물유통정보시스템(`forestinfo.or.kr/public/sifp/selectPrinfoStList.do`, 밤·고사리·곶감·떫은감의 지역별 "생산지" 시세, 매실 없음, 하동 밤 값은 수매가와 달라 참고용) ② 네이버 뉴스 검색 API 로 "밤 수매가", "매실 수매가" 기사 수집(키 필요) ③ 하동군청 정보공개청구.
3. **소매가:** `sise/kamis.py` 와 보고서 표는 만들어 두었습니다. 사용자가 KAMIS 키를 발급해 Secrets 에 `KAMIS_KEY`·`KAMIS_ID` 를 넣으면 붙습니다. 이 작업 환경에서는 kamis.or.kr 에 접속이 막혀 실제 응답 항목(`dailySalesList` 의 productName·item_name·unit·dpr1·dpr3·product_cls_code)을 확인하지 못했습니다. 첫 실행 뒤 `data/kamis_catalog.json` 을 보고 이름이 다른 품목은 `config.RETAIL` 에 적으세요.
4. **테스트:** `tests/test_sise.py` (25개, `python -m pytest -q`). 코드를 올리면 `test.yml` 이 자동으로 돌립니다. 계산 규칙을 바꾸면 테스트도 같이 고치세요.
5. **속보 다듬기:** 사용자 의견대로 하동산 값을 맨 앞에 크게 두었습니다(카톡 글 `밤 하동 6,500원 ▲30.0% (전체 5,800)`, 등락은 직전 경매일 하동산과 비교). 더 의견이 오면 반영합니다.
6. **스마트스토어 도구(검토 중):** 매실·깐매실을 스마트스토어에 팔 계획이 있습니다. 네이버 검색광고 API 로 키워드 검색량·순위를 받아 알려 주는 기능은 가능합니다. 가짜 클릭·가짜 리뷰 같은 순위 조작은 만들지 않습니다.

## 함께 만든 문서

- 2026 매실 도매시세 리포트: https://claude.ai/artifact/857mKPH3ZoNDeZUdunDy8n
- 매실 스마트스토어 신규 진입 전략과 네이버 쇼핑광고 계획: https://claude.ai/artifact/Gg6QmXj7yez8cELLtFh8Ep
