"""긴 주소 줄이기 — AI 에게는 짧은 주소만 주고(긴 꼬리를 베끼다 같은 글자를 되풀이하는 일 방지), 열 때는 원래 주소로 되돌린다."""
import re
import urllib.parse

_주소꼴 = re.compile(r"https?://[A-Za-z0-9\-._~:/?#@!$&*+,;=%]+", re.I)
_꼬리표 = re.compile(r"^(utm_\w+|fbclid|gclid|napm|n_media|n_query|n_rank|n_ad\w*|n_keyword\w*|srsltid|igshid|_gl)$", re.I)
_긴질의, _긴값, _기억수 = 150, 60, 2000
_기억 = {}


def _줄임(u, 꼬리만):
    try:
        s = urllib.parse.urlsplit(u)
        곳 = (s.hostname or "").lower()
    except ValueError:
        return u, False
    if not s.query:
        return u, False
    카페 = 곳 == "cafe.naver.com" or 곳.endswith(".cafe.naver.com")
    칸 = [x for x in s.query.split("&") if x]
    남음 = [x for x in 칸 if not ((카페 and x.lower().startswith("art=")) or _꼬리표.match(x.split("=", 1)[0]))]
    뜻뺌 = False
    if not 꼬리만 and len("&".join(남음)) > _긴질의:
        짧은것 = [x for x in 남음 if len(x.partition("=")[2]) <= _긴값]
        while len("&".join(짧은것)) > _긴질의:
            짧은것.pop()
        뜻뺌, 남음 = 짧은것 != 남음, 짧은것
    if len(남음) == len(칸):
        return u, False
    return urllib.parse.urlunsplit((s.scheme, s.netloc, s.path, "&".join(남음), s.fragment)), 뜻뺌


def 짧게(u, 꼬리만=False):
    짧, 뜻뺌 = _줄임(u, 꼬리만)
    if 짧 == u:
        return u
    if 뜻뺌:
        바탕, n = 짧, 1
        while _기억.get(짧, u) != u:
            n += 1
            짧 = f"{바탕}#{n}"
    _기억.pop(짧, None)
    _기억[짧] = u
    while len(_기억) > _기억수:
        _기억.pop(next(iter(_기억)), None)
    return 짧


def 글속(글, 꼬리만=False):
    if "http" not in 글 or "?" not in 글:
        return 글
    return _주소꼴.sub(lambda m: 짧게(m[0], 꼬리만), 글)


def 모두(값):
    if isinstance(값, str):
        return 글속(값)
    if isinstance(값, dict):
        return {k: 모두(v) for k, v in 값.items()}
    if isinstance(값, (list, tuple)):
        return [모두(v) for v in 값]
    return 값


def 원래(u):
    u = str(u or "").strip()
    return _기억.get(u) or _기억.get(_줄임(u, False)[0]) or u


def 인자되돌리기(인자):
    if not isinstance(인자, dict):
        return 인자
    return {k: (_기억.get(v.strip(), v) if isinstance(v, str) else v) for k, v in 인자.items()}
