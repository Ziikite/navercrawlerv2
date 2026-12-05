import html
import httpx
import re
import asyncio
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Optional

BASE = "https://openapi.naver.com/v1/search/{type}.json"

TYPE_MAP = {"news": "news", "blog": "blog", "web": "webkr", "cafe": "cafearticle"}


def _headers(client_id: str, client_secret: str) -> dict:
    return {
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
    }


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"&[a-zA-Z#\d]+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_date(item: dict, stype: str) -> Optional[date]:
    """날짜 파싱 — 여러 필드를 순차적으로 시도."""
    # 1) postdate (blog, cafe: YYYYMMDD)
    try:
        d = item.get("postdate", "")
        if d and len(d) == 8 and d.isdigit():
            return date(int(d[:4]), int(d[4:6]), int(d[6:8]))
    except Exception:
        pass

    # 2) pubDate (news, web: RFC 2822)
    try:
        pub = item.get("pubDate", "")
        if pub:
            return parsedate_to_datetime(pub).date()
    except Exception:
        pass

    # 3) 기타 형식 (YYYY-MM-DD, YYYY.MM.DD 등)
    try:
        for field in ("pubDate", "postdate", "date"):
            val = (item.get(field) or "").strip()
            if not val:
                continue
            for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d"):
                try:
                    return datetime.strptime(val[:10], fmt).date()
                except ValueError:
                    continue
    except Exception:
        pass

    return None


async def search_once(
    client_id: str,
    client_secret: str,
    query: str,
    stype: str = "news",
    display: int = 5,
    start: int = 1,
    sort: str = "date",
) -> dict:
    url = BASE.format(type=TYPE_MAP.get(stype, "news"))
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(
            url,
            headers=_headers(client_id, client_secret),
            params={"query": query, "display": min(display, 100),
                    "start": start, "sort": sort},
        )
        r.raise_for_status()
    return r.json()


async def fetch_all(
    client_id: str,
    client_secret: str,
    query: str,
    stype: str = "news",
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    max_items: int = 500,
) -> list[dict]:
    if stype == "cafe":
        return await fetch_cafe(query, date_from, date_to, max_items)

    results: list[dict] = []
    start = 1

    while start <= 1000 and len(results) < max_items:
        batch = await search_once(client_id, client_secret, query, stype,
                                  display=100, start=start, sort="date")
        items = batch.get("items", [])
        if not items:
            break

        stop = False
        for item in items:
            item["title"] = _clean(item.get("title", ""))
            item["description"] = _clean(item.get("description", ""))
            d = _parse_date(item, stype)
            item["parsed_date"] = d.isoformat() if d else None

            if date_from and date_to:
                if d is None:
                    # 날짜 파싱 불가 → 범위 판단 못하므로 일단 포함
                    results.append(item)
                    continue
                if d < date_from:
                    # 최신순 정렬이므로 이 이후는 전부 범위 밖 → 수집 중단
                    stop = True
                    break
                if d <= date_to:
                    results.append(item)
                # d > date_to: 아직 범위 전 → continue (스킵하되 중단하지 않음)
            else:
                results.append(item)

        if stop or len(items) < 100:
            break
        start += 100
        await asyncio.sleep(0.1)

    return results[:max_items]


# ── 카페: 공식 API에 날짜가 없어 네이버 통합검색 카페 탭을 하루 단위로 조회 ──
# 하루씩 기간을 걸어 검색하면 그 결과는 모두 그날 작성된 글이므로 정확한 날짜를 알 수 있다.
# shortcut: 검색 결과 HTML 구조에 의존함, 네이버가 마크업을 바꾸면 _parse_cafe_html 정규식 수정 필요
CAFE_SEARCH_URL = "https://search.naver.com/search.naver"
_BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
_CAFE_DELAY = 1.0   # 요청 간격(초) — 짧으면 네이버가 403으로 차단
_NEXT_RE = re.compile(r"""(https://s\.search\.naver\.com/p/cafe/[^"']+)""")


def _text(fragment: str) -> str:
    fragment = html.unescape(re.sub(r"<[^>]+>", "", fragment))
    return re.sub(r"\s+", " ", fragment).strip()


def _parse_cafe_html(page: str, day: date) -> list[dict]:
    out = []
    for block in page.split('<li class="bx _bx">')[1:]:
        url = re.search(r'data-url="([^"]+)"', block)
        title = re.search(r'class="title_link[^"]*"[^>]*>(.*?)</a>', block, re.S)
        if not url or not title:
            continue
        desc = re.search(r'class="dsc_link[^"]*"[^>]*>(.*?)</a>', block, re.S)
        name = re.search(r'class="name"[^>]*>(.*?)</a>', block, re.S)
        out.append({
            "title": _text(title.group(1)),
            "description": _text(desc.group(1)) if desc else "",
            "link": html.unescape(url.group(1)),
            "cafename": _text(name.group(1)) if name else "",
            "postdate": day.strftime("%Y%m%d"),
            "parsed_date": day.isoformat(),
        })
    return out


async def fetch_cafe(
    query: str,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    max_items: int = 500,
) -> list[dict]:
    today = date.today()
    date_to = min(date_to or today, today)
    date_from = date_from or (date_to - timedelta(days=29))
    results: list[dict] = []
    seen: set[str] = set()

    def add(batch: list[dict]) -> int:
        n = 0
        for it in batch:
            if it["link"] not in seen and len(results) < max_items:
                seen.add(it["link"])
                results.append(it)
                n += 1
        return n

    async with httpx.AsyncClient(timeout=15.0, headers={"User-Agent": _BROWSER_UA},
                                 follow_redirects=True) as client:
        try:
            await _crawl_cafe_days(client, query, date_from, date_to, max_items, results, add)
        except httpx.HTTPStatusError as exc:
            # 요청이 몰리면 네이버가 403으로 막음 → 모은 만큼만 분석 (하나도 없으면 오류)
            if exc.response.status_code != 403 or not results:
                raise
            print(f"[WARN] 카페 수집 중단(403): {len(results)}건까지 수집, "
                  f"가장 오래된 날짜 {results[-1]['parsed_date']}")
    return results


async def _crawl_cafe_days(client, query, date_from, date_to, max_items, results, add):
    day = date_to
    while day >= date_from and len(results) < max_items:
        ymd = day.strftime("%Y%m%d")
        r = await client.get(CAFE_SEARCH_URL, params={
            "ssc": "tab.cafe.all", "query": query,
            "nso": f"so:dd,p:from{ymd}to{ymd}",
        })
        r.raise_for_status()
        page, referer = r.text, str(r.url)
        added = add(_parse_cafe_html(page, day))
        m = _NEXT_RE.search(page)
        next_url = html.unescape(m.group(1)) if m else None
        # 다음 페이지(30건씩) — 새 글이 안 나오면 그날은 끝
        while next_url and added and len(results) < max_items:
            await asyncio.sleep(_CAFE_DELAY)
            r = await client.get(next_url, headers={"Referer": referer})
            r.raise_for_status()
            j = r.json()
            page = "".join(c.get("html", "") for c in j.get("collection", []))
            added = add(_parse_cafe_html(page, day))
            next_url = j.get("url")
        day -= timedelta(days=1)
        await asyncio.sleep(_CAFE_DELAY)
