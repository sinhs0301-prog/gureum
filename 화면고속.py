# -*- coding: utf-8 -*-
"""구름 고속 화면 제어 계획기(클린룸 공개판) — 4단 역할 배분 · 단축 실행 · 묶음 검증 · 안내 모드 · 안전 문지기.

원칙:
  1) 일반 클릭·입력은 저지연(low)으로, 막힐 때만 고추론(high)으로 자동 승격한다.
  2) 단순·안전 앱 실행과 기본 탐색(홈·뒤로·최근 앱)은 비전 호출 없이 즉시 단축 실행한다.
  3) 한 번에 최대 4개 동작 묶음(클릭 → 입력 → 엔터 등)을 검증하되, 위험 동작·비밀번호 칸 직전에서 반드시 멈춘다.
  4) 사용자가 마우스·키보드·화면을 건드리면 즉시 양보(일시정지)한다.
  5) 안내 모드(guide)에서는 실제 클릭 없이 위치 강조(highlight)만 반환한다.
"""
from __future__ import annotations

import hashlib
import re

MAX_BATCH = 4

_위험어 = re.compile(
    r"(?:결제|송금|이체|구매|주문확정|충전|환불|삭제|영구\s*삭제|탈퇴|초기화|포맷|보내기|전송|발송|"
    r"pay|purchase|checkout|transfer|delete|remove|format|send|submit)",
    re.I,
)
_비밀칸 = re.compile(r"(?:비밀번호|패스워드|암호|카드번호|보안코드|cvc|cvv|password|passwd|pin|otp)", re.I)
_복합지시 = re.compile(
    r"(?:열고|열어서|켜고|켜서|들어가서|검색|찾아|입력|보내|전송|결제|송금|구매|삭제|눌러|클릭|확인|작성|적어|에서|하고|해\s*주고|"
    r"and\s+then|then\s+|search|type|click|send|pay|delete)",
    re.I,
)
_허용동작 = frozenset({"click", "double", "type", "key", "scroll", "open", "wait", "highlight"})

_단축탐색 = (
    (re.compile(r"^(?:홈|홈\s*화면|home)(?:으로|에)?(?:\s*(?:가|가줘|이동|이동해줘|돌아가|go))?\s*[.!?]?$", re.I), "home", "홈 화면 이동"),
    (re.compile(r"^(?:뒤로|이전\s*화면|back)(?:으로)?(?:\s*(?:가|가줘|이동|돌아가|눌러줘|go))?\s*[.!?]?$", re.I), "back", "뒤로 이동"),
    (re.compile(r"^(?:최근\s*앱|앱\s*목록|recents)(?:\s*(?:열어|열어줘|보여줘|open))?\s*[.!?]?$", re.I), "recents", "최근 앱 열기"),
)
_단축열기 = re.compile(
    r"^(?:(?:폰|PC|데스크톱)(?:에서)?\s*)?([가-힣a-zA-Z0-9\s._+-]{1,28}?)\s*"
    r"(?:앱\s*)?(?:열어\s*줘|열어줘|열어|켜\s*줘|켜줘|실행해\s*줘|실행해줘|open|launch)\s*[.!?]?$",
    re.I,
)
_앱별칭 = {
    "계산기": ("calculator", "calc"),
    "메모장": ("notepad", "notes", "memo"),
    "메모": ("notes", "memo", "keep", "notepad"),
    "설정": ("settings", "preferences"),
    "카메라": ("camera",),
    "브라우저": ("chrome", "edge", "firefox", "safari", "browser"),
    "크롬": ("chrome",),
    "달력": ("calendar", "캘린더"),
    "시계": ("clock",),
    "파일": ("files", "explorer", "finder"),
}


def 지원기능() -> dict:
    """공개판 고속 화면 제어 기능 요약."""
    return {
        "ok": True,
        "엔진": "gureum-fast-screen/1",
        "역할단계": ["motor(low)", "decide(high)", "brain(high)", "verify(os-diff)"],
        "묶음최대": MAX_BATCH,
        "단축지원": True,
        "안내모드": True,
        "사람양보": True,
        "위험확인": True,
    }


def 역할_선택(단계: int = 1, 실패수: int = 0, 막힘: bool = False) -> dict:
    """4단 역할 배분: 평소 저지연(motor/low), 1회 실패·막힘은 decide(high), 2회+ 실패는 brain(high)."""
    fails = max(0, int(실패수 or 0))
    if fails >= 2:
        return {"역할": "brain", "추론강도": "high", "최대토큰": 2400, "까닭": "연속 실패로 심층 추론 승격"}
    if fails == 1 or bool(막힘):
        return {"역할": "decide", "추론강도": "high", "최대토큰": 1200, "까닭": "재시도·막힘 구간 정밀 판단"}
    return {"역할": "motor", "추론강도": "low", "최대토큰": 450, "까닭": f"{max(1, int(단계 or 1))}단계 저지연 고속 실행"}


def _정규(글: str) -> str:
    return re.sub(r"[\s\-_.·]+", "", str(글 or "")).casefold()


def _앱찾기(이름: str, 앱목록: list) -> str | None:
    n = _정규(이름)
    if not n or not 앱목록:
        return None
    후보 = [str(x).strip() for x in 앱목록 if str(x).strip()]
    for a in 후보:
        if _정규(a) == n:
            return a
    부분 = [a for a in 후보 if n in _정규(a) or _정규(a) in n]
    if 부분:
        return sorted(부분, key=lambda x: abs(len(_정규(x)) - len(n)))[0]
    for 대표, 별칭들 in _앱별칭.items():
        묶음 = (대표,) + 별칭들
        if any(_정규(k) == n or _정규(k) in n for k in 묶음):
            for k in 묶음:
                for a in 후보:
                    if _정규(k) in _정규(a):
                        return a
    return None


def 단축_찾기(목표: str, 플랫폼: str = "desktop", 앱목록: list | None = None) -> dict | None:
    """단순·단일 안전 조작이면 비전 호출 없이 즉시 실행할 동작 1건을 돌려준다."""
    g = str(목표 or "").strip()
    if not g or len(g) > 48 or _복합지시.search(g) or _위험어.search(g):
        return None
    for rx, key_name, why in _단축탐색:
        if rx.match(g):
            return {
                "단축": True,
                "플랫폼": str(플랫폼 or "desktop"),
                "동작": {"act": "key", "key": key_name, "label": why},
                "까닭": f"비전 생략 단축 실행: {why}",
            }
    m = _단축열기.match(g)
    if m and 앱목록:
        찾음 = _앱찾기(m.group(1), list(앱목록))
        if 찾음:
            return {
                "단축": True,
                "플랫폼": str(플랫폼 or "desktop"),
                "동작": {"act": "open", "app": 찾음, "label": f"{찾음} 열기"},
                "까닭": f"비전 생략 단축 실행: {찾음}",
            }
    return None


def 변화_판정(앞상태: dict | None, 뒤상태: dict | None) -> dict:
    """OS/UI 스냅샷(창제목·초점·요소목록·화면지문) 비교로 재캡처 전 즉시 변화를 판정한다."""
    a = 앞상태 if isinstance(앞상태, dict) else {}
    b = 뒤상태 if isinstance(뒤상태, dict) else {}
    if not a:
        return {"바뀜": True, "종류": "첫관찰", "설명": "초기 화면 기록"}
    사유 = []
    if str(a.get("창제목") or "") != str(b.get("창제목") or ""):
        사유.append("창전환")
    if str(a.get("초점") or "") != str(b.get("초점") or ""):
        사유.append("초점변화")
    ha = hashlib.sha1(repr(a.get("요소") or []).encode("utf-8")).hexdigest()[:12]
    hb = hashlib.sha1(repr(b.get("요소") or []).encode("utf-8")).hexdigest()[:12]
    if ha != hb:
        사유.append("요소변화")
    if a.get("화면해시") and b.get("화면해시") and str(a.get("화면해시")) != str(b.get("화면해시")):
        사유.append("화면변화")
    if 사유:
        return {"바뀜": True, "종류": 사유[0], "목록": 사유, "설명": " · ".join(사유)}
    return {"바뀜": False, "종류": "변화없음", "목록": [], "설명": "화면·UI 변화 없음"}


def 묶음_검사(
    동작목록: list,
    목표: str = "",
    *,
    안내모드: bool = False,
    사람입력: bool = False,
) -> dict:
    """최대 4개 연속 동작 묶음을 안전 검증한다.

    - 사람입력=True: 즉시 양보(일시정지)
    - 비밀번호 칸: 무조건 차단
    - 위험 동작(결제·송금·삭제·전송): 실행 목록에 넣지 않고 직전에서 확인 요청으로 정지
    - 안내모드=True: 실제 클릭 대신 위치 강조(highlight) 동작으로 변환
    """
    if 사람입력:
        return {"ok": True, "상태": "사람양보", "실행": [], "확인필요": None, "차단": [], "클릭없음": True}
    실행 = []
    차단 = []
    확인필요 = None
    for raw in list(동작목록 or [])[:MAX_BATCH]:
        if not isinstance(raw, dict):
            continue
        act = str(raw.get("act") or "").strip().lower()
        if act not in _허용동작:
            차단.append({"동작": raw, "까닭": f"허용되지 않은 동작({act or '빈값'})"})
            continue
        label = " ".join(str(raw.get(k) or "") for k in ("label", "target", "app", "key")).strip()
        if raw.get("password") is True or _비밀칸.search(label):
            차단.append({"동작": raw, "까닭": "비밀번호·보안 입력칸은 사용자가 직접 입력해야 합니다."})
            break
        if _위험어.search(label) or raw.get("send") is True:
            확인필요 = {
                "동작": dict(raw),
                "까닭": f"위험·외부 영향 동작({label or act})은 사용자 확인 후에만 실행합니다.",
                "목표": str(목표 or "")[:120],
            }
            break
        item = dict(raw)
        if 안내모드:
            item = {
                "act": "highlight",
                "target": str(raw.get("label") or raw.get("target") or raw.get("app") or act),
                "x": raw.get("x"),
                "y": raw.get("y"),
                "원동작": act,
            }
        실행.append(item)
    상태 = "안내표시" if 안내모드 else ("확인대기" if 확인필요 else ("차단됨" if 차단 and not 실행 else "실행가능"))
    return {
        "ok": True,
        "상태": 상태,
        "실행": 실행,
        "확인필요": 확인필요,
        "차단": 차단,
        "클릭없음": bool(안내모드 or not 실행),
    }


def 빠른계획(
    목표: str,
    *,
    플랫폼: str = "desktop",
    앱목록: list | None = None,
    후보동작: list | None = None,
    단계: int = 1,
    실패수: int = 0,
    막힘: bool = False,
    안내모드: bool = False,
    사람입력: bool = False,
) -> dict:
    """단축 확인 → 4단 역할 선택 → 안전 묶음 검증을 한 번에 수행한다."""
    역할 = 역할_선택(단계=단계, 실패수=실패수, 막힘=막힘)
    if 사람입력:
        return {"ok": True, "역할": 역할, "단축": None, **묶음_검사([], 목표, 안내모드=안내모드, 사람입력=True)}
    단축 = None
    if int(단계 or 1) <= 1 and int(실패수 or 0) == 0 and not 후보동작:
        단축 = 단축_찾기(목표, 플랫폼=플랫폼, 앱목록=앱목록)
    목록 = [단축["동작"]] if 단축 else list(후보동작 or [])
    검사 = 묶음_검사(목록, 목표, 안내모드=안내모드, 사람입력=False)
    return {
        "ok": True,
        "플랫폼": str(플랫폼 or "desktop"),
        "역할": 역할,
        "단축": 단축,
        **검사,
    }
