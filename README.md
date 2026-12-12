# 가격로그 자동 갱신 파이프라인

가격 원본은 `data/prices.json` 하나다. 페이지는 손으로 고치지 않는다.

## 구조

- `data/prices.json` — 상품·카테고리·날짜별 가격 이력의 단일 원본
- `tools/generate.py` — prices.json으로 허브/상품/비교 페이지, llms.txt, llms-full.txt, sitemap.xml 재생성
- `tools/fetch_prices.py` — 쿠팡파트너스 API로 오늘 가격을 가져와 prices.json에 추가 (키 없으면 수동 모드)
- `.github/workflows/price-refresh.yml` — 매일 09:30 KST 수집 → 재생성 → 커밋 → IndexNow 핑

체크리스트(howto) 페이지와 assets는 정적이라 생성기가 건드리지 않는다.

## 수동 갱신 (파트너스 API 승인 전)

1. 쿠팡파트너스 콘솔에서 상품 9개 가격을 확인한다.
2. `data/prices.json` 각 상품 `history`에 오늘 항목을 추가한다.

```json
{"date": "2026-12-13", "checked_at": "2026-12-13T09:30:00+09:00",
 "price": 976890, "list_price": 1970000, "discount_rate": 50}
```

3. `python3 tools/generate.py` 실행 후 커밋한다.
   (워크플로를 수동 실행해도 된다. prices.json만 커밋하면 다음 날 자동 재생성된다.)

같은 날짜 항목을 또 넣으면 마지막 값이 그날 마감가가 된다.
기록이 3일 이상 쌓이면 최저·평균 대비 위치 문구가 자동으로 켜진다.
마지막 확인이 오늘이 아니면 "멈춰 있습니다" 경고가 실제 경과 일수로 표시되고,
오늘 확인하면 경고가 사라진다.

## 파트너스 API 연결 (최종 승인 후)

1. 파트너스 콘솔에서 Access Key / Secret Key를 발급받는다.
2. GitHub 레포 Settings → Secrets and variables → Actions에
   `COUPANG_ACCESS_KEY`, `COUPANG_SECRET_KEY` 두 개를 등록한다.
   키를 코드·파일·채팅에 적지 않는다.
3. 워크플로를 수동 실행해 응답이 맞는지 한 번 확인한다.
   상품 검색 결과에서 productId가 같은 항목의 productPrice를 쓴다.
   검색에서 못 찾은 상품은 기존 값을 유지하고 로그에 남는다.

## 주의

- 쿠팡 웹페이지를 크롤링하지 않는다. 가격 출처는 파트너스 콘솔 수동 확인 또는 공식 API만 쓴다.
- 제휴 링크의 lptag/subid는 prices.json의 site 항목에서 바꾼다.
- 상품을 추가할 때는 prices.json에 상품을 넣고 OG 이미지(assets/og/p-<slug>.png)를 따로 만든다.
