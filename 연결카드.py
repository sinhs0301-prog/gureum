"""연결 카드 — 구글 캘린더 같은 연결을 대화 안 카드에서 한다(화면의 카드 그리기 코드를 그대로 씀).
지키는 것
  · 연결 부탁('구글 로그인', '구글 캘린더 연결해 줘')은 코드가 알아듣는다 — AI 가 못 알아듣거나, 안 하고 '연결했어요'라고 말하는 일이 없게.
  · 연결됐는지는 저장된 사실(구글연결.상태)로만 말한다. 카드를 띄운 것은 '연결한 것'이 아니다.
  · 로그인은 구글 화면에서 사용자가 직접 한다. 구름은 비밀번호를 보지 않는다.
  · 일정 넣기 같은 쓰기는 확인 카드에서 '네'를 눌러야 실행된다.
길: GET /api/kbs/cards · POST /api/kbs/card/act  (본체가 붙임)"""
import asyncio
import collections
import re
import secrets
import threading
import time

import 구글연결

카드들 = collections.OrderedDict()
_LOCK = threading.Lock()
_취소 = {}            # 카드 id → threading.Event(로그인 그만두기)
_확인 = {}            # 카드 id → async 실행 함수(네를 눌렀을 때)
말하기 = {"fn": None}  # 본체가 넣음: fn(글) — 카드에서 끝난 일을 대화에 한 줄로(코드가 아는 사실만)
KEEP = 30

보호짧게 = "구름은 구글 비밀번호를 보지 않아요"
보호 = ("로그인은 구글 화면에서 직접 해요. 구름은 비밀번호를 보지 않고, 받은 연결 열쇠만 이 PC 에 윈도우 계정으로 잠가 둬요. "
      "구글 일정은 입력을 학습·제품 개선에 쓸 수 있는 AI 로는 보내지 않아요. 연결은 언제든 '구글 연결 끊어 줘'로 끊을 수 있어요.")

_구글 = re.compile(r"구글|google|지메일|gmail|캘린더|calendar", re.I)
_끊기 = re.compile(r"끊|해제|로그\s*아웃|log\s*out|disconnect|연결\s*취소", re.I)
_상태 = re.compile(r"(로그인|연결|연동)\s*(은|는|이|가)?\s*(됐|됬|되었|돼|되어|된|되|했|한|상태|확인|잘)", re.I)
_하기 = re.compile(r"(로그인|연결|연동|sign\s*in|log\s*in|login|connect)\s*(해|하자|할래|하고|할게|하기|좀|부탁|시켜|[.!~ ]*$)", re.I)
_방법 = re.compile(r"방법|어떻게|하는\s*법|뭐야|무엇|왜")
_목록 = re.compile(r"연결할\s*수\s*있는|뭘\s*연결|무엇을\s*연결|연결\s*목록|연결\s*가능")


def 알아듣기(text):
    """사용자 말 → {"동작": "연결"|"끊기"|"상태"|"목록", "곳": "구글"} 또는 None(= AI 에게 넘김). 짧은 부탁만 본다."""
    t = str(text or "").strip()
    if not t or len(t) > 60:
        return None
    if _목록.search(t):
        return {"동작": "목록"}
    if not _구글.search(t) or _방법.search(t):
        return None
    if _끊기.search(t):
        return {"동작": "끊기", "곳": "구글"}
    if _상태.search(t):
        return {"동작": "상태", "곳": "구글"}
    if _하기.search(t):
        return {"동작": "연결", "곳": "구글"}
    return None


def _id():
    return "c" + secrets.token_hex(6)


def _넣기(c):
    with _LOCK:
        카드들[c["id"]] = c
        while len(카드들) > KEEP:
            카드들.popitem(last=False)
    return c


def 목록():
    with _LOCK:
        return [dict(c) for c in 카드들.values()]


def _열린(곳):
    with _LOCK:
        return next((c for c in reversed(카드들.values()) if c.get("곳") == 곳 and not c.get("끝남")), None)


열린카드 = _열린


def _로그인칸(c):
    c.update({"로그인폼": True, "방식": "아이디", "아이디폼": False, "소셜": ["구글"], "진행중": False,
              "안내": "아래 단추를 누르면 기본 브라우저에 구글 로그인 화면이 열려요. 구글 화면에서 달력 칸에 체크해 주세요.",
              "기억링크": "구글 화면이 안 보이나요?", "보호짧게": 보호짧게, "보호": 보호})


def 구글카드():
    """구글 캘린더 연결 카드를 띄움(이미 열린 카드가 있으면 그것). → 카드"""
    old = _열린("구글 캘린더")
    if old is not None:
        return old
    now = time.time()
    c = {"id": _id(), "종류": "연결", "곳": "구글 캘린더", "제목": "구글 캘린더 연결", "상태": "로그인", "상태글": "연결 전",
         "생긴초": now, "시작초": now, "진행": [{"글": "구글 캘린더를 연결하면 일정을 물어보고 새 일정을 넣을 수 있어요."}], "끝남": False}
    if 구글연결.클라이언트() is None:
        c.update({"상태": "멈춤", "상태글": "준비 필요"})
        c["진행"].append({"글": "이 시험판에는 구글 로그인에 필요한 값이 아직 들어 있지 않아요. 정식 설치 파일에는 들어갑니다."})
    else:
        _로그인칸(c)
    return _넣기(c)


def _끝(c, 상태, 상태글, 글=None, **kw):
    c.update({"상태": 상태, "상태글": 상태글, "로그인폼": False, "진행중": False, **kw})
    if 글:
        c.setdefault("진행", []).append({"글": 글})
    if 상태 in ("끝", "그만"):
        c.update({"끝남": True, "끝초": time.time()})


def _말(글):
    fn = 말하기["fn"]
    if fn is not None:
        try:
            fn(글)
        except Exception:  # noqa: BLE001
            pass


def _구글로그인(c, open_browser=None):
    ev = threading.Event()
    _취소[c["id"]] = ev
    c.update({"상태": "진행", "상태글": "구글 로그인 중", "로그인폼": False, "진행중": True})
    c["진행"].append({"글": "브라우저에 구글 로그인 화면을 열었어요. 로그인이 끝나면 여기에 표시돼요."})

    def work():
        try:
            who = 구글연결.로그인(open_browser=open_browser, cancel=ev)
        except Exception as ex:  # noqa: BLE001
            if ev.is_set():
                return
            msg = str(ex) if isinstance(ex, RuntimeError) else f"로그인 중 문제가 생겼어요({type(ex).__name__})."
            _끝(c, "멈춤", "연결 안 됨", msg)
            _로그인칸(c)
            return
        finally:
            _취소.pop(c["id"], None)
        st = 구글연결.상태()
        if not st["연결"]:          # 저장된 사실로 다시 확인 — 저장이 안 됐으면 연결됐다고 하지 않음
            _끝(c, "멈춤", "연결 안 됨", "로그인은 했지만 이 PC 에 저장하지 못했어요. 다시 눌러 주세요.")
            _로그인칸(c)
            return
        _끝(c, "끝", "연결됨", 결과=f"구글 캘린더가 연결됐어요(계정 {who}).",
           제안=[{"설명": "이제 일정을 물어볼 수 있어요.", "글": "오늘 일정 알려 줘"}])
        _말(f"구글 캘린더가 연결됐어요(계정 {who}). 이제 '오늘 일정 알려 줘'처럼 물어보시면 돼요.")
    threading.Thread(target=work, daemon=True, name="google-login").start()


def 확인카드(제목, 문구, 실행, 곳="일정"):
    """쓰기 전 확인 카드. 실행 = async 함수() → 결과 글. '네'를 눌러야 불림. → 카드"""
    now = time.time()
    c = {"id": _id(), "종류": "일정", "곳": 곳 + ":" + secrets.token_hex(3), "제목": 제목, "상태": "확인", "상태글": "확인 기다림",
         "생긴초": now, "시작초": now, "진행": [], "허락": {"문구": 문구}, "끝남": False}
    _확인[c["id"]] = 실행
    return _넣기(c)


async def 동작(cid, 무엇, 값=None, open_browser=None):
    """카드 단추 → {"ok", "카드", "말"?}"""
    값 = 값 or {}
    with _LOCK:
        c = 카드들.get(cid)
    if c is None:
        return {"ok": False, "말": "그 카드는 이미 닫혔어요."}
    if 무엇 == "그만":
        ev = _취소.get(cid)
        if ev is not None:
            ev.set()
        _확인.pop(cid, None)
        c.pop("허락", None)
        _끝(c, "그만", "그만둠")
        return {"ok": True, "카드": c}
    if c.get("끝남"):
        return {"ok": True, "카드": c}
    if c.get("종류") == "연결":
        if 무엇 == "방식" and 값.get("방식") == "구글":
            if 구글연결.클라이언트() is None:
                return {"ok": False, "카드": c, "말": "이 시험판에는 구글 로그인에 필요한 값이 아직 없어요."}
            if c.get("상태") != "진행":
                _구글로그인(c, open_browser)
            return {"ok": True, "카드": c}
        if 무엇 == "기억안남":
            return {"ok": True, "카드": c, "말": "기본 브라우저에 구글 로그인 창이 열려요. 안 보이면 작업 표시줄의 브라우저 아이콘을 눌러 보세요."}
        if 무엇 == "다시":
            _로그인칸(c)
            c.update({"상태": "로그인", "상태글": "연결 전"})
            return {"ok": True, "카드": c}
    if 무엇 == "답" and cid in _확인:
        fn = _확인.pop(cid)
        c.pop("허락", None)
        if 값.get("허락") is not True:
            _끝(c, "그만", "안 함")
            _말("알겠어요. 넣지 않았어요.")
            return {"ok": True, "카드": c}
        c.update({"상태": "진행", "상태글": "하는 중", "진행중": True})
        try:
            said = await fn()
            _끝(c, "끝", "했어요", 결과=said)
        except Exception as ex:  # noqa: BLE001
            said = str(ex) if str(ex) else f"하지 못했어요({type(ex).__name__})."
            _끝(c, "그만", "못 했어요", said)
        _말(said)
        return {"ok": True, "카드": c}
    return {"ok": True, "카드": c}


def 구글말(intent):
    """알아들은 부탁 → (구름이 할 말, 카드 또는 None). 저장된 사실로만 말한다."""
    st = 구글연결.상태()
    what = intent.get("동작")
    if what == "목록":
        if st["연결"]:
            return f"지금 연결돼 있는 것: 구글 캘린더(계정 {st['계정']}). 이 판에서 연결할 수 있는 것은 구글 캘린더 하나예요.", None
        return "이 판에서 연결할 수 있는 것은 구글 캘린더예요. '구글 캘린더 연결해 줘'라고 하시면 연결 카드를 띄울게요.", None
    if what == "상태":
        if st["연결"]:
            return f"네, 구글 캘린더가 연결돼 있어요(계정 {st['계정']}" + (f", {st['때']}에 연결" if st["때"] else "") + ").", None
        if _열린("구글 캘린더") is not None:
            return "아니요, 구글 캘린더는 아직 연결되지 않았어요. 아래 연결 카드에서 [구글로 계속하기]를 눌러 주세요.", None
        return "아니요, 구글 캘린더는 아직 연결돼 있지 않아요. '구글 캘린더 연결해 줘'라고 하시면 연결 카드를 띄울게요.", None
    if what == "끊기":
        if not st["연결"]:
            return "구글 캘린더는 연결돼 있지 않아요.", None
        return 구글연결.끊기(), None
    if st["연결"]:
        return f"구글 캘린더는 이미 연결돼 있어요(계정 {st['계정']}). 다른 계정으로 바꾸려면 먼저 '구글 연결 끊어 줘'라고 해 주세요.", None
    c = 구글카드()
    if c.get("상태") == "멈춤" and c.get("상태글") == "준비 필요":
        return "구글 캘린더 연결 카드를 띄웠어요. 다만 이 시험판에는 구글 로그인에 필요한 값이 아직 없어서 지금은 연결할 수 없어요.", c
    return "구글 캘린더 연결 카드를 띄웠어요. 카드의 [구글로 계속하기]를 누르면 구글 로그인 화면이 열려요. 아직 연결된 것은 아니에요.", c


# AI 가 '연결했다'고 지어내는 말 잡기 — 연결돼 있지 않은데 연결·로그인을 끝냈다고 하는 문장
_거짓 = re.compile(r"(구글|google|캘린더|calendar)[^.!?\n]{0,30}(연결|로그인|연동)[^.!?\n]{0,6}(했|해\s*드렸|해드렸|됐|되었|완료|마쳤|끝났|성공)", re.I)
_부정 = re.compile(r"않|안\s*됐|안\s*되|못\s*했|아직|없")


def 거짓완료(text):
    """AI 답의 한 조각이 '구글을 연결했다'는 말인데 실제로는 연결돼 있지 않으면 True."""
    t = str(text or "")
    return bool(_거짓.search(t)) and not _부정.search(t) and not 구글연결.상태()["연결"]


바로잡는말 = "구글 캘린더는 아직 연결되지 않았어요. 연결 카드에서 [구글로 계속하기]를 눌러야 연결돼요."


def 붙이기(app, open_browser=None):
    from fastapi import Request
    from fastapi.responses import JSONResponse

    @app.get("/api/kbs/cards")
    async def cards():
        return {"ok": True, "카드": 목록()}

    @app.post("/api/kbs/card/act")
    async def card_act(request: Request):
        try:
            d = await request.json()
            assert isinstance(d, dict)
        except Exception:  # noqa: BLE001
            return JSONResponse({"ok": False, "말": "잘못된 요청"}, status_code=400)
        return await 동작(str(d.get("id") or ""), str(d.get("동작") or ""), d, open_browser=open_browser)

    @app.get("/api/connect/state")
    async def connect_state():
        return {"ok": True, "구글": await asyncio.to_thread(구글연결.상태)}
