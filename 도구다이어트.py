"""지연 도구 검색·프롬프트 경량화·환각/알림 가드레일(클린룸 공개판 v0.2.5).
  · 도구 수가 많아질 때 핵심 도구만 기본 탑재하고, 나머지 전문 도구는 키워드(4개 국어 별칭 포함)로 즉시 찾아 붙이는 계획·검색기.
  · 사용자 원문에 없는 모델코드 환각 차단(`모델코드_환각검사`), 알림 문구 마크다운 제거(`알림글_정리`),
    검색 수정·취소 발화 판정(`수정취소_판정`)을 하나의 경량 모듈로 제공한다.
  · 외부 네트워크 호출 없음 · 순수 로컬 Python 표준 라이브러리만 사용."""
from __future__ import annotations

import re

핵심도구 = frozenset({
    "get_time", "remember", "recall", "web_search", "read_page",
    "attached_file", "make_document", "send_file", "daily_briefing",
    "recent_alerts", "screen_fast_plan", "tool_search",
})

별칭표: dict[str, tuple[str, ...]] = {
    # 한국어
    "메일": ("mail_list", "mail_read", "mail_send", "mail_delete", "mail_move", "mail_scan_important"),
    "이메일": ("mail_list", "mail_read", "mail_send", "mail_scan_important"),
    "일정": ("calendar_list", "calendar_add", "calendar_delete", "daily_briefing"),
    "캘린더": ("calendar_list", "calendar_add", "calendar_delete"),
    "달력": ("calendar_list", "calendar_add", "calendar_delete"),
    "날씨": ("get_weather", "air_quality", "daily_briefing"),
    "미세먼지": ("air_quality", "get_weather"),
    "환율": ("exchange_rate", "daily_briefing"),
    "계산": ("calc", "krw_total"),
    "택배": ("parcel_tracker", "daily_briefing"),
    "배송": ("parcel_tracker", "daily_briefing"),
    "구독": ("subscription_tracker", "daily_briefing"),
    "주기": ("life_routine", "daily_briefing"),
    "계획": ("long_plan", "daily_briefing"),
    "여행": ("long_plan", "taste_course", "exchange_rate"),
    "코스": ("taste_course",),
    "취향": ("taste_course",),
    "유튜브": ("youtube_search",),
    "화면": ("screen_fast_plan", "site_look", "site_click", "site_type", "site_close"),
    "웹사이트": ("site_look", "site_click", "site_type", "site_close", "site_open", "site_read"),
    "브라우저": ("site_open", "site_look", "site_click", "site_type", "site_close"),
    "파일": ("attached_file", "send_file", "make_document"),
    "문서": ("make_document", "attached_file", "send_file"),
    "알림": ("recent_alerts", "daily_briefing"),
    "단톡방": ("ai_council",),
    # English / 中文 / 日本語
    "mail": ("mail_list", "mail_read", "mail_send", "mail_delete", "mail_move", "mail_scan_important"),
    "email": ("mail_list", "mail_read", "mail_send", "mail_scan_important"),
    "calendar": ("calendar_list", "calendar_add", "calendar_delete"),
    "schedule": ("calendar_list", "calendar_add", "daily_briefing"),
    "weather": ("get_weather", "air_quality", "daily_briefing"),
    "currency": ("exchange_rate",),
    "parcel": ("parcel_tracker",),
    "delivery": ("parcel_tracker",),
    "subscription": ("subscription_tracker",),
    "youtube": ("youtube_search",),
    "screen": ("screen_fast_plan", "site_look", "site_click"),
    "邮件": ("mail_list", "mail_read", "mail_send", "mail_scan_important"),
    "日程": ("calendar_list", "calendar_add", "daily_briefing"),
    "快递": ("parcel_tracker",),
    "メール": ("mail_list", "mail_read", "mail_send", "mail_scan_important"),
    "予定": ("calendar_list", "calendar_add", "daily_briefing"),
    "宅配": ("parcel_tracker",),
}

_코드_RE = re.compile(r"\b(?:[A-Za-z]{1,6}\d+[A-Za-z0-9-]*|\d+[A-Za-z]{1,6}[A-Za-z0-9-]*)\b")
_단위_RE = re.compile(r"^(?:\d+(?:k|p|hz|gb|tb|mb|kb|g|m|w|v|cm|mm|kg|in|inch)|[1-9]g)$", re.I)
_수정취소_RE = re.compile(
    r"(잘못\s*[찾찻말적]|수정\s*해야|고쳐\s*찾|바꿔\s*찾|다시\s*찾아|"
    r"기존.{0,12}(?:닫|취소|멈|지워|그만)|카드.{0,8}닫|"
    r"wrong\s+search|cancel\s+(?:search|job|task)|stop\s+(?:search|job|task)|"
    r"搜错了|取消搜索|検索.{0,4}(?:中止|キャンセル|やり直))",
    re.I,
)


def 도구이름(fs) -> str:
    return str(getattr(fs, "name", None) or (fs.get("name") if isinstance(fs, dict) else "") or "")


def 도구설명(fs) -> str:
    return str(getattr(fs, "description", None) or (fs.get("description") if isinstance(fs, dict) else "") or "")


def 도구_찾기(전체도구: list, 질의: str, 이미활성=None, 최대: int = 8) -> list:
    """질의어와 4개 국어 별칭표로 아직 장착되지 않은 관련 도구를 점수 순으로 고른다."""
    q = str(질의 or "").strip().lower()
    if not q:
        return []
    already = set(이미활성 or ())
    tokens = [w for w in re.split(r"[\s,./·|]+", q) if len(w) >= 2]
    alias_boost: set[str] = set()
    for kw, names in 별칭표.items():
        if kw in q:
            alias_boost.update(names)

    scored = []
    for fs in (전체도구 or []):
        nm = 도구이름(fs)
        if not nm or nm in already:
            continue
        desc = 도구설명(fs).lower()
        nml = nm.lower()
        score = 0
        if nm in alias_boost:
            score += 10
        if q in nml:
            score += 8
        if q in desc:
            score += 5
        for tok in tokens:
            if tok in nml:
                score += 4
            if tok in desc:
                score += 2
        if score > 0:
            scored.append((score, nm, fs))
    scored.sort(key=lambda x: (-x[0], x[1]))
    lim = max(1, min(16, int(최대 or 8)))
    return [x[2] for x in scored[:lim]]


def 활성도구_고르기(전체도구: list, 추가활성=None, 지연켬: bool = False) -> list:
    """지연켬=False 면 전체 도구 반환(기본 호환), True 면 핵심도구 + 추가활성만 반환."""
    if not 지연켬:
        return list(전체도구 or [])
    allow = set(핵심도구) | set(추가활성 or ())
    return [fs for fs in (전체도구 or []) if 도구이름(fs) in allow]


def 요약(전체도구: list, 추가활성=None, 지연켬: bool = False) -> dict:
    """현재 도구 경량화 상태 및 예상 절감 비율 계산."""
    total = len(전체도구 or [])
    active = 활성도구_고르기(전체도구, 추가활성, 지연켬=지연켬)
    core_only = 활성도구_고르기(전체도구, (), 지연켬=True)
    saved_pct = round((1 - len(core_only) / total) * 100, 1) if total > 0 else 0.0
    return {
        "ok": True,
        "지연켬": bool(지연켬),
        "전체도구수": total,
        "현재활성수": len(active),
        "핵심도구수": len(core_only),
        "예상프롬프트절감률": saved_pct,
        "핵심목록": sorted(도구이름(fs) for fs in core_only),
    }


def _코드집합(text: str) -> set[str]:
    return {m.lower() for m in _코드_RE.findall(str(text or "")) if not _단위_RE.match(m)}


def 모델코드_환각검사(원본질의: str, 후보검색어: str) -> dict:
    """후보 검색어가 원본 질의에 없던 모델코드(예: S55C)를 지어냈는지 검사하고 안전 검색어를 돌려준다."""
    orig = str(원본질의 or "").strip()
    cand = str(후보검색어 or "").strip()
    if not cand:
        return {"ok": True, "안전검색어": orig, "차단됨": False, "지어낸코드": []}
    invented = sorted(_코드집합(cand) - _코드집합(orig))
    if invented:
        return {"ok": False, "안전검색어": orig, "차단됨": True, "지어낸코드": invented}
    return {"ok": True, "안전검색어": cand, "차단됨": False, "지어낸코드": []}


def 알림글_정리(text: str) -> str:
    """알림·푸시 문구에서 깨져 보이는 마크다운 기호(**, __, ###, 백틱, 링크 문법)를 깔끔한 평문으로 정리."""
    s = str(text or "")
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"(\*\*|__)(.+?)\1", r"\2", s)
    s = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def 수정취소_판정(발화: str) -> bool:
    """사용자가 기존 검색·작업을 잘못 찾았다며 수정·취소·닫기를 요청한 발화인지 판정."""
    t = str(발화 or "").strip()
    return bool(t and len(t) <= 80 and _수정취소_RE.search(t))
