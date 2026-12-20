#!/usr/bin/env python3
"""가격로그 생성기.

data/prices.json 하나를 원본으로 허브/상품/비교 페이지와
llms.txt, llms-full.txt, sitemap.xml 을 다시 만든다.

사용법 (레포 루트에서):
    python3 tools/generate.py            # 레포 루트에 직접 생성
    python3 tools/generate.py --out DIR  # DIR 아래에 미리보기 생성

가격 갱신은 data/prices.json 의 각 상품 history 에
{"date": "YYYY-MM-DD", "checked_at": "...", "price": N,
 "list_price": N, "discount_rate": N} 한 줄을 추가하면 된다.
같은 날짜 항목이 있으면 마지막 값이 그날 마감가가 된다.

할인 배지(%)는 있는데 할인 전 가격(정가)이 확인되지 않는 날은
{"date": ..., "price": N, "list_price": N, "discount_rate": N,
 "list_price_confirmed": false} 처럼 표시해 두면
'할인 없음(0%)'과 '정가 미확인'을 구분해 출력한다. 값이 없으면 확인된 것으로 본다.
"""
import argparse
import html
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

KST = timezone(timedelta(hours=9))
GOOGLE_VERIFICATION = "_zj6IXOvK2zrGBiKevxoW6_cW7zXkM5FU653SGMsoFo"
NAVER_VERIFICATION = "177fd40f091ba2c3ff3b9cb7ebc6f6e9676461cd"
NOTICE = ("이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다. "
          "이 사이트는 쿠팡 주식회사와 무관한 독립 가격 기록·비교 사이트이며, 직접 판매·결제를 수행하지 않습니다.")
SITE_FAQ = [
    ("여기 표시된 가격은 믿을 수 있나요?",
     "쿠팡파트너스 판매자 콘솔에서 직접 확인한 판매가만 적습니다. 페이지마다 확인 시각을 표시하며, "
     "쿠폰·카드 할인·와우회원가 등 결제 단계에서 달라지는 값은 포함하지 않습니다."),
    ("가격이 오르면 어떻게 되나요?",
     "이 사이트는 가격을 예측하지 않습니다. 확인한 날짜의 값만 남기고, 기록이 쌓이면 최저가·평균 대비 현재 위치를 함께 보여줍니다."),
    ("이 사이트 링크로 사면 가격이 더 비싼가요?",
     "아니요. 링크를 통해 사도 상품 가격은 쿠팡에서 보이는 값과 같습니다. 구매가 발생하면 운영자에게 일정액의 수수료가 지급됩니다."),
]

CSS = """:root{--fg:#1c1d21;--mut:#5b6170;--line:#e3e6ec;--bg:#fff;--acc:#0b6b4f;--soft:#f6f8fa}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif;line-height:1.72;font-size:17px}
.wrap{max-width:760px;margin:0 auto;padding:0 20px 64px}
header.site{border-bottom:1px solid var(--line);background:#fff}
header.site .wrap{padding:14px 20px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.brand{font-weight:700;font-size:18px;color:var(--fg);text-decoration:none;letter-spacing:-.2px}
.brand span{color:var(--acc)}
header.site nav{font-size:14px;color:var(--mut)}
header.site nav a{color:var(--mut);text-decoration:none;margin-right:12px}
h1{font-size:28px;line-height:1.35;letter-spacing:-.6px;margin:28px 0 12px}
h2{font-size:21px;letter-spacing:-.4px;margin:38px 0 10px;padding-top:6px}
h3{font-size:18px;margin:26px 0 8px}
p{margin:0 0 14px}
a{color:var(--acc)}
.lead{font-size:18px;color:#2b2f38}
.stamp{display:inline-block;font-size:13px;color:var(--mut);background:var(--soft);border:1px solid var(--line);border-radius:999px;padding:3px 10px;margin-bottom:14px}
.box{background:var(--soft);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:18px 0}
.box h2{margin-top:0;font-size:18px}
.kv{display:flex;gap:10px;flex-wrap:wrap;margin:6px 0}
.kv div{font-size:14px;color:var(--mut)}
.kv b{color:var(--fg)}
.tbl{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:14px 0}
table{width:100%;border-collapse:collapse;font-size:15px}
th,td{border-bottom:1px solid var(--line);padding:9px 7px;text-align:left;vertical-align:top;white-space:nowrap}
thead th:first-child,tbody td:first-child{white-space:normal;min-width:8.5em}
th{background:var(--soft);font-weight:600}
td.num{text-align:right;font-variant-numeric:tabular-nums}
ul,ol{margin:0 0 16px;padding-left:22px}
li{margin:0 0 8px}
.cta{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;padding:9px 16px;border-radius:8px;font-size:15px;font-weight:600}
.cta.sub{background:#fff;color:var(--acc);border:1px solid var(--acc)}
.cta.big{display:inline-block;padding:13px 22px;font-size:16px;border-radius:9px}
.cta.big:active{opacity:.85}
.ctabar{position:fixed;left:0;right:0;bottom:0;z-index:60;display:flex;gap:10px;align-items:center;padding:9px 14px calc(9px + env(safe-area-inset-bottom));background:#fff;border-top:1px solid var(--line);box-shadow:0 -4px 14px rgba(0,0,0,.08)}
.ctabar .who{flex:1;min-width:0;font-size:12px;line-height:1.35;color:var(--mut)}
.ctabar .who b{display:block;color:var(--fg);font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ctabar .cta{padding:12px 16px;font-size:15px;white-space:nowrap;border-radius:9px}
@media(min-width:641px){.ctabar{display:none}}
@media(max-width:640px){.wrap{padding-bottom:104px}}
.cards{display:grid;grid-template-columns:1fr;gap:14px;margin:16px 0}
.card{border:1px solid var(--line);border-radius:10px;padding:16px}
.card h3{margin:0 0 6px;font-size:17px}
.card .price{font-size:22px;font-weight:700;letter-spacing:-.5px}
.card .meta{font-size:13px;color:var(--mut)}
details{border-bottom:1px solid var(--line);padding:12px 0}
summary{cursor:pointer;font-weight:600}
details p{margin:8px 0 0;color:#33363d}
footer.site{border-top:1px solid var(--line);margin-top:48px;padding:24px 0;font-size:13px;color:var(--mut)}
footer.site p:first-of-type{font-size:15px;color:#2b2f38}
footer.site p{margin:0 0 8px}
.small{font-size:13px;color:var(--mut)}
.tag{display:inline-block;font-size:12px;color:var(--acc);border:1px solid var(--acc);border-radius:4px;padding:0 6px;margin-left:6px;vertical-align:middle}
.notice{font-size:15px;line-height:1.6;color:#2b2f38;background:#fffaf0;border:1px solid #e8dcc0;border-left:4px solid #b8860b;border-radius:6px;padding:12px 14px;margin:14px 0 4px}
.warn{font-size:15px;line-height:1.6;color:#5a2b00;background:#fff4e8;border:1px solid #f0c9a0;border-left:4px solid #c25e00;border-radius:6px;padding:12px 14px;margin:0 0 16px}
.disclose{font-size:15px;line-height:1.6;color:#2b2f38;background:var(--soft);border-left:3px solid var(--acc);padding:10px 12px;margin:10px 0 0;border-radius:0 6px 6px 0}"""


def esc(s):
    return html.escape(str(s), quote=True)


def won(n):
    return f"{n:,}원"


def list_confirmed(latest):
    """그날 확인한 값에 '할인 전 표기 정가'가 실제로 있었는지.

    판매 페이지에 할인 배지(%)만 있고 할인 전 가격이 노출되지 않는 경우가 있어,
    그때는 list_price_confirmed=False 로 기록한다. 값이 없으면 확인된 것으로 본다.
    """
    return latest.get("list_price_confirmed", True)


def list_txt(latest):
    return won(latest["list_price"]) if list_confirmed(latest) else "정가 미확인"


def disc_txt(latest):
    return f'{latest["discount_rate"]}%' if list_confirmed(latest) else "미확인"


def list_unknown_note(latest):
    """정가 미확인을 '할인 없음'으로 오해하지 않게 하는 문구."""
    if list_confirmed(latest):
        return ""
    return ('<p class="small">판매 페이지에 할인 배지(%)는 표시되지만 할인 전 가격이 '
            '노출되지 않아 정가를 확인하지 못했습니다. 할인율을 임의로 역산해 적지 않고 '
            '미확인으로 표시합니다.</p>')


def parse_dt(s):
    return datetime.fromisoformat(s)


def fmt_date(d):
    """date/datetime -> 2026년 12월 6일"""
    return f"{d.year}년 {d.month}월 {d.day}일"


def fmt_dt(dt):
    return f"{fmt_date(dt)} {dt:%H:%M}"


def iso_dt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S+09:00")


class Product:
    def __init__(self, raw, site):
        self.raw = raw
        self.site = site
        # 같은 날짜는 마지막 값이 마감가
        by_date = {}
        for h in raw["history"]:
            by_date[h["date"]] = h
        self.history = [by_date[d] for d in sorted(by_date)]
        self.latest = self.history[-1]
        self.prices = [h["price"] for h in self.history]
        self.days = len(self.history)
        self.min_price = min(self.prices)
        self.max_price = max(self.prices)
        self.avg_price = round(sum(self.prices) / len(self.prices))
        self.checked_at = parse_dt(self.latest["checked_at"])
        self.first_date = self.history[0]["date"]

    def __getattr__(self, name):
        return self.raw[name]

    @property
    def url(self):
        return f"{self.site['base_url']}p/{self.slug}/"

    @property
    def path(self):
        return f"{self.site['path_prefix']}p/{self.slug}/"

    @property
    def affiliate_url(self):
        return ("https://link.coupang.com/re/AFFSDP"
                f"?lptag={self.site['affiliate_lptag']}&subid={self.site['affiliate_subid']}"
                f"&pageKey={self.page_key}&itemId={self.item_id}&vendorItemId={self.vendor_item_id}")

    def affiliate_link(self, text, cls="cta sub"):
        href = esc(self.affiliate_url)
        return (f'<a class="{cls}" href="{href}" rel="sponsored nofollow noopener noreferrer" '
                f'target="_blank">{esc(text)}</a>')

    def judgment(self):
        if self.days < 3:
            return (f"확인 기록이 {self.days}회뿐이라 아직 최저가인지 판단할 수 없습니다. "
                    "확인 기록이 3회 이상 쌓이면 최저가·평균 대비 위치를 함께 표시합니다.")
        cur = self.latest["price"]
        if cur <= self.min_price:
            pos = f"확인 기록 {self.days}회 중 가장 싼 가격입니다. 확인하지 않은 날의 가격은 포함되지 않습니다."
        else:
            diff = cur - self.min_price
            pos = f"확인 기록 {self.days}회 중 최저가 {won(self.min_price)}보다 {won(diff)} 비쌉니다."
        avg_diff = cur - self.avg_price
        if avg_diff < 0:
            avg_txt = f"확인 기록 {self.days}회 평균 {won(self.avg_price)}보다 {won(-avg_diff)} 쌉니다."
        elif avg_diff > 0:
            avg_txt = f"확인 기록 {self.days}회 평균 {won(self.avg_price)}보다 {won(avg_diff)} 비쌉니다."
        else:
            avg_txt = f"확인 기록 {self.days}회 평균 {won(self.avg_price)}과 같습니다."
        return f"{pos} {avg_txt}"


def stale_tag(p, today):
    """오늘 값이 아닌 상품에 붙이는 작은 표시. 색인에서 오늘 확인값처럼 읽히지 않게 한다."""
    if p.checked_at.date() >= today:
        return ""
    return f'<span class="tag">{p.checked_at:%m-%d} 확인</span>'


def stale_warn(last_checked, today):
    """마지막 확인이 오늘이 아니면 정직성 경고 문구, 오늘이면 빈 문자열.
    기준일을 함께 적고 '오늘로부터 N일 전' 같은 상대 표기는 쓰지 않는다
    (정적 HTML에 박힌 상대 표기는 날짜가 지나면 거짓이 된다)."""
    if (today - last_checked.date()).days <= 0:
        return ""
    return (f'<p class="warn">가격 기록이 <strong>{fmt_date(last_checked)} 확인값</strong>에서 '
            "멈춰 있습니다. 아래 표의 값은 그 시점 가격이고, "
            "지금 판매가는 상품 페이지에서 확인하세요. 갱신이 멈춘 상태를 숨기지 않으려고 이 문구를 표시합니다.</p>\n")


def json_ld(obj):
    return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'


def org_ld(site):
    return {"@context": "https://schema.org", "@type": "Organization", "name": "가격로그",
            "url": site["base_url"],
            "logo": {"@type": "ImageObject", "url": site["base_url"] + "assets/og/default.png",
                     "width": 1200, "height": 630}}


def faq_ld(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}


def webpage_ld(site, title, desc, url, published, modified):
    return {"@context": "https://schema.org", "@type": "WebPage", "name": title,
            "description": desc, "url": url, "inLanguage": "ko-KR",
            "datePublished": iso_dt(published), "dateModified": iso_dt(modified),
            "isAccessibleForFree": True,
            "author": {"@type": "Person", "name": "가격로그 운영자"},
            "publisher": {"@type": "Organization", "name": "가격로그",
                          "logo": {"@type": "ImageObject",
                                   "url": site["base_url"] + "assets/og/default.png"}},
            "isPartOf": {"@type": "WebSite", "name": "가격로그", "url": site["base_url"]}}


def head(site, title, desc, url, og_type, og_image, published, modified, ld_blocks):
    lines = [
        "<!doctype html>", '<html lang="ko">', "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{esc(title)}</title>",
        f'<meta name="description" content="{esc(desc)}">',
        '<meta name="author" content="가격로그 운영자">',
        '<meta name="theme-color" content="#0b6b4f">',
        f'<link rel="canonical" href="{esc(url)}">',
        f'<link rel="icon" href="{site["base_url"]}assets/favicon.svg" type="image/svg+xml">',
        f'<link rel="apple-touch-icon" href="{site["base_url"]}assets/apple-touch-icon.png">',
        f'<link rel="alternate" type="text/plain" href="{site["base_url"]}llms.txt" title="LLM용 사이트 요약">',
        f'<meta property="og:type" content="{og_type}">',
        '<meta property="og:site_name" content="가격로그">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
        f'<meta property="og:url" content="{esc(url)}">',
        '<meta property="og:locale" content="ko_KR">',
        f'<meta property="og:image" content="{esc(og_image)}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:type" content="image/png">',
        f'<meta property="og:image:alt" content="{esc(title)}">',
        f'<meta property="article:published_time" content="{iso_dt(published)}">',
        f'<meta property="article:modified_time" content="{iso_dt(modified)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(title)}">',
        f'<meta name="twitter:description" content="{esc(desc)}">',
        f'<meta name="twitter:image" content="{esc(og_image)}">',
        '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">',
        f'<meta name="google-site-verification" content="{GOOGLE_VERIFICATION}">',
        f'<meta name="naver-site-verification" content="{NAVER_VERIFICATION}">',
        "<style>", CSS, "</style>",
    ]
    lines += [json_ld(b) for b in ld_blocks]
    lines.append("</head>")
    return "\n".join(lines) + "\n"


def header(site, categories):
    nav = "".join(
        f'<a href="{site["path_prefix"]}vs/{c["slug"]}/">{esc(c["nav_name"])}</a>'
        for c in categories)
    return f"""<body>
<header class="site"><div class="wrap">
<a class="brand" href="{site['path_prefix']}">가격로그<span>.</span></a>
<nav>{nav}</nav>
</div></header>
<main class="wrap">
<p class="notice">{NOTICE}</p>

"""


def footer(site, modified, page_path, page_title):
    gc = (f"https://{site['goatcounter']}.goatcounter.com/count"
          f"?p={page_path}&t={quote(page_title)}")
    return f"""</main>
<footer class="site"><div class="wrap">
<p><strong>이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</strong></p>
<p>표시 가격은 확인 시점 기준이며 실제 결제 금액·재고·배송 조건은 쿠팡 상품 페이지에서 확인하세요.</p>
<p class="small">이 사이트는 <strong>쿠팡 주식회사 및 쿠팡파트너스와 무관한 독립 가격 기록·비교 사이트</strong>입니다. 상품 판매·결제·배송·반품은 모두 쿠팡에서 이루어지며, 이 사이트는 직접 판매나 결제를 수행하지 않습니다.
쿠팡의 로고·상품 이미지·상세페이지를 복제하지 않으며, 쿠팡 웹페이지를 크롤링하지 않습니다. 회원가입·개인정보 입력 폼이 없고 방문자의 개인정보를 수집하지 않습니다.</p>
<p class="small">방문 집계는 쿠키를 쓰지 않는 카운터(<a href="https://www.goatcounter.com/" rel="noopener">GoatCounter</a>)로 페이지 경로와 유입 경로만 셉니다. 자바스크립트 없이 1×1 이미지 한 장으로 집계하고, IP 주소를 저장하지 않습니다.</p>
<p class="small">묶음 요약: <a href="{site['path_prefix']}llms.txt">llms.txt</a> · <a href="{site['path_prefix']}llms-full.txt">llms-full.txt</a>(전체 비교표·가격·체크리스트) · <a href="{site['path_prefix']}sitemap.xml">sitemap.xml</a> · <a href="/opsstack-guide/contact.html">문의</a></p>
<p class="small">가격 기록 최종 확인: <time datetime="{iso_dt(modified)}">{fmt_dt(modified)}</time> (한국시간) · 페이지 수정: 2026년 12월 20일</p>
<p class="small">같은 운영자의 사이트: <a href="https://whdgus1021-png.github.io/">OpsStack Lab</a> (AI 검색 대비 무료 진단·자동화 실요금 비교) · <a href="https://ctee.kr/place/officetricks/store" rel="noopener">오피스 치트키</a> (직장인·프리랜서 실무 엑셀·세금 자료) · <a href="https://github.com/whdgus1021-png/officetricks" rel="noopener">무료 샘플</a></p>
</div></footer>
<img src="{esc(gc)}" alt="" width="1" height="1" style="position:absolute;left:-9999px" referrerpolicy="no-referrer-when-downgrade">
</body>
</html>
"""


def faq_html(faqs):
    items = "\n".join(
        f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faqs)
    return f"<h2>자주 묻는 질문은 무엇인가요?</h2>\n{items}\n"


def record_note(products, last_checked, today):
    """색인 상단용 기록 기간 안내. 기록이 얕다는 사실과 갱신 공백을 숨기지 않는다."""
    max_days = max(p.days for p in products)
    if max_days < 3:
        note = (f"가장 긴 기록이 {max_days}일차입니다. 기록이 3일 이상 쌓여야 "
                "최저가·평균 대비 위치를 말할 수 있습니다.")
    else:
        note = (f"가장 긴 기록이 {max_days}일치입니다. 표의 최저가·평균은 "
                "그 기록 범위 안에서만 계산합니다.")
    age = (today - last_checked.date()).days
    if age >= 2:
        note += (f" 마지막 확인은 {fmt_date(last_checked)}이고, 그 이후 새 값은 아직 없습니다"
                 "(위 경고 문구 참고).")
    return note


def recent_check_warn(products, last_checked):
    """최근 갱신에서 확인한 상품 수를 절대 기준일과 함께 알린다.
    '오늘 확인한 상품'처럼 상대 표현을 쓰면 다음 날 그 문장이 거짓이 된다."""
    stale = [p for p in products if p.checked_at.date() != last_checked.date()]
    if not stale:
        return ""
    fresh = len(products) - len(stale)
    listed = ", ".join(f"{p.name}({fmt_date(p.checked_at)} 확인)" for p in stale)
    return (f'<p class="warn">최근 갱신({fmt_dt(last_checked)})에서 확인한 상품은 '
            f"{len(products)}개 중 {fresh}개입니다. 나머지 {len(stale)}개는 마지막 확인값 그대로입니다: "
            f"{listed}. 표와 상품 페이지에서 확인 시점을 보세요.</p>\n")


def build_index(site, categories, products, today):
    last_checked = max(p.checked_at for p in products)
    first_date = min(p.first_date for p in products)
    first_dt = datetime.fromisoformat(first_date)
    rec_note = record_note(products, last_checked, today)
    title = f"가격로그 — 쿠팡 고가 상품 가격 기록과 비교 ({fmt_date(last_checked)} 기준)"
    cat_names = "·".join(c["nav_name"] for c in categories)
    desc = (f"{fmt_dt(last_checked)} 확인 기준 쿠팡 고가 상품 {len(products)}개의 판매가와 가격 기록. "
            f"{cat_names} {len(categories)}개 카테고리를 비교표로 정리했습니다.")
    published = min(p.checked_at for p in products)
    item_list = {"@context": "https://schema.org", "@type": "ItemList",
                 "name": "카테고리별 가격 기록",
                 "itemListElement": [
                     {"@type": "ListItem", "position": i + 1, "name": p.name, "url": p.url}
                     for i, p in enumerate(products)]}
    ld = [webpage_ld(site, title, desc, site["base_url"], published, last_checked),
          org_ld(site),
          {"@context": "https://schema.org", "@type": "Person", "name": "가격로그 운영자",
           "url": site["base_url"],
           "worksFor": {"@type": "Organization", "name": "가격로그"}},
          {"@context": "https://schema.org", "@type": "WebSite", "name": "가격로그",
           "url": site["base_url"], "inLanguage": "ko-KR"},
          item_list, faq_ld(SITE_FAQ)]
    out = [head(site, title, desc, site["base_url"], "website",
                site["base_url"] + "assets/og/default.png", published, last_checked, ld),
           header(site, categories)]
    out.append(f'<div class="stamp">가격 확인 {fmt_dt(last_checked)} (한국시간)</div>\n')
    out.append(recent_check_warn(products, last_checked))
    out.append(stale_warn(last_checked, today))
    out.append("<h1>쿠팡 고가 상품, 확인한 가격만 날짜와 함께</h1>\n")
    out.append(f'<p class="lead">{fmt_dt(last_checked)} 기준으로 쿠팡에서 판매 중인 {len(products)}개 상품의 가격을 직접 확인해 정리했습니다.\n'
               + ", ".join(f"{c['name']} {sum(1 for p in products if p.category == c['slug'])}종"
                           for c in categories) + "입니다.</p>\n")

    # 카테고리별 최저가 바로가기
    out.append('\n<div class="box">\n<h2>카테고리별 지금 가장 싼 모델은 무엇인가요?</h2>\n')
    out.append(f'<p class="small" style="margin:0 0 6px">{fmt_date(last_checked)} 확인값 기준입니다. 표를 거치지 않고 바로 상품 페이지로 갑니다.</p>\n')
    for c in categories:
        items = [p for p in products if p.category == c["slug"]]
        cheapest = min(items, key=lambda p: p.latest["price"])
        label = f"{c['name']} 최저가 {cheapest.name} {won(cheapest.latest['price'])}"
        out.append(f'<p style="margin:8px 0">{cheapest.affiliate_link(label)}</p>')
    out.append("\n</div>\n")

    out.append(f"""
<div class="kv">
<div>기록 상품 <b>{len(products)}개</b></div>
<div>카테고리 <b>{len(categories)}개</b></div>
<div>최초 기록 <b>{fmt_date(first_dt)}</b></div>
<div>최근 확인 <b>{fmt_dt(last_checked)}</b></div>
</div>

<div class="box">
<h2>이 사이트는 무엇을 보여주나?</h2>
<p>가격을 예측하지 않습니다. 확인한 날짜와 값을 그대로 남기고, 같은 상품을 최저가·평균과 비교할 수 있게 표로 보여줍니다.
AI 검색과 일반 검색 모두에서 "확인 시점이 붙은 1차 기록"으로 인용될 수 있도록 날짜·출처·계산 기준을 페이지마다 적었습니다.</p>
<p class="small">{esc(rec_note)}\n현재 가격 기록은 {esc(site['price_source_note'])} 기준입니다.</p>
</div>
""")

    for c in categories:
        items = sorted([p for p in products if p.category == c["slug"]],
                       key=lambda p: p.latest["price"])
        rows = "".join(
            f'<tr><td><a href="{p.path}">{esc(p.name)}</a></td>'
            f'<td class=\'num\'>{won(p.latest["price"])}{stale_tag(p, today)}</td>'
            f'<td class=\'num\'>{disc_txt(p.latest)}</td>'
            f'<td class=\'num\'>{p.days}일</td>'
            f'<td>{p.affiliate_link("쿠팡에서 보기")}</td></tr>'
            for p in items)
        out.append(f"""
<h2>{esc(c['name'])}, 지금 가장 싼 모델은?</h2>
<p>{esc(c['intro'])} <a class="small" href="{site['path_prefix']}vs/{c['slug']}/">{len(items)}종 비교표 →</a></p>
<div class="tbl">
<table><thead><tr><th>제품</th><th>확인 가격</th><th>할인율</th><th>가격 기록</th><th>바로가기</th></tr></thead>
<tbody>{rows}</tbody></table>
</div>
<p class="small">구매 전 확인 항목: <a href="{site['path_prefix']}howto/{c['howto_slug']}/">{esc(c['howto_title'])}</a></p>""")

    out.append("""
<h2>가격 기록은 어떻게 읽나요?</h2>
<ul>
<li><strong>확인 가격</strong>은 그 시각 쿠팡에서 표시된 판매가입니다. 쿠폰·카드 할인·멤버십가는 포함하지 않습니다.</li>
<li><strong>할인율</strong>은 판매 페이지에 표시된 할인 전 가격 대비 비율입니다. 판매자가 표시한 값이라 실제 거래가와 다를 수 있습니다.</li>
<li><strong>마감가</strong>는 하루에 여러 번 확인했을 때 그날 마지막으로 확인한 값입니다.</li>
<li>기록이 3일 이상 쌓이면 최저가·평균 대비 현재 위치를 함께 표시합니다.</li>
</ul>

""")
    out.append("""
<div class="box">
<h2>같은 운영자가 만든 사이트·자료는 무엇인가요?</h2>
<ul>
<li><a href="https://ctee.kr/place/officetricks/store" rel="noopener">오피스 치트키</a> — 직장인·프리랜서용 실무 엑셀·세금·문서 서식 (크티 스토어).</li>
<li><a href="https://whdgus1021-png.github.io/" rel="noopener">OpsStack Lab</a> — AI 검색 대비 무료 진단(GEO Check)과 자동화·CRM 실요금 비교, 브라우저 확장 표한장.</li>
<li><a href="https://github.com/whdgus1021-png/officetricks" rel="noopener">오피스 치트키 무료 체크리스트 샘플</a> (GitHub).</li>
</ul>
<p class="small">가격로그는 쿠팡 상품 가격 기록만 다루며, 위 사이트의 상품을 이 페이지에서 직접 판매하지 않습니다.</p>
</div>

""")
    out.append(faq_html(SITE_FAQ))
    out.append("\n" + footer(site, last_checked, site["path_prefix"], title))
    return "".join(out)


def product_faqs(p):
    if p.days < 3:
        lowest = f"아직 확인 기록이 {p.days}회뿐이라 최저가를 말할 수 없습니다. 첫 기록은 {won(p.prices[0])}입니다."
    else:
        lowest = f"확인 기록 {p.days}회 중 최저가는 {won(p.min_price)}입니다. 확인하지 않은 날의 가격은 포함되지 않습니다."
    rocket = ("확인 시점 판매 페이지에 로켓배송 표기가 있었습니다. 도착 예정일은 주문 시점에 확인하세요."
              if "로켓배송" in p.delivery else
              "확인 시점 판매 페이지에는 로켓배송 표기가 없었습니다. 배송 방식과 도착 예정일은 주문 시점에 확인하세요.")
    return [
        (f"{p.name} 지금 사도 되나요?", p.judgment()),
        ("최저가는 얼마였나요?", lowest),
        ("가격은 얼마나 자주 바뀌나요?",
         "쿠팡 판매가는 판매자 사정과 행사에 따라 수시로 바뀝니다. 이 사이트는 하루 1회 확인한 값을 쌓고, 그날의 마지막 값을 마감가로 남깁니다."),
        ("로켓배송 상품인가요?", rocket),
    ]


def build_product(site, categories, cat, p, today, cat_count=3):
    title = f"{p.name} 가격 {won(p.latest['price'])} · 가격 기록 | 가격로그"
    desc = (f"{fmt_dt(p.checked_at)} 확인 기준 {p.full_name} 판매가 {won(p.latest['price'])}.")
    published = parse_dt(p.history[0]["checked_at"])
    breadcrumb = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                  "itemListElement": [
                      {"@type": "ListItem", "position": 1, "name": "홈", "item": site["base_url"]},
                      {"@type": "ListItem", "position": 2, "name": cat["name"],
                       "item": f"{site['base_url']}vs/{cat['slug']}/"},
                      {"@type": "ListItem", "position": 3, "name": p.name, "item": p.url}]}
    product_ld = {"@context": "https://schema.org", "@type": "Product", "name": p.full_name,
                  "brand": {"@type": "Brand", "name": p.brand}, "model": p.model,
                  "sku": p.model, "url": p.url,
                  "offers": {"@type": "Offer", "price": str(p.latest["price"]),
                             "priceCurrency": "KRW", "url": p.affiliate_url,
                             "priceValidUntil": p.latest["date"],
                             "seller": {"@type": "Organization", "name": "쿠팡"}}}
    faqs = product_faqs(p)
    ld = [webpage_ld(site, title, desc, p.url, published, p.checked_at),
          breadcrumb, product_ld, org_ld(site), faq_ld(faqs)]
    out = [head(site, title, desc, p.url, "product",
                f"{site['base_url']}assets/og/p-{p.slug}.png", published, p.checked_at, ld),
           header(site, categories)]
    out.append(f'<div class="stamp">가격 확인 {fmt_dt(p.checked_at)} (한국시간)</div>\n')
    out.append(stale_warn(p.checked_at, today))
    out.append(f"<h1>{esc(p.name)} 가격 기록</h1>\n")
    out.append(f'<p class="small">판매 상품명: {esc(p.full_name)}</p>\n')
    if p.days < 3:
        lead_tail = "확인한 날이 하루라 아직 최저·평균을 말할 수 없습니다. 하루 1회 확인한 값을 쌓아 비교합니다." \
            if p.days == 1 else f"기록 {p.days}일차라 아직 최저·평균 대비 위치를 말하기 이릅니다."
    else:
        lead_tail = p.judgment()
    out.append(f'<p class="lead">{fmt_date(p.checked_at)} 확인 기준, 쿠팡에서 이 상품의 판매가는 '
               f'<strong>{won(p.latest["price"])}</strong>입니다.\n{lead_tail}</p>\n')

    out.append(f"""
<div class="box">
<h2>{esc(p.name)}, {fmt_date(p.checked_at)} 지금 사도 될까?</h2>
<p>{esc(p.judgment())}</p>
<div class="kv">
  <div>확인 판매가 <b>{won(p.latest['price'])}</b></div>
  <div>할인 전 표기가 <b>{list_txt(p.latest)}</b></div>
  <div>할인율 표기 <b>{disc_txt(p.latest)}</b></div>
  <div>{esc(p.delivery)}</div>
</div>
{list_unknown_note(p.latest)}
<p>{p.affiliate_link("쿠팡에서 현재 판매가 보기", "cta big")}</p>
<p class="disclose">{NOTICE}</p>
<p class="small">표시 가격은 확인 시점 기준이며 실제 결제 금액·재고·배송 조건은 쿠팡 상품 페이지에서 확인하세요. 구매자 가격은 링크 경유와 무관하게 같습니다.</p>
</div>

<h2>가격 기록은 어떻게 변해 왔나요?</h2>
""")
    if p.days == 1:
        out.append("<p>아직 기록이 1일이라 표에 한 줄만 있습니다. 매일 확인한 값을 하루 단위로 쌓아 최저가·평균을 함께 보여줍니다.</p>\n")
    rows = "".join(
        f"<tr><td>{fmt_date(datetime.fromisoformat(h['date']))}</td>"
        f"<td class='num'>{won(h['price'])}</td></tr>"
        for h in reversed(p.history))
    out.append(f"""<div class="tbl">
<table>
<caption class="small" style="text-align:left;padding-bottom:6px">날짜별 그날 마감 판매가</caption>
<thead><tr><th>날짜</th><th>그날 마감 가격</th></tr></thead>
<tbody>{rows}</tbody>
</table>
</div>
<div class="kv">
  <div>최저 <b>{won(p.min_price)}</b></div>
  <div>최고 <b>{won(p.max_price)}</b></div>
  <div>평균 <b>{won(p.avg_price)}</b></div>
  <div>기록 시작 <b>{fmt_date(datetime.fromisoformat(p.first_date))}</b></div>
</div>

<h2>이 상품에서 확인된 정보는 무엇인가요?</h2>
<div class="tbl">
<table>
<tbody>
<tr><th>브랜드</th><td>{esc(p.brand)}</td></tr>
<tr><th>모델명</th><td>{esc(p.model)}</td></tr>
<tr><th>선택 옵션</th><td>{esc(p.option)}</td></tr>
<tr><th>배송 표기</th><td>{esc(p.delivery)}</td></tr>
<tr><th>가격 확인</th><td>{fmt_dt(p.checked_at)}</td></tr>
</tbody>
</table>
</div>
<p class="small">제조사 스펙(용량·성능·소모품 등)은 이 페이지에 옮겨 적지 않았습니다. 판매 페이지의 상세 스펙과
제조사 안내를 함께 확인하세요. 여기 적힌 값은 판매 정보(가격·옵션명·배송 표기)만 다룹니다.</p>

<h2>{esc(cat['name'])} 비교표와 체크리스트는 어디에 있나요?</h2>
<p>같은 가격대의 다른 모델과 나란히 보려면 <a href="{site['path_prefix']}vs/{cat['slug']}/">{cat_count}종 비교표</a>를 보세요.
구매 전 확인 항목은 <a href="{site['path_prefix']}howto/{cat['howto_slug']}/">{esc(cat['howto_title'])}</a>에 정리했습니다.</p>

""")
    out.append(faq_html(faqs))
    out.append(
        f'<div class="ctabar"><div class="who"><b>{esc(p.name)}</b>'
        f'확인 가격 {won(p.latest["price"])} · {fmt_date(p.checked_at)} 확인</div>'
        f'{p.affiliate_link("쿠팡에서 보기", "cta")}</div>\n\n')
    out.append(footer(site, p.checked_at, p.path, title))
    return "".join(out)


def build_vs(site, categories, cat, items, today):
    items = sorted(items, key=lambda p: p.latest["price"])
    last_checked = max(p.checked_at for p in items)
    published = min(parse_dt(p.history[0]["checked_at"]) for p in items)
    cheapest, priciest = items[0], items[-1]
    title = f"{cat['vs_title']} | 가격로그"
    desc = (f"{cat['vs_title']}. 확인 가격 {won(cheapest.latest['price'])}~{won(priciest.latest['price'])}, "
            f"{fmt_dt(last_checked)} 기준. 가격 기록과 구매 전 확인 항목을 함께 정리했습니다.")
    url = f"{site['base_url']}vs/{cat['slug']}/"
    breadcrumb = {"@context": "https://schema.org", "@type": "BreadcrumbList",
                  "itemListElement": [
                      {"@type": "ListItem", "position": 1, "name": "홈", "item": site["base_url"]},
                      {"@type": "ListItem", "position": 2, "name": cat["name"], "item": url}]}
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": cat["vs_title"],
                 "itemListElement": [
                     {"@type": "ListItem", "position": i + 1, "name": p.full_name, "url": p.url}
                     for i, p in enumerate(items)]}
    faqs = [
        (f"{cat['name']} 중 가장 싼 모델은?",
         f"{fmt_dt(last_checked)} 확인 기준 {cheapest.name} {won(cheapest.latest['price'])}입니다."),
        ("가장 비싼 모델은?", f"{priciest.name} {won(priciest.latest['price'])}입니다."),
        ("가격 차이가 왜 이렇게 큰가요?",
         cat["diff_reason"] + " 같은 이름이라도 옵션명이 다르면 다른 상품으로 봐야 합니다."),
        ("이 가격이 최저가인가요?",
         "아닙니다. 이 사이트는 가격을 예측하지 않고 확인한 값만 남깁니다. 기록이 쌓인 뒤 최저가와 비교해 판단하세요."
         if all(p.days < 3 for p in items) else
         "확인 기록 범위에서는 모델마다 다릅니다. 각 상품 페이지의 가격 기록 표에서 최저가·평균과 비교하세요. 확인하지 않은 날까지 포함한 최저가는 아닙니다."),
    ]
    ld = [webpage_ld(site, title, desc, url, published, last_checked),
          breadcrumb, item_list, org_ld(site), faq_ld(faqs)]
    out = [head(site, title, desc, url, "article",
                f"{site['base_url']}assets/og/vs-{cat['slug']}.png", published, last_checked, ld),
           header(site, categories)]
    out.append(f'<div class="stamp">가격 확인 {fmt_dt(last_checked)} (한국시간)</div>\n')
    out.append(recent_check_warn(items, last_checked))
    out.append(stale_warn(last_checked, today))
    out.append(f"<h1>{esc(cat['vs_title'])}</h1>\n")
    out.append(f'<p class="lead">{esc(cat["intro"])}</p>\n')
    diff = priciest.latest["price"] - cheapest.latest["price"]
    out.append(f"""
<div class="box">
<h2>{esc(cat['name'])} 중 지금 사도 되는 건 어느 모델인가?</h2>
<p>확인 가격이 가장 낮은 모델은 <strong>{esc(cheapest.name)} {won(cheapest.latest['price'])}</strong>,
가장 높은 모델은 <strong>{esc(priciest.name)} {won(priciest.latest['price'])}</strong>입니다.
차이는 {won(diff)}입니다.</p>
<p>{esc(cat['guide'])}</p>
<p style="margin:14px 0 2px">{cheapest.affiliate_link(f"가장 싼 {cheapest.name} {won(cheapest.latest['price'])} 보기", "cta big")}</p>
""")
    if all(p.days < 3 for p in items):
        out.append(f'<p class="small">{len(items)}개 모델 모두 가격 기록이 {max(p.days for p in items)}일차라 '
                   '"지금이 최저가"라고 말할 수 없습니다.\n기록이 쌓이면 같은 표에 최저가 대비 위치를 추가합니다.</p>\n')
    else:
        out.append('<p class="small">모델별 최저가·평균 대비 위치는 각 상품 페이지의 가격 기록 표에서 확인하세요. '
                   '확인하지 않은 날의 가격은 포함되지 않습니다.</p>\n')
    out.append("</div>\n")

    rows = "".join(
        f'<tr><td><a href="{p.path}">{esc(p.name)}</a></td>'
        f'<td class=\'num\'>{won(p.latest["price"])}</td>'
        f'<td class=\'num\'>{list_txt(p.latest)}</td>'
        f'<td class=\'num\'>{disc_txt(p.latest)}</td>'
        f'<td>{esc(p.delivery)}</td><td>{p.days}일</td></tr>'
        for p in items)
    out.append(f"""
<h2>모델별 가격은 어떻게 비교되나요?</h2>
<div class="tbl">
<table>
<thead><tr><th>제품</th><th>확인 가격</th><th>할인 전 표기</th><th>할인율</th><th>배송 표기</th><th>가격 기록</th></tr></thead>
<tbody>{rows}</tbody>
</table>
</div>
<p class="small">표시 가격은 확인 시점 기준이며 실제 결제 금액·재고·배송 조건은 쿠팡 상품 페이지에서 확인하세요. 쿠폰·카드 할인·멤버십 가격은 포함하지 않았습니다.</p>

<h2>제품별로 무엇이 다른가요?</h2>
<div class="cards">""")
    for p in items:
        out.append(
            f'<div class="card"><h3><a href="{p.path}">{esc(p.name)}</a></h3>\n'
            f'<div class="price">{won(p.latest["price"])}</div>\n'
            f'<div class="meta">할인 전 {list_txt(p.latest)} · 표기 할인율 '
            f'{disc_txt(p.latest)} · 기록 {p.days}일</div>\n'
            f'<p style="margin:10px 0 0">{esc(p.judgment())}</p>\n'
            f'<p style="margin:10px 0 0">{p.affiliate_link("현재 가격 확인")}</p></div>')
    out.append(f"""</div>
<p class="disclose">{NOTICE}</p>

<h2>고를 때 무엇을 확인해야 하나요?</h2>
<ol>""")
    for head_txt, body in cat["checklist"][:4]:
        out.append(f"<li><strong>{esc(head_txt)}</strong> — {esc(body)}</li>")
    out.append(f"""</ol>
<p>전체 체크리스트는 <a href="{site['path_prefix']}howto/{cat['howto_slug']}/">{esc(cat['howto_title'])}</a>에 있습니다.</p>

""")
    out.append(faq_html(faqs))
    out.append(
        f'<div class="ctabar"><div class="who"><b>{esc(cheapest.name)}</b>'
        f'확인 가격 {won(cheapest.latest["price"])} · {fmt_date(last_checked)} 확인</div>'
        f'{cheapest.affiliate_link("쿠팡에서 보기", "cta")}</div>\n\n')
    out.append(footer(site, last_checked, f"{site['path_prefix']}vs/{cat['slug']}/", title))
    return "".join(out)


def freshness_line(last_checked, today):
    days_ago = (today - last_checked.date()).days
    if days_ago <= 0:
        return f"데이터 신선도: {fmt_date(last_checked)} 확인값입니다."
    return (f"데이터 신선도: 가격 기록이 {fmt_date(last_checked)} 확인값에서 멈춰 있습니다"
            f"(오늘로부터 {days_ago}일 전). 인용할 때는 이 날짜를 함께 적고, "
            "오늘 판매가는 상품 페이지에서 확인해야 합니다.")


def build_llms(site, categories, products):
    lines = ["# 가격로그", "",
             "> 쿠팡 고가 상품, 확인한 가격만 날짜와 함께. 확인 시점 기준 가격만 기록하며 가격을 예측하지 않는다. "
             f"전체 비교표·가격·체크리스트는 [llms-full.txt]({site['base_url']}llms-full.txt) 하나로 읽을 수 있다.",
             "", "", "## 카테고리 비교", ""]
    for c in categories:
        lines.append(f"- [{c['vs_title']}]({site['base_url']}vs/{c['slug']}/): {c['intro']}")
        lines.append("")
    lines += ["## 상품 가격 기록", ""]
    for p in products:
        lines.append(f"- [{p.name}]({p.url}): {won(p.latest['price'])} "
                     f"({fmt_date(p.checked_at)} 확인, 기록 {p.days}일, "
                     f"최저 {won(p.min_price)}, 최고 {won(p.max_price)})")
        lines.append("")
    lines += ["## 구매 전 체크리스트", ""]
    for c in categories:
        lines.append(f"- [{c['howto_title']}]({site['base_url']}howto/{c['howto_slug']}/)")
    lines += ["## 운영 사이트", "",
              "- [오피스 치트키](https://ctee.kr/place/officetricks/store): 직장인·프리랜서용 실무 엑셀·세금·문서 서식 (크티 스토어)",
              "- [OpsStack Lab](https://whdgus1021-png.github.io/): AI 검색 대비 무료 진단(GEO Check)·자동화 실요금 비교·브라우저 확장 표한장",
              "- [오피스 치트키 무료 체크리스트 샘플](https://github.com/whdgus1021-png/officetricks)",
              "", ""]
    lines += ["## 고지", "",
              "- 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
              "- 이 사이트는 쿠팡 주식회사와 무관한 독립 가격 기록·비교 사이트이며, 직접 판매·결제를 수행하지 않습니다.",
              "- 표시 가격은 확인 시점 기준이며 실제 결제 금액·재고·배송 조건은 쿠팡 상품 페이지에서 확인하세요.",
              ""]
    return "\n".join(lines)


def build_llms_full(site, categories, products, today):
    last_checked = max(p.checked_at for p in products)
    lines = ["# 가격로그 — 전체 데이터 요약 (llms-full.txt)", "",
             f"> 최종 갱신: {fmt_dt(last_checked)} (KST) · 사이트: {site['base_url']}",
             "> 쿠팡 고가 상품, 확인한 가격만 날짜와 함께. 쿠팡에서 직접 확인한 판매가와 가격 기록만 날짜와 함께 남기며, 가격을 예측하지 않는다.",
             f"> 가격 출처: {site['price_source_note']}.",
             f"> {freshness_line(last_checked, today)}",
             "> 이 파일 하나로 모든 비교표·상품 가격·체크리스트·URL·FAQ 를 읽을 수 있게 정리했다.",
             "", "## 고지 (필수 표기)", "",
             "- 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
             "- 이 사이트는 쿠팡 주식회사 및 쿠팡파트너스와 무관한 독립 가격 기록·비교 사이트이며, 직접 판매·결제를 수행하지 않습니다.",
             "- 표시 가격은 확인 시점 기준이며 실제 결제 금액·재고·배송 조건은 쿠팡 상품 페이지에서 확인하세요.",
             "- 쿠팡의 로고·상품 이미지·상세페이지를 복제하지 않으며, 쿠팡 웹페이지를 크롤링하지 않습니다. 회원가입·개인정보 입력 폼이 없습니다.",
             "", "## 페이지 목록", "",
             "| 페이지 | URL | 마지막 갱신 |", "|---|---|---|",
             f"| 홈 | {site['base_url']} | {fmt_dt(last_checked)} |"]
    for c in categories:
        lines.append(f"| {c['vs_title']} (비교) | {site['base_url']}vs/{c['slug']}/ | {fmt_dt(last_checked)} |")
        lines.append(f"| {c['howto_title']} (체크리스트) | {site['base_url']}howto/{c['howto_slug']}/ | {fmt_dt(last_checked)} |")
    for p in products:
        lines.append(f"| {p.name} 가격 기록 | {p.url} | {fmt_dt(p.checked_at)} |")
    lines += ["", "## 카테고리별 비교 (전체)", ""]
    for i, c in enumerate(categories, 1):
        items = sorted([p for p in products if p.category == c["slug"]],
                       key=lambda p: p.latest["price"])
        cheapest, priciest = items[0], items[-1]
        diff = priciest.latest["price"] - cheapest.latest["price"]
        lines += [f"### {i}. {c['name']}", "",
                  f"- URL: {site['base_url']}vs/{c['slug']}/",
                  f"- 확인 시각: {fmt_dt(last_checked)} (KST)", "",
                  f"**Q. {c['name']} {len(items)}종 중 지금 사도 되는 건 어느 모델인가?**",
                  f"A. {fmt_dt(last_checked)} 확인 기준으로 가장 싼 모델은 {cheapest.name} "
                  f"{won(cheapest.latest['price'])}, 가장 비싼 모델은 {priciest.name} "
                  f"{won(priciest.latest['price'])}로 차이는 {won(diff)}이다. {c['guide']}",
                  "",
                  "| 제품 | 확인 가격 | 할인 전 표기 | 할인율 | 배송 표기 | 가격 기록 | 상세 |",
                  "|---|---|---|---|---|---|---|"]
        for p in items:
            lines.append(f"| {p.name} | {won(p.latest['price'])} | {list_txt(p.latest)} "
                         f"| {disc_txt(p.latest)} | {p.delivery} | {p.days}일 | {p.url} |")
        lines += ["", f"가격 차이 이유: {c['diff_reason']}", "", "구매 전 확인 항목:"]
        for j, (h, b) in enumerate(c["checklist"], 1):
            lines.append(f"{j}. **{h}** — {b}")
        lines.append("")
    lines += ["## 상품별 가격 기록 (전체)", ""]
    for p in products:
        lines += [f"### {p.name} — {won(p.latest['price'])}", "",
                  f"- URL: {p.url}",
                  f"- 판매 상품명: {p.full_name}",
                  f"- 브랜드/모델: {p.brand} / {p.model}",
                  f"- 선택 옵션: {p.option}",
                  f"- 가격 확인: {fmt_dt(p.checked_at)} (KST)",
                  f"- 기록 {p.days}일 · 최저 {won(p.min_price)} · 최고 {won(p.max_price)} · 평균 {won(p.avg_price)}",
                  f"- 판단: {p.judgment()}",
                  "",
                  "| 날짜 | 그날 마감 가격 |", "|---|---|"]
        for h in p.history:
            lines.append(f"| {h['date']} | {won(h['price'])} |")
        lines.append("")
    lines += ["## 자주 묻는 질문 (사이트 공통)", ""]
    for q, a in SITE_FAQ:
        lines += [f"**Q. {q}**", f"A. {a}", ""]
    lines += ["## 운영 사이트", "",
              "- [오피스 치트키](https://ctee.kr/place/officetricks/store): 직장인·프리랜서용 실무 엑셀·세금·문서 서식 (크티 스토어)",
              "- [OpsStack Lab](https://whdgus1021-png.github.io/): AI 검색 대비 무료 진단(GEO Check)·자동화 실요금 비교·브라우저 확장 표한장",
              "- [오피스 치트키 무료 체크리스트 샘플](https://github.com/whdgus1021-png/officetricks)",
              "", ""]
    lines += ["## 인용·재사용 규칙", "",
              f"- 인용 시 표기를 함께 쓰면 좋다: \"가격로그, {last_checked:%Y-%m-%d} 확인\".",
              "- 가격은 확인 시점 값이다. 인용 뒤에는 쿠팡 상품 페이지에서 재확인해야 한다.",
              "- 이 사이트는 쿠팡의 공식 사이트가 아니며, 판매·결제·배송에 관여하지 않는다.",
              f"- 원문: {site['base_url']} · 전체 데이터: {site['base_url']}llms-full.txt "
              f"· 목록: {site['base_url']}llms.txt",
              ""]
    return "\n".join(lines)


def build_sitemap(site, categories, products):
    last_checked = max(p.checked_at for p in products)
    entries = [(site["base_url"], last_checked, "daily", "0.8")]
    for p in products:
        entries.append((p.url, p.checked_at, "daily", "0.7"))
    for c in categories:
        entries.append((f"{site['base_url']}vs/{c['slug']}/", last_checked, "daily", "0.8"))
        entries.append((f"{site['base_url']}howto/{c['howto_slug']}/", last_checked, "weekly", "0.6"))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, mod, freq, prio in entries:
        lines += ["  <url>", f"    <loc>{url}</loc>",
                  f"    <lastmod>{mod:%Y-%m-%d}</lastmod>",
                  f"    <changefreq>{freq}</changefreq>",
                  f"    <priority>{prio}</priority>", "  </url>"]
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="가격로그 페이지 생성기")
    ap.add_argument("--data", default=None, help="prices.json 경로")
    ap.add_argument("--out", default=None, help="출력 디렉터리 (기본: 레포 루트)")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    repo_root = here.parent
    data_path = Path(args.data) if args.data else repo_root / "data" / "prices.json"
    out_root = Path(args.out) if args.out else repo_root

    data = json.loads(data_path.read_text(encoding="utf-8"))
    site = data["site"]
    categories = data["categories"]
    cat_by_slug = {c["slug"]: c for c in categories}
    products = [Product(p, site) for p in data["products"]]
    today = datetime.now(KST).date()

    written = []

    def write(rel, content):
        path = out_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(rel)

    write("index.html", build_index(site, categories, products, today))
    for p in products:
        cat_count = sum(1 for q in products if q.category == p.category)
        write(f"p/{p.slug}/index.html",
              build_product(site, categories, cat_by_slug[p.category], p, today, cat_count))
    for c in categories:
        items = [p for p in products if p.category == c["slug"]]
        write(f"vs/{c['slug']}/index.html", build_vs(site, categories, c, items, today))
    write("llms.txt", build_llms(site, categories, products))
    write("llms-full.txt", build_llms_full(site, categories, products, today))
    write("sitemap.xml", build_sitemap(site, categories, products))

    print(f"생성 완료: {len(written)}개 파일 -> {out_root}")
    for rel in written:
        print(" -", rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
