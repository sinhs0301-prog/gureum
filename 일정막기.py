"""구글 캘린더에서 읽은 일정 다루기 — 두 가지를 지킨다.
 (1) 입력을 학습·제품 개선에 쓸 수 있는 AI 로는 구글 일정이 섞인 대화를 보내지 않는다.
     달력 도구가 구글 답을 받으면 그 대화에 표시(google_seen)가 붙고, 그런 AI 로 가려 하면
     보내기 직전의 문(gate)에서 대화를 새로 시작해 지금 사용자 말만 보낸다. 달력 도구도 그런 AI 를 쓰는 동안은 일정을 읽지 않는다(blocked).
 (2) 일정이 든 줄은 이 PC 의 대화 기록 파일에 남기지 않는다(가리기).
AI 로 글을 보내는 자리는 구름_본체._AI보내기 하나이고 gate 는 그 안에서 부른다. 길이 늘어도(예비 AI 자동 전환·도와주는 AI·전화 AI)
그 함수를 지나게 하고 아래 '길' 에 이름을 넣는다. 지금 길: 대화 · 그림읽기 · 문서요약 · 일기.
대화 일기는 한 가지를 더 지킨다: 달력 도구를 쓴 차례와 일정 제목이 든 줄은 요약에 넣지 않는다(구름_본체.일기쓰기)."""
import re

TRAIN_HOST = "generativelanguage.googleapis.com"
_TITLES = set()
_ON = {"켬": False, "번": 0}
KEEP = 2000
길 = []                  # gate 를 단 길 이름 — 시험이 '모든 길에 문이 달렸는지' 볼 때 씀
지움자리 = "(구글 일정이 든 줄 — 이 PC 에 남기지 않음)"


def trains_at(addr, model=""):
    """이 주소·모델이 입력을 제품 개선에 쓸 수 있는 곳인가(무료 열쇠인지 가려낼 수 없어 그 회사 주소·모델 이름으로 봄)."""
    return TRAIN_HOST in str(addr or "").lower() or "gemini" in str(model or "").lower()


def blocked(brain):
    """지금 고른 AI 모델(두뇌 목록 한 칸)로 구글 일정을 보내면 안 되면 사용자에게 보여 줄 까닭, 되면 ''."""
    b = brain or {}
    if trains_at(b.get("주소"), b.get("모델")):
        return ("지금 고른 AI 모델(구글 제미나이)은 무료 열쇠로 쓰면 대화를 제품 개선에 쓸 수 있어요. 무료 열쇠인지 구름이 가려낼 수 없어서 "
                "구글 캘린더 일정은 이 AI 로 보내지 않도록 막아 뒀어요. 설정 → AI 모델에서 다른 AI(내 그래픽카드 AI 등)를 고르면 일정을 볼 수 있어요.")
    return ""


def taint(st):
    if st is not None:
        st.google_seen = True


def mark(st, titles=()):
    """달력 도구가 구글 답을 받을 때마다 — 그 대화에 표시하고 제목을 기억(이 실행 동안 메모리에만)."""
    _ON["켬"] = True
    _ON["번"] += 1
    taint(st)
    for t in titles:
        t = str(t or "").strip()
        if len(t) >= 2 and len(_TITLES) < KEEP:
            _TITLES.add(t)


def gate(st, msgs, addr, model="", 길이름="대화"):
    """보내기 직전의 문 → (보낼 메시지, 잘랐는지). 구글에서 온 것이 섞인 대화인데 막는 AI 로 가려 하면 시스템 글과 지금 사용자 말만 보냄."""
    if not getattr(st, "google_seen", False) or not trains_at(addr, model):
        return msgs, False
    system = next((m for m in msgs if isinstance(m, dict) and m.get("role") == "system"), None)
    last = next((m for m in reversed(msgs) if isinstance(m, dict) and m.get("role") == "user"), None)
    fn = getattr(st, "start_over", None)
    if callable(fn):
        fn()
    return ([system] if system else []) + ([last] if last else []), True


def used():
    return _ON["켬"]


def count():
    return _ON["번"]


def reset():
    """구글 캘린더를 끊을 때 — 기억해 둔 제목을 비움."""
    _ON["켬"] = False
    _TITLES.clear()


def has_title(text):
    text = str(text or "")
    return any(t in text or any(w in text for w in re.findall(r"[0-9A-Za-z가-힣぀-ヿ一-鿿]{2,}", t)) for t in _TITLES)


def 가리기(text):
    """대화 기록 파일에 쓰기 전에 — 구글 일정 제목이 든 줄은 자리만 남김."""
    return 지움자리 if used() and has_title(text) else text
