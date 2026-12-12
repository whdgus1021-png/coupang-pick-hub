#!/usr/bin/env python3
"""쿠팡파트너스 API로 오늘 가격을 가져와 data/prices.json 에 쌓는다.

- 환경변수 COUPANG_ACCESS_KEY / COUPANG_SECRET_KEY 가 없으면
  수동 모드로 보고 아무것도 바꾸지 않고 정상 종료한다.
- 키는 코드나 파일에 적지 않는다. GitHub 레포 시크릿으로만 넣는다.
- 파트너스 최종 승인과 API 키 발급이 끝나야 동작한다.
  발급 후 첫 실행에서 응답 필드(productId, productPrice)를 한 번 확인할 것.

사용법 (레포 루트에서):
    COUPANG_ACCESS_KEY=... COUPANG_SECRET_KEY=... python3 tools/fetch_prices.py
"""
import hashlib
import hmac
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
HOST = "https://api-gateway.coupang.com"
SEARCH_PATH = "/v2/providers/affiliate_open_api/apis/openapi/v1/products/search"


def signed_get(path, query, access_key, secret_key):
    signed_date = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
    message = signed_date + "GET" + path + query
    signature = hmac.new(secret_key.encode(), message.encode(),
                         hashlib.sha256).hexdigest()
    auth = (f"CEA algorithm=HmacSHA256, access-key={access_key}, "
            f"signed-date={signed_date}, signature={signature}")
    req = urllib.request.Request(
        HOST + path + "?" + query,
        headers={"Authorization": auth, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    access_key = os.environ.get("COUPANG_ACCESS_KEY", "").strip()
    secret_key = os.environ.get("COUPANG_SECRET_KEY", "").strip()
    if not access_key or not secret_key:
        print("파트너스 API 키가 없어 수동 모드로 둡니다. prices.json 은 그대로입니다.")
        return 0

    repo_root = Path(__file__).resolve().parent.parent
    data_path = repo_root / "data" / "prices.json"
    data = json.loads(data_path.read_text(encoding="utf-8"))
    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    checked_at = now.strftime("%Y-%m-%dT%H:%M:%S+09:00")

    updated, missed = [], []
    for product in data["products"]:
        keyword = product.get("search_keyword") or product["name"]
        query = urllib.parse.urlencode({"keyword": keyword, "limit": 10})
        try:
            result = signed_get(SEARCH_PATH, query, access_key, secret_key)
        except Exception as e:  # 네트워크/인증 오류는 상품 단위로 보고하고 계속
            missed.append(f"{product['name']}: 조회 실패 ({e})")
            continue
        items = (result.get("data") or {}).get("productData") or []
        match = next((it for it in items
                      if int(it.get("productId", 0)) == int(product["page_key"])), None)
        if not match or not match.get("productPrice"):
            missed.append(f"{product['name']}: 검색 결과에서 같은 상품을 못 찾음")
            continue
        price = int(match["productPrice"])
        prev = product["history"][-1]
        list_price = prev.get("list_price", price)
        discount = round((1 - price / list_price) * 100) if list_price > price else 0
        entry = {"date": today, "checked_at": checked_at, "price": price,
                 "list_price": list_price, "discount_rate": discount}
        if product["history"] and product["history"][-1]["date"] == today:
            product["history"][-1] = entry
        else:
            product["history"].append(entry)
        updated.append(f"{product['name']}: {price:,}원")

    if updated:
        data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    print(f"갱신 {len(updated)}개 / 미확인 {len(missed)}개")
    for line in updated:
        print(" -", line)
    for line in missed:
        print(" !", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
