"""때 타는 질문 알아보기와 날짜 읽기 — 검색 결과에 날짜(며칠 전·오래됨)를 붙이는 데 쓴다."""
import datetime
import re
_KST = datetime.timezone(datetime.timedelta(hours=9))


def 오늘(now=None):
    d = now or datetime.datetime.now(_KST)
    return d.date()


def 오늘말(now=None):
    d = 오늘(now)
    return f"{d.month}월 {d.day}일"

_FRESH = re.compile(
    r"(최근|요즘|최신|요새|지금|현재|이번\s*(?:주|달|해)|올해|내년|오늘|내일|어제|\d{1,2}\s*월|20\d{2}|최저임금|금리|뉴스|소식|발표|공문|"
    r"규정|규제|제도|법|허용|금지|중단|재개|시행|단속|통관|반입|세관|비자|입국|출국|가능|되나|될까|막혔|막히|"
    r"가격|요금|운임|비용|얼마|시세|환율|할인|인상|인하|출고가|최저가|"
    r"배송|택배|수령|배편|여객선|페리|항공|비행기|운항|결항|시간표|열차|기차|ktx|srt|버스|"
    r"영업|휴무|휴업|폐업|오픈|재고|품절|예약|대기|행사|이벤트|축제|공연|일정|"
    r"출시|업데이트|버전|드라이버|패치|리콜|사고|파업|날씨|태풍|"
    r"처방|병원|클리닉|약국|의약품|주사|백신|리뷰|후기|평점)", re.I)


def 때민감(q):
    return bool(_FRESH.search(str(q or "")))

_NEWS_DROP = re.compile(r"(최근|요즘|최신|요새|지금|현재|이번\s*주|이번\s*달|소식|뉴스|정보|후기|리뷰|알려\s*줘|찾아\s*봐|검색|총정리|방법|\d{1,2}\s*월)")


def 뉴스검색어(q):
    s = re.sub(r"\s+", " ", _NEWS_DROP.sub(" ", str(q or ""))).strip()
    return s or str(q or "").strip()

_REL = re.compile(r"(\d{1,3})\s*(분|시간|일|주|개월|달|년)\s*전")
_ABS = re.compile(r"(20\d{2})[.\-/년]\s*(\d{1,2})[.\-/월]\s*(\d{1,2})")
_URLD = re.compile(r"(?<!\d)(20[12]\d)[/\-_]?(0[1-9]|1[0-2])[/\-_]?(0[1-9]|[12]\d|3[01])(?!\d)")


def 날짜읽기(s, now=None, url=False):
    s = str(s or "")
    today = 오늘(now)
    m = _REL.search(s)
    if m and not url:
        n, u = int(m.group(1)), m.group(2)
        days = {"분": 0, "시간": 0, "일": n, "주": 7 * n, "개월": 30 * n, "달": 30 * n, "년": 365 * n}[u]
        return today - datetime.timedelta(days=days)
    for rx in ((_URLD,) if url else (_ABS, _URLD)):
        m = rx.search(s)
        if m:
            try:
                d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
            if datetime.date(2015, 1, 1) <= d <= today + datetime.timedelta(days=1):
                return d
    return None


def 날짜붙이기(item, d, now=None):
    if d is None:
        return item
    age = (오늘(now) - d).days
    item["날짜"] = f"{d.isoformat()}({요일(d)})"
    item["며칠전"] = max(0, age)
    if age > 21:
        item["오래됨"] = True
    return item

_WD = "월화수목금토일"


def 요일(d):
    return _WD[d.weekday()]
