"""연결 카드 — 구글 캘린더·사이트 로그인·메일 같은 연결과, 하기 전에 묻는 확인을 대화 안 카드에서 한다(화면의 카드 그리기 코드를 그대로 씀).
지키는 것
  · 연결 부탁('구글 로그인', '네이버 연결해 줘')은 코드가 알아듣는다 — AI 가 못 알아듣거나, 안 하고 '연결했어요'라고 말하는 일이 없게.
  · 연결됐는지는 코드가 아는 사실로만 말한다(구글 = 저장된 연결 열쇠, 사이트 = 구름 전용 크롬의 로그인 쿠키 — 사이트연결.py). 카드를 띄운 것은 '연결한 것'이 아니다.
  · 로그인은 구글 화면이나 앱 안 로그인 창에서 사용자가 직접 한다. 구름은 계정 비밀번호를 받지도 보지도 않는다.
  · 메일만은 '앱 비밀번호'를 받는다(계정 비밀번호가 아님 — 메일.py). 사용자가 메일 연결 카드에 직접 넣고, 그 값은 카드 → 이 PC 의 본체 → 잠근 파일로만 간다.
    카드·기록·대화·AI 어디에도 남기지 않는다.
  · 넣기·지우기·끊기 같은 일은 확인 카드에서 '네'를 눌러야 실행된다(무엇을 묻는지는 확인문.py). 확인 카드는 10분이 지나면 닫힌다.
길: GET /api/kbs/cards · POST /api/kbs/card/act · GET /api/kbs/sites · POST /api/kbs/connect · POST /api/kbs/check  (본체가 붙임)"""
import asyncio
import collections
import re
import secrets
import threading
import time

import 구글연결
import 로그인창
import 메일
import 사이트연결
import 크롬통로

카드들 = collections.OrderedDict()
_LOCK = threading.Lock()
_취소 = {}            # 카드 id → threading.Event(로그인 그만두기)
_확인 = {}            # 카드 id → (async 실행 함수(네를 눌렀을 때), 안 한다고 했을 때 할 말)
_말번호 = {"n": 0}     # 사용자가 한 말의 수 — 글로 한 '네'는 확인 카드가 뜬 바로 다음 말일 때만 그 카드의 답으로 본다
확인수명 = 600
말하기 = {"fn": None}  # 본체가 넣음: fn(글) — 카드에서 끝난 일을 대화에 한 줄로(코드가 아는 사실만)
_기록 = {"fn": print}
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
_메일낱말 = re.compile(r"메일|mail", re.I)
_지메일 = re.compile(r"지\s*메일|g\s*메일|gmail", re.I)


def 알아듣기(text):
    """사용자 말 → {"동작": "연결"|"끊기"|"상태"|"목록", "곳": "구글" 또는 사이트 열쇠} 또는 None(= AI 에게 넘김). 짧은 부탁만 본다."""
    t = str(text or "").strip()
    if not t or len(t) > 60:
        return None
    if _목록.search(t):
        return {"동작": "목록"}
    if _메일낱말.search(t):                    # 메일 연결·끊기·상태만 코드가 처리. '메일 읽어 줘' 같은 말은 AI 에게 간다
        what = None if _방법.search(t) else "끊기" if _끊기.search(t) else "상태" if _상태.search(t) else "연결" if _하기.search(t) else None
        if what is None:
            return None
        if _지메일.search(t):
            return {"동작": "안됨", "곳": "지메일"}
        ks = 메일.찾기(t)
        return {"동작": what, "곳": ks[0]} if len(ks) == 1 else {"동작": what, "곳": "메일"} if not ks else None
    g, sites = bool(_구글.search(t)), 사이트연결.찾기(t)
    if _방법.search(t) or (g and sites) or len(sites) > 1 or not (g or sites):
        return None
    곳 = "구글" if g else sites[0]
    if _끊기.search(t):
        return {"동작": "끊기", "곳": 곳}
    if _상태.search(t):
        return {"동작": "상태", "곳": 곳}
    if _하기.search(t):
        return {"동작": "연결", "곳": 곳}
    return None


def 새말():
    """본체가 사용자 말을 받을 때마다 부른다."""
    _말번호["n"] += 1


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


def 확인카드(제목, 문구, 실행, 곳="일정", 안함말=None, 자세히=None, 주의=None, 단추만=False, 단추=None):
    """하기 전 확인 카드. 실행 = async 함수() → 결과 글. '네'를 눌러야(또는 바로 다음 말로 '네'라고 해야) 불림. → 카드
    자세히 = 그대로 보여 줄 것({"줄": [[이름, 값]…], "본문": 글}) · 주의 = 주의 줄들 · 단추만 = 글로 한 '네'는 받지 않고 카드 단추로만 ·
    단추 = (하는 단추 글, 안 하는 단추 글) — 비우면 '네, 진행해 주세요'·'아니요'."""
    now = time.time()
    c = {"id": _id(), "종류": "확인", "곳": 곳 + ":" + secrets.token_hex(3), "제목": 제목, "상태": "확인", "상태글": "확인 기다림",
         "생긴초": now, "시작초": now, "진행": [], "허락": {"문구": 문구}, "끝남": False, "말번호": _말번호["n"]}
    if 단추:
        c["허락"].update({"네": 단추[0], "아니": 단추[1]})
    if 자세히:
        c["자세히"] = 자세히
    if 주의:
        c["주의"] = list(주의)
    if 단추만:
        c["단추만"] = True
    _확인[c["id"]] = (실행, 안함말 or "알겠어요. 하지 않았어요.")
    return _넣기(c)


def 떠있는확인(곳):
    """그 일(곳 이름)로 떠서 아직 답을 기다리는 확인 카드가 있으면 그 카드(이번 차례에 다시 물은 것으로 표시), 없으면 None — 같은 것을 두 장 띄우지 않으려고."""
    with _LOCK:
        cs = [c for c in 카드들.values() if c.get("종류") == "확인" and str(c.get("곳", "")).startswith(곳 + ":") and c["id"] in _확인 and not c.get("끝남")]
    c = next((c for c in cs if not _낡았나(c)), None)
    if c is not None:
        c["말번호"] = _말번호["n"]      # 이번 차례에 다시 물은 것으로 친다(바로 다음 말의 '네'·'아니요'를 이 카드의 답으로 알아듣게)
    return c


def _낡았나(c):
    if time.time() - float(c.get("생긴초") or 0) <= 확인수명:
        return False
    _확인.pop(c["id"], None)
    c.pop("허락", None)
    _끝(c, "그만", "시간이 지나 닫음", "10분 동안 답이 없어 하지 않고 닫았어요.")
    return True


def 기다리는확인(바로뒤=True):
    """답을 기다리는 확인 카드들. 바로뒤 = 카드가 뜬 바로 다음 사용자 말에서만 세는 것(글로 한 답에 씀)."""
    with _LOCK:
        cs = [c for c in 카드들.values() if c["id"] in _확인 and not c.get("끝남")]
    return [c for c in cs if not _낡았나(c) and (not 바로뒤 or c.get("말번호") == _말번호["n"] - 1)]


async def 동작(cid, 무엇, 값=None, open_browser=None, 알림=True):
    """카드 단추 → {"ok", "카드", "말"?}. 알림=False 면 확인 카드의 결과를 대화에 따로 알리지 않고 "한말"로 돌려준다(글로 답했을 때 — 부른 쪽이 그 말을 한다)."""
    값 = 값 or {}
    tell = _말 if 알림 else (lambda _t: None)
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
    if 무엇 == "로그인창" and c.get("로그인창"):
        ok, why = await 로그인창.하나().쓸수있나()
        if not ok:
            return {"ok": False, "카드": c, "말": why}
        return {"ok": True, "카드": c, "로그인창": c["로그인창"]}
    if c.get("메일") and 무엇 == "로그인":       # 메일 연결 카드의 [연결] — 값(메일 주소·앱 비밀번호)은 여기서 메일.연결로만 넘기고 어디에도 두지 않는다
        r = await asyncio.to_thread(메일.연결, c["메일"], 값.get("아이디"), 값.get("비번"), _기록["fn"])
        if not r.get("ok"):
            c.update({"오류글": r.get("말") or "연결하지 못했어요.", "상태글": "연결 안 됨"})
            return {"ok": False, "카드": c}
        for k in ("오류글", "메일폼", "큰안내", "안내링크", "안내", "아이디칸", "비번칸"):
            c.pop(k, None)
        _끝(c, "끝", "연결됨", 결과=r["말"], 제안=[{"설명": "이제 메일을 물어볼 수 있어요.", "글": "안 읽은 메일 알려 줘"}])
        tell(r["말"] + " 이제 '안 읽은 메일 알려 줘'처럼 물어보시면 돼요.")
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
        if _낡았나(c):
            return {"ok": True, "카드": c, "말": "시간이 지나 이 확인 카드는 닫혔어요. 하지 않았어요."}
        fn, 안함말 = _확인.pop(cid)
        c.pop("허락", None)
        if 값.get("허락") is not True:
            _끝(c, "그만", "안 함")
            tell(안함말)
            return {"ok": True, "카드": c, "한말": 안함말}
        c.update({"상태": "진행", "상태글": "하는 중", "진행중": True})
        try:
            said = await fn()
            _끝(c, "끝", "했어요", 결과=said)
        except Exception as ex:  # noqa: BLE001
            said = str(ex) if str(ex) else f"하지 못했어요({type(ex).__name__})."
            _끝(c, "그만", "못 했어요", said)
        tell(said)
        return {"ok": True, "카드": c, "한말": said}
    return {"ok": True, "카드": c}


def 구글말(intent):
    """알아들은 부탁 → (구름이 할 말, 카드 또는 None). 저장된 사실로만 말한다."""
    st = 구글연결.상태()
    what = intent.get("동작")
    if what == "목록":
        more = "".join(f", {v['이름']}(로그인 창에서 직접 로그인)" for v in 사이트연결.사이트표.values()) + "".join(f", {v['이름']}(앱 비밀번호로 연결)" for v in 메일.메일표.values())
        if st["연결"]:
            return f"지금 구글 캘린더가 연결돼 있어요(계정 {st['계정']}). 이 판에서 연결할 수 있는 것은 구글 캘린더{more}예요. 설정 → 앱·서비스 연결에서도 볼 수 있어요.", None
        return f"이 판에서 연결할 수 있는 것은 구글 캘린더{more}예요. '구글 캘린더 연결해 줘'처럼 말하거나 설정 → 앱·서비스 연결에서 고르시면 연결 카드를 띄울게요.", None
    if what == "상태":
        if st["연결"]:
            return f"네, 구글 캘린더가 연결돼 있어요(계정 {st['계정']}" + (f", {st['때']}에 연결" if st["때"] else "") + ").", None
        if _열린("구글 캘린더") is not None:
            return "아니요, 구글 캘린더는 아직 연결되지 않았어요. 아래 연결 카드에서 [구글로 계속하기]를 눌러 주세요.", None
        return "아니요, 구글 캘린더는 아직 연결돼 있지 않아요. '구글 캘린더 연결해 줘'라고 하시면 연결 카드를 띄울게요.", None
    if what == "끊기":
        if not st["연결"]:
            return "구글 캘린더는 연결돼 있지 않아요.", None

        async def run():
            return await asyncio.to_thread(구글연결.끊기)

        c = 확인카드("구글 연결 끊기 확인", f"구글 캘린더 연결(계정 {st['계정']})을 끊을까요? 이 PC 에 둔 연결 열쇠를 지워요.", run, 곳="연결 끊기", 안함말="알겠어요. 끊지 않았어요.")
        return "구글 캘린더 연결을 끊기 전에 확인 카드를 띄웠어요. 카드에서 '네'를 누르면 끊어요. 아직 끊지 않았어요.", c
    if st["연결"]:
        return f"구글 캘린더는 이미 연결돼 있어요(계정 {st['계정']}). 다른 계정으로 바꾸려면 먼저 '구글 연결 끊어 줘'라고 해 주세요.", None
    c = 구글카드()
    if c.get("상태") == "멈춤" and c.get("상태글") == "준비 필요":
        return "구글 캘린더 연결 카드를 띄웠어요. 다만 이 시험판에는 구글 로그인에 필요한 값이 아직 없어서 지금은 연결할 수 없어요.", c
    return "구글 캘린더 연결 카드를 띄웠어요. 카드의 [구글로 계속하기]를 누르면 구글 로그인 화면이 열려요. 아직 연결된 것은 아니에요.", c


# ---------------------------------------------------------------- 사이트 로그인(앱 안 로그인 창에서 본인이 직접)
def 사이트카드(key):
    """사이트 로그인 카드를 띄움(이미 열린 카드가 있으면 그것). 카드의 [로그인 창 열기]가 앱 안 로그인 창을 연다. → 카드"""
    s = 사이트연결.사이트표[key]
    곳 = s["이름"] + " 로그인"
    old = _열린(곳)
    if old is not None:
        return old
    now = time.time()
    can = f"(지금은 {'·'.join(s['읽을곳'])})" if s["읽을곳"] else ""
    return _넣기({"id": _id(), "종류": "연결", "곳": 곳, "제목": 곳, "상태": "로그인", "상태글": "로그인 전", "생긴초": now, "시작초": now, "끝남": False, "로그인창": key,
                "진행": [{"글": f"아래 단추를 누르면 이 앱 안에 {s['이름']} 로그인 창이 열려요. 아이디·비밀번호는 그 창에 직접 넣어 주세요. " + 로그인창.지키는말},
                       {"글": f"로그인해 두면 구름이 {s['이름']}의 내 페이지{can}를 읽어 드릴 수 있어요. 읽기만 하고, 읽은 내용은 지금 연결한 AI 에게 전해져요."},
                       {"글": s.get("유지안내") or "로그인 정보는 이 PC 의 구름 전용 크롬에만 남아요."}]})


def 직접카드(이름, 까닭, 글):
    """구름이 사이트 일을 하다가 멈춘 자리(보안문자·본인 인증·다른 회사 화면) — 사용자가 그 화면을 직접 다루게 하는 카드. → 카드
    [그 화면 열기]는 로그인 창에 구름이 일하던 탭을 그대로 띄운다(이 PC 에서만)."""
    곳 = 이름 + " 직접 하기"
    old = _열린(곳)
    if old is not None:
        old.update({"상태글": 까닭, "진행": [{"글": 글}, {"글": 로그인창.지키는말}]})
        return old
    now = time.time()
    return _넣기({"id": _id(), "종류": "연결", "곳": 곳, "제목": f"{이름} — 직접 해 주세요", "상태": "멈춤", "상태글": 까닭, "생긴초": now, "시작초": now, "끝남": False,
                "로그인창": 로그인창.일탭열쇠, "창단추": "그 화면 열기", "진행": [{"글": 글}, {"글": 로그인창.지키는말}]})


async def 사이트말(intent):
    """알아들은 사이트 부탁 → (구름이 할 말, 카드 또는 None). 연결됐는지는 구름 전용 크롬에 물어본 사실로만 말한다."""
    key = intent.get("곳")
    s = 사이트연결.사이트표[key]
    what = intent.get("동작")
    ok, 글 = await 사이트연결.확인(key)
    if what == "상태":
        if ok is None:
            return f"{s['이름']} 로그인 상태를 지금은 확인하지 못했어요. {글}", None
        return ("네, " if ok else "아니요, ") + 글, None
    if what == "끊기":
        if ok is None:
            return f"{s['이름']} 로그인 상태를 지금은 확인하지 못했어요. {글}", None
        if not ok:
            return f"{s['이름']} 로그인 정보는 구름 전용 크롬에 없어요.", None

        async def run():
            return await 사이트연결.끊기(key)

        c = 확인카드(f"{s['이름']} 연결 끊기 확인", f"구름 전용 크롬에 있는 {s['이름']} 로그인 정보를 지울까요?", run, 곳="연결 끊기", 안함말="알겠어요. 지우지 않았어요.")
        return f"{s['이름']} 로그인 정보를 지우기 전에 확인 카드를 띄웠어요. 카드에서 '네'를 누르면 지워요. 아직 지우지 않았어요.", c
    if ok:
        return f"{s['이름']}에는 이미 로그인돼 있어요. 다른 계정으로 바꾸려면 먼저 '{s['이름']} 연결 끊어 줘'라고 해 주세요.", None
    c = 사이트카드(key)
    return f"{s['이름']} 로그인 카드를 띄웠어요. 카드의 [로그인 창 열기]를 눌러 직접 로그인해 주세요. 아직 연결된 것은 아니에요.", c


# ---------------------------------------------------------------- 메일(메일 주소 + 앱 비밀번호 — 카드에 직접 입력)
메일보호 = ("넣은 메일 주소와 앱 비밀번호는 이 PC 에만, 윈도우 계정으로 잠가 저장해요(잠그지 못하면 저장하지 않아요). 대화·기록·AI 에게는 보내지 않아요. "
        "메일 회사의 서버에만, 인증서를 확인한 잠근 연결로 보내요. 언제든 '메일 연결 끊어 줘'로 지울 수 있어요.")


def 메일카드(key):
    """메일 연결 카드를 띄움(이미 열린 카드가 있으면 그것). 메일 주소와 앱 비밀번호를 카드에 직접 넣는다. → 카드"""
    s = 메일.메일표[key]
    곳 = s["이름"] + " 연결"
    old = _열린(곳)
    if old is not None:
        return old
    now = time.time()
    return _넣기({"id": _id(), "종류": "연결", "곳": 곳, "제목": 곳, "상태": "로그인", "상태글": "연결 전", "생긴초": now, "시작초": now, "끝남": False, "메일": key,
                "로그인폼": True, "메일폼": True, "방식": "아이디", "소셜": [], "진행중": False,
                "아이디칸": f"메일 주소 (예: name@{s['도메인'][0]})", "비번칸": f"{s['비번이름']} (계정 비밀번호 아님)",
                "큰안내": f"계정의 원래 비밀번호가 아니라 '{s['비번이름']}'만 넣어 주세요.", "안내": s["준비"],
                "안내링크": {"글": f"{s['비번이름']} 만드는 법 — {s['이름']} 공식 안내 열기", "주소": s["안내"]},
                "보호짧게": "넣은 값은 이 PC 에만 잠가 저장해요", "보호": 메일보호,
                "진행": [{"글": "연결하면 구름이 메일을 읽어 드려요. 보내기·옮기기·휴지통에 넣기는 매번 확인 카드에서 '네'를 받은 뒤에만 해요."},
                       {"글": "읽은 메일 내용은 지금 연결한 AI 에게 전해져요. 이 PC 밖의 AI(클라우드)를 쓰고 있으면 그 회사로 가니, 그때는 읽기 전에 먼저 여쭤봐요."}]})


def 메일말(intent):
    """알아들은 메일 부탁 → (구름이 할 말, 카드 또는 None). 연결됐는지는 저장된 사실로만 말한다."""
    what, key = intent.get("동작"), intent.get("곳")
    names = "·".join(v["이름"] for v in 메일.메일표.values())
    on = 메일.계정들()
    if key == "지메일":
        return f"지메일은 이 판에서 아직 연결할 수 없어요. 메일은 {names}을 연결할 수 있고, 구글은 캘린더만 연결돼요('구글 캘린더 연결해 줘').", None
    if key == "메일":
        if what == "상태":
            if not on:
                return f"아니요, 연결된 메일이 없어요. {names}을 연결할 수 있어요.", None
            return "지금 연결된 메일: " + ", ".join(f"{메일.메일표[k]['이름']}({v['아이디']})" for k, v in on.items()) + ".", None
        if what == "끊기" and len(on) == 1:
            key = next(iter(on))
        elif what == "끊기":
            return ("연결된 메일이 없어요." if not on else "어느 메일을 끊을까요? " + "·".join(메일.메일표[k]["이름"] for k in on) + " 가운데 말씀해 주세요."), None
        else:
            return f"어느 메일을 연결할까요? {names}이 돼요. '{next(iter(메일.메일표.values()))['이름']} 연결해 줘'처럼 말씀해 주세요.", None
    s = 메일.메일표[key]
    if what == "상태":
        if key not in on:
            return f"아니요, {s['이름']}은 연결돼 있지 않아요.", None
        ok, 글 = 메일.다시확인(key)
        return ("네, " if ok else "지금은 확인하지 못했어요. " if ok is None else "아니요, ") + 글, None
    if what == "끊기":
        if key not in on:
            return f"{s['이름']}은 연결돼 있지 않아요.", None

        async def run():
            return await asyncio.to_thread(메일.끊기, key)

        c = 확인카드(f"{s['이름']} 연결 끊기 확인", f"{s['이름']} 연결({on[key]['아이디']})을 끊을까요? 이 PC 에 저장해 둔 메일 주소와 {s['비번이름']}를 지워요.", run,
                 곳="연결 끊기", 안함말="알겠어요. 끊지 않았어요.")
        return f"{s['이름']} 연결을 끊기 전에 확인 카드를 띄웠어요. 카드에서 '네'를 누르면 끊고 저장값을 지워요. 아직 끊지 않았어요.", c
    if key in on:
        return f"{s['이름']}은 이미 연결돼 있어요({on[key]['아이디']}). 다른 주소로 바꾸려면 먼저 '{s['이름']} 연결 끊어 줘'라고 해 주세요.", None
    c = 메일카드(key)
    return (f"{s['이름']} 연결 카드를 띄웠어요. 카드에 메일 주소와 {s['비번이름']}를 직접 넣어 주세요(계정의 원래 비밀번호가 아니에요). "
            "대화에는 적지 마세요. 아직 연결된 것은 아니에요."), c


async def 부탁말(intent):
    """알아들은 부탁 → (구름이 할 말, 카드 또는 None)"""
    if intent.get("곳") in 메일.메일표 or intent.get("곳") in ("메일", "지메일"):
        return await asyncio.to_thread(메일말, intent)
    if intent.get("곳") in 사이트연결.사이트표:
        return await 사이트말(intent)
    return await asyncio.to_thread(구글말, intent)


async def 창닫힘(key, 탭, 까닭):
    """로그인 창이 닫히기 직전(로그인창.py 가 부름) — 그 탭에 로그인 쿠키가 생겼는지 보고, 카드와 대화에 사실대로 알린다."""
    if key == 로그인창.일탭열쇠:          # 구름이 일하던 화면을 사용자가 직접 다룬 뒤 닫음 — '직접 해 주세요' 카드를 닫는다(됐는지는 구름이 다시 봐야 안다)
        with _LOCK:
            cs = [c for c in 카드들.values() if str(c.get("곳", "")).endswith(" 직접 하기") and not c.get("끝남")]
        for c in cs:
            c.pop("로그인창", None)
            _끝(c, "끝", "창을 닫음", 결과="창을 닫았어요. 이어서 하려면 구름에게 '계속해 줘'라고 말해 주세요.")
        return
    s = 사이트연결.사이트표.get(key)
    if not s:
        return
    c = _열린(s["이름"] + " 로그인")
    if 크롬통로.막힘말 in str(까닭 or ""):
        if c is not None:
            _끝(c, "멈춤", "사이트가 막음", 로그인창.막힌뒤말)
        return
    ok, 글 = await 사이트연결.확인(key, 탭)
    if ok:
        if c is not None:
            c.pop("로그인창", None)
            _끝(c, "끝", "연결됨", 결과=글)
        _말(f"{s['이름']} 로그인이 확인됐어요. " + 글)
        return
    if c is not None:
        c["상태글"] = "로그인 안 됨"
        c.setdefault("진행", []).append({"글": "창을 닫았지만 로그인은 확인되지 않았어요. 다시 하려면 [로그인 창 열기]를 눌러 주세요."})
    _말(f"{s['이름']} 로그인 창을 닫았어요. 로그인은 확인되지 않았어요." + (f" ({글})" if ok is None else ""))


def _구글확인():
    st = 구글연결.상태()
    if not st["연결"]:
        return {"ok": True, "연결됨": False, "말": "구글 캘린더는 연결돼 있지 않아요."}
    try:
        구글연결.토큰()
    except (PermissionError, ConnectionError) as ex:
        return {"ok": True, "연결됨": False, "말": str(ex)}
    except Exception as ex:  # noqa: BLE001
        return {"ok": True, "연결됨": False, "말": f"지금은 확인하지 못했어요({type(ex).__name__})."}
    return {"ok": True, "연결됨": True, "말": f"구글 캘린더 연결 정상이에요(계정 {st['계정']})."}


async def 사이트목록():
    """설정의 '앱·서비스 연결' 줄들. 연결됐다고 보여 주기 전에 다시 확인한다(적어 둔 옛 사실만으로 '연결됨'이라고 하지 않음)."""
    g = await asyncio.to_thread(구글연결.상태)
    gc = _열린("구글 캘린더")
    out = [{"id": "구글캘린더", "이름": "구글 캘린더", "분류": "일정 · 구글 화면에서 로그인", "연결됨": bool(g["연결"]), "연결중": bool(gc and gc.get("진행중"))}]
    for k, s in 사이트연결.사이트표.items():
        on, note = False, ""
        if 사이트연결.적힌사실(k).get("연결"):
            r, _글 = await 사이트연결.확인(k)
            on, note = r is True, (" · 지금은 확인 못 함" if r is None else "")
        out.append({"id": k, "이름": s["이름"], "분류": s["분류"] + " · 로그인 창에서 직접 로그인" + note, "연결됨": on, "연결중": _열린(s["이름"] + " 로그인") is not None})
    mails = await asyncio.to_thread(메일.계정들)
    for k, s in 메일.메일표.items():
        out.append({"id": k, "이름": s["이름"], "분류": "메일 · 앱 비밀번호로 연결" + (f" · {mails[k]['아이디']}" if k in mails else ""), "연결됨": k in mails,
                    "연결중": _열린(s["이름"] + " 연결") is not None})
    return out


# AI 가 '연결했다'고 지어내는 말 잡기 — 연결돼 있지 않은데 연결·로그인을 끝냈다고 하는 문장
_거짓 = re.compile(r"(구글|google|캘린더|calendar)[^.!?\n]{0,30}(연결|로그인|연동)[^.!?\n]{0,6}(했|해\s*드렸|해드렸|됐|되었|완료|마쳤|끝났|성공)", re.I)
_부정 = re.compile(r"않|안\s*됐|안\s*되|못\s*했|아직|없")


def 거짓완료(text):
    """AI 답의 한 조각이 '구글을 연결했다'는 말인데 실제로는 연결돼 있지 않으면 True."""
    t = str(text or "")
    return bool(_거짓.search(t)) and not _부정.search(t) and not 구글연결.상태()["연결"]


바로잡는말 = "구글 캘린더는 아직 연결되지 않았어요. 연결 카드에서 [구글로 계속하기]를 눌러야 연결돼요."


def 붙이기(app, open_browser=None, log=print):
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

    로그인창.하나(log).닫을때 = 창닫힘
    _기록["fn"] = log

    async def _id(request):
        try:
            d = await request.json()
            return str(d.get("id") or "") if isinstance(d, dict) else ""
        except Exception:  # noqa: BLE001
            return ""

    @app.get("/api/kbs/sites")
    async def sites():
        return {"ok": True, "사이트": await 사이트목록()}

    @app.post("/api/kbs/connect")
    async def connect(request: Request):
        sid = await _id(request)
        if sid == "구글캘린더":
            said, _c = await 부탁말({"동작": "연결", "곳": "구글"})
            return {"ok": True, "말": said}
        if sid in 사이트연결.사이트표 or sid in 메일.메일표:
            said, _c = await 부탁말({"동작": "연결", "곳": sid})
            return {"ok": True, "말": said}
        return {"ok": False, "말": "연결할 수 있는 곳이 아니에요."}

    @app.post("/api/kbs/check")
    async def check(request: Request):
        sid = await _id(request)
        if sid == "구글캘린더":
            return await asyncio.to_thread(_구글확인)
        if sid in 사이트연결.사이트표:
            ok, 글 = await 사이트연결.확인(sid)
            return {"ok": True, "연결됨": ok is True, "말": 글}
        if sid in 메일.메일표:
            ok, 글 = await asyncio.to_thread(메일.다시확인, sid)
            return {"ok": True, "연결됨": ok is not False and 메일.연결됐나(sid), "말": 글}
        return {"ok": False, "말": "연결할 수 있는 곳이 아니에요."}

    @app.get("/api/connect/state")
    async def connect_state():
        return {"ok": True, "구글": await asyncio.to_thread(구글연결.상태)}
