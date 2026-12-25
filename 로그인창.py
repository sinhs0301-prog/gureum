"""로그인 창 — 앱 안에서 '그 로그인 화면만' 열어, 본인이 직접 넣는다.
  · 구름이 띄운 크롬(크롬통로.py)의 탭 하나를 그림으로 받아 앱에 보여 주고, 앱에서 누른 자리·친 글자를 그 탭에 그대로 넘긴다.
  · 넘기는 것(글자·글쇠·누른 자리)과 화면 그림은 저장하지 않고, 기록에 적지 않고, AI 에게 보여 주지 않는다. 비밀번호·인증번호를 대화로 받지 않는다.
  · 여는 곳은 아래 '로그인자리' 표에 있는 곳뿐이다(AI 나 웹페이지가 건넨 주소로는 열지 않음).
  · 창을 연 화면만 볼 수 있다: 열 때 받은 '한 번 쓰는 열쇠'를 한 번 내고 받은 표로만 그림·입력이 오간다. 이 PC 안(127.0.0.1)에서만.
  · 사이트가 이 창에서의 로그인을 막거나 보안문자를 내면 돌아가는 길을 쓰지 않는다 — 본인이 풀거나, 안 되면 안 된다고 알린다.
  · 로그인 상태는 구름 전용 크롬 프로필(이 PC 안)에 남는다. '연결됐는지'는 이 창이 아니라 연결 확인(코드가 아는 사실)이 따로 본다.
  · 창은 한 번에 하나. 한동안 안 쓰면 스스로 닫힌다.
  · 직접 하기: 구름이 사이트 일을 하다가 보안문자·본인 인증·다른 회사 화면에서 멈추면, 그 '일하는 탭'을 이 창에 그대로 띄워 본인이 직접 한다.
    여는 주소를 받는 것이 아니라 이미 떠 있는 그 탭만 띄운다. 닫아도 그 탭은 남는다(구름이 이어서 볼 수 있게)."""
import asyncio
import base64
import contextlib
import hmac
import json
import secrets
import time
import urllib.parse

import 크롬통로

로그인자리 = {            # 열쇠 → (보여 줄 이름, 여는 주소). 연결 목록을 붙일 때 그 목록의 로그인 주소로 채운다.
    "네이버": ("네이버", "https://nid.naver.com/nidlogin.login"),
}
일탭열쇠 = "일하는탭"        # 로그인 자리 표의 열쇠가 아니라, 구름이 일하던 탭을 그대로 띄우라는 뜻
열쇠_수명 = 60
쉬면닫음_초 = 600
글쇠표 = {               # 앱이 보내는 글쇠 이름 → (key, code, 윈도우 글쇠 번호, 함께 넣는 글자)
    "Enter": ("Enter", "Enter", 13, "\r"), "Tab": ("Tab", "Tab", 9, ""), "Backspace": ("Backspace", "Backspace", 8, ""),
    "Delete": ("Delete", "Delete", 46, ""), "Escape": ("Escape", "Escape", 27, ""), "ArrowLeft": ("ArrowLeft", "ArrowLeft", 37, ""),
    "ArrowUp": ("ArrowUp", "ArrowUp", 38, ""), "ArrowRight": ("ArrowRight", "ArrowRight", 39, ""), "ArrowDown": ("ArrowDown", "ArrowDown", 40, ""),
    "Home": ("Home", "Home", 36, ""), "End": ("End", "End", 35, ""), "PageUp": ("PageUp", "PageUp", 33, ""), "PageDown": ("PageDown", "PageDown", 34, ""),
}
막는말 = "사이트가 이 창에서의 로그인을 막으면 구름은 돌아가는 길을 쓰지 않아요. 그때는 아래 [막혔어요]를 눌러 내 브라우저에서 직접 여세요."
막힌뒤말 = 크롬통로.막힘말 + ". 구름은 돌아가는 길을 쓰지 않아서 이 사이트에는 대신 들어가지 못해요."
지키는말 = "여기에 넣는 글자는 구름이 저장하지도, 기록하지도, AI 에게 보여 주지도 않아요."


def _수(v, lo, hi, 기본=0):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return 기본


def _같음(온것, 맞는것):
    return hmac.compare_digest(str(온것 or "").encode("utf-8"), str(맞는것).encode("utf-8"))


class 창:
    def __init__(self, 사이트, 이름, 탭):
        self.id = secrets.token_urlsafe(9)
        self.사이트, self.이름, self.탭 = 사이트, 이름, 탭
        self.열쇠, self.열쇠때, self.표 = secrets.token_urlsafe(24), time.time(), None
        self.그림, self.번호 = b"", 0
        self.쓴때 = time.time()
        self.닫힌까닭 = ""
        self.남김 = False           # 닫을 때 탭을 닫지 않는다(구름이 일하던 탭을 잠깐 넘겨받은 창)
        self._새그림 = asyncio.Event()

    def _일(self, method, p, session):
        if method == "Page.screencastFrame" and session == self.탭.s:
            try:
                self.그림 = base64.b64decode(p.get("data") or "")
            except ValueError:
                return
            self.번호 += 1
            self.탭._일거리(self.탭.크롬._조용히("Page.screencastFrameAck", {"sessionId": p.get("sessionId")}, session))
            self._깨움()
        elif method == "닫힘":
            self.닫힌까닭 = self.닫힌까닭 or "창이 닫혔어요."
            self._깨움()

    def _깨움(self):
        ev, self._새그림 = self._새그림, asyncio.Event()
        ev.set()

    def 정보(self):
        """화면 머리에 보여 줄 것 — 지금 어느 사이트인지(주소 전체가 아니라 사이트 이름만), 막은 것이 있었는지"""
        try:
            p = urllib.parse.urlsplit(self.탭.주소 or "")
            host, safe = (p.hostname or ""), p.scheme == "https"
        except ValueError:
            host, safe = "", False
        try:
            host = host.encode("idna").decode("ascii") if host else ""
        except UnicodeError:
            host = ""
        return {"사이트": host, "잠김": safe, "막음": len(self.탭.막힌), "새창": self.탭.새창}


class 관리:
    def __init__(self, 크롬고르기=None, log=print, 쉬면닫음=쉬면닫음_초):
        self.크롬고르기 = 크롬고르기 or _크롬고르기
        self.log, self.쉬면닫음 = log, 쉬면닫음
        self.창 = None
        self._지킴이 = None
        self.닫을때 = None        # async 함수(사이트 열쇠, 탭 또는 None, 까닭) — 창이 닫히기 직전에 불림(연결 확인이 그 탭에 로그인 쿠키가 있는지 봄)
        self.일탭 = None          # 함수() → (탭, 이름) 또는 None — 구름이 사이트 일을 하던 탭(사이트일.py 가 넣음)
        self.일창닫힘 = None      # async 함수(까닭) — 넘겨받은 창을 닫은 뒤에 불림

    async def 쓸수있나(self):
        c, why = await self.크롬고르기()
        return (c is not None), why

    async def 열기(self, 사이트, 너비=480, 높이=720):
        if str(사이트 or "") == 일탭열쇠:
            return await self._일탭열기(너비, 높이)
        자리 = 로그인자리.get(str(사이트 or ""))
        if not 자리:
            return {"ok": False, "오류": "그 사이트는 로그인 창으로 열 수 없어요."}
        크롬, why = await self.크롬고르기()
        if 크롬 is None:
            return {"ok": False, "오류": why}
        await self._닫기("새 로그인 창을 열었어요.")
        w, h = int(_수(너비, 320, 1280, 480)), int(_수(높이, 400, 1200, 720))
        try:
            tab = await 크롬.새탭(따로=False, 크기=(w, h))
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError, OSError) as ex:
            self.log(f"로그인 창: 크롬 탭을 열지 못함({type(ex).__name__})")
            return {"ok": False, "오류": "로그인 창을 띄울 크롬을 켜지 못했어요."}
        win = 창(str(사이트), 자리[0], tab)
        tab.알림 = win._일
        r = await tab.가기(자리[1], 15)
        if r.get("오류"):
            await tab.닫기()
            return {"ok": False, "오류": r["오류"]}
        try:
            await tab.부름("Page.startScreencast", {"format": "jpeg", "quality": 70, "maxWidth": w, "maxHeight": h, "everyNthFrame": 1})
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError):
            await tab.닫기()
            return {"ok": False, "오류": "로그인 화면을 받아 오지 못했어요."}
        self.창 = win
        if self._지킴이 is None or self._지킴이.done():
            self._지킴이 = asyncio.get_running_loop().create_task(self._쉬면닫기())
        self.log(f"로그인 창 열림: {win.이름}")
        return {"ok": True, "id": win.id, "열쇠": win.열쇠, "이름": win.이름, "너비": w, "높이": h, "안내": 지키는말, "막힘안내": 막는말}

    async def _일탭열기(self, 너비, 높이):
        got = self.일탭() if self.일탭 else None
        if not got or got[0].닫힘 or got[0].걸림:
            return {"ok": False, "오류": "지금 구름이 일하던 화면이 없어요."}
        tab, name = got
        await self._닫기("새 창을 열었어요.")
        w, h = int(_수(너비, 320, 1280, 480)), int(_수(높이, 400, 1200, 720))
        win = 창(일탭열쇠, name, tab)
        win.남김 = True
        tab.알림 = win._일
        try:
            await tab.크기(w, h)
            await tab.부름("Page.startScreencast", {"format": "jpeg", "quality": 70, "maxWidth": w, "maxHeight": h, "everyNthFrame": 1})
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError):
            tab.알림 = None
            return {"ok": False, "오류": "그 화면을 받아 오지 못했어요."}
        self.창 = win
        if self._지킴이 is None or self._지킴이.done():
            self._지킴이 = asyncio.get_running_loop().create_task(self._쉬면닫기())
        self.log(f"직접 하기 창 열림: {win.이름}")
        return {"ok": True, "id": win.id, "열쇠": win.열쇠, "이름": win.이름, "너비": w, "높이": h, "안내": 지키는말, "막힘안내": "다 하셨으면 [다 했어요, 닫기]를 눌러 주세요. 구름이 이어서 볼 수 있어요.",
                "머리": f"{win.이름} — 직접 해 주세요", "닫는말": "창을 닫았어요. 이어서 하려면 구름에게 '계속해 줘'라고 말해 주세요."}

    def 붙기(self, id_, 열쇠):
        """한 번 쓰는 열쇠 → 이 창의 표. 열쇠는 한 번 쓰면 사라지고, 1분이 지나도 사라진다."""
        w = self.창
        if not w or w.id != id_ or not w.열쇠 or not _같음(열쇠, w.열쇠):
            return {"ok": False, "오류": "이 로그인 창에 붙을 수 없어요."}
        fresh = time.time() - w.열쇠때 <= 열쇠_수명
        w.열쇠 = None
        if not fresh:
            return {"ok": False, "오류": "시간이 지나 이 로그인 창에 붙을 수 없어요. 다시 열어 주세요."}
        w.표 = secrets.token_urlsafe(24)
        return {"ok": True, "표": w.표}

    def _내창(self, id_, 표):
        w = self.창
        if w and w.id == id_ and w.표 and _같음(표, w.표):
            return w
        return None

    async def 그림(self, id_, 표, after=0, wait=10.0):
        """→ ("그림", 번호, jpeg, 정보) | ("없음",) | ("닫힘", 까닭) | ("거절",)"""
        w = self._내창(id_, 표)
        if not w:
            return ("거절",)
        w.쓴때 = time.time()
        end = time.time() + _수(wait, 0, 25, 10)
        while True:
            if w.탭.걸림 or w.닫힌까닭 or w.탭.닫힘:
                why = w.탭.걸림 or w.닫힌까닭 or "창이 닫혔어요."
                await self._닫기(why)
                return ("닫힘", why)
            if w.번호 > int(_수(after, 0, 1e12)) and w.그림:
                return ("그림", w.번호, w.그림, w.정보())
            left = end - time.time()
            if left <= 0:
                return ("없음",)
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(w._새그림.wait(), min(left, 2.0))

    async def 넣기(self, id_, 표, 일):
        """앱에서 온 누름·글자를 그 탭에 넘긴다. 무엇이 왔는지는 어디에도 남기지 않는다."""
        w = self._내창(id_, 표)
        if not w or not isinstance(일, dict):
            return {"ok": False, "오류": "이 로그인 창에 넣을 수 없어요."}
        w.쓴때 = time.time()
        tab, kind = w.탭, 일.get("종류")
        x, y = _수(일.get("x"), 0, 4000), _수(일.get("y"), 0, 4000)
        mod = int(_수(일.get("보조"), 0, 15)) & 15
        try:
            if kind == "마우스":
                typ = {"누름": "mousePressed", "뗌": "mouseReleased", "움직임": "mouseMoved"}.get(일.get("일"))
                if not typ:
                    return {"ok": False, "오류": "모르는 입력"}
                moved = typ == "mouseMoved"
                await tab.부름("Input.dispatchMouseEvent", {"type": typ, "x": x, "y": y, "button": "none" if moved else "left",
                                                          "buttons": 1 if typ == "mousePressed" else 0, "clickCount": 0 if moved else 1})
            elif kind == "휠":
                await tab.부름("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": _수(일.get("dy"), -2000, 2000)})
            elif kind == "글":
                text = str(일.get("글") or "")[:500]
                if text:
                    await tab.부름("Input.insertText", {"text": text})
            elif kind == "글쇠":
                k = 글쇠표.get(str(일.get("글쇠") or ""))
                if not k:
                    return {"ok": False, "오류": "모르는 입력"}
                base = {"key": k[0], "code": k[1], "windowsVirtualKeyCode": k[2], "nativeVirtualKeyCode": k[2], "modifiers": mod}
                await tab.부름("Input.dispatchKeyEvent", {**base, "type": "keyDown" if k[3] else "rawKeyDown", **({"text": k[3]} if k[3] else {})})
                await tab.부름("Input.dispatchKeyEvent", {**base, "type": "keyUp"})
            elif kind == "전체선택":
                base = {"key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2}
                await tab.부름("Input.dispatchKeyEvent", {**base, "type": "rawKeyDown", "commands": ["selectAll"]})
                await tab.부름("Input.dispatchKeyEvent", {**base, "type": "keyUp"})
            elif kind == "뒤로":
                await tab.값("history.back()")
            elif kind == "다시읽기":
                await tab.부름("Page.reload")
            else:
                return {"ok": False, "오류": "모르는 입력"}
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError):
            return {"ok": False, "오류": "로그인 창이 닫혔어요."}
        return {"ok": True}

    async def 닫기(self, id_, 표):
        if not self._내창(id_, 표):
            return {"ok": False, "오류": "이 로그인 창을 닫을 수 없어요."}
        await self._닫기("닫았어요.")
        return {"ok": True}

    async def 막혔음(self, id_, 표, 열기=None):
        """사용자가 '사이트가 막았다'고 알림 → 창을 닫고, 그 사이트의 로그인 주소를 사용자의 평소 브라우저로 연다(표에 있는 주소만). 구름은 거기에 손대지 않는다."""
        w = self._내창(id_, 표)
        if not w:
            return {"ok": False, "오류": "이 로그인 창을 닫을 수 없어요."}
        url = 로그인자리[w.사이트][1] if w.사이트 in 로그인자리 else ""
        if w.남김:
            await self._닫기("닫았어요.")
            return {"ok": True, "말": "창을 닫았어요. 구름은 막힌 곳을 돌아가지 않아요. 이 일은 내 브라우저에서 직접 해 주세요.", "열었음": False}
        await self._닫기(크롬통로.막힘말 + ".")
        opened = False
        if url.startswith("https://"):
            import webbrowser
            try:
                opened = bool((열기 or webbrowser.open)(url))
            except Exception:  # noqa: BLE001
                opened = False
        self.log(f"로그인 창: 사이트가 막았다고 알림({w.이름}) · 내 브라우저로 {'엶' if opened else '못 엶'}")
        return {"ok": True, "말": 막힌뒤말 + (" 내 브라우저에서 그 사이트를 열어 드렸어요." if opened else ""), "열었음": opened}

    async def _닫기(self, 까닭):
        w, self.창 = self.창, None
        if not w:
            return
        w.닫힌까닭 = w.닫힌까닭 or 까닭
        w.그림 = b""
        w._깨움()
        with contextlib.suppress(Exception):
            await w.탭.크롬._조용히("Page.stopScreencast", None, w.탭.s)
        if w.남김:                      # 넘겨받은 탭은 닫지 않고 돌려준다
            if w.탭.알림 == w._일:
                w.탭.알림 = None
            if self.일창닫힘 is not None:
                with contextlib.suppress(Exception):
                    await self.일창닫힘(w.닫힌까닭)
            if self.닫을때 is not None:           # '직접 해 주세요' 카드를 닫게 알린다(됐는지는 구름이 화면을 다시 봐야 안다)
                with contextlib.suppress(Exception):
                    await self.닫을때(w.사이트, None, w.닫힌까닭)
            self.log(f"직접 하기 창 닫힘: {w.이름}")
            return
        if self.닫을때 is not None:
            try:
                await self.닫을때(w.사이트, None if (w.탭.닫힘 or w.탭.걸림) else w.탭, w.닫힌까닭)
            except Exception as ex:  # noqa: BLE001
                self.log(f"로그인 창: 닫은 뒤 확인을 못 함({type(ex).__name__})")
        with contextlib.suppress(Exception):
            await w.탭.닫기()
        self.log(f"로그인 창 닫힘: {w.이름}")

    async def _쉬면닫기(self):
        while self.창 is not None:
            await asyncio.sleep(min(20, max(0.05, self.쉬면닫음 / 4)))
            w = self.창
            if w and time.time() - w.쓴때 > self.쉬면닫음:
                await self._닫기("한동안 쓰지 않아 닫았어요.")


async def _크롬고르기():
    """로그인 창을 띄울 크롬 → (크롬, "") 또는 (None, 까닭). 구름 전용 우분투의 크롬 먼저, 없으면 이 PC 의 전용 크롬."""
    import 웹자리

    why = "로그인 창을 띄울 크롬이 없어요. 이 PC 에 크롬이나 엣지가 깔려 있어야 해요."
    for name in ("우분투크롬", "전용크롬"):
        ok, _w = 웹자리.등록부[name]({}).환경()
        if not ok:
            continue
        됨, 글 = 크롬통로.확인(name)
        if 됨 is None:
            됨, 글 = await 크롬통로.살피기(name)
        if 됨:
            return 크롬통로.하나(name), ""
        why = 글 or why
    return None, why


_하나 = {"값": None}


def 하나(log=print):
    if _하나["값"] is None:
        _하나["값"] = 관리(log=log)
    return _하나["값"]


def 붙이기(app, log=print):
    """웹 길: /api/loginwin/* — 화면의 로그인 창이 씀. 그림·입력 길은 창의 표(X-Gureum-Win)가 있어야 한다."""
    from fastapi import Request
    from fastapi.responses import JSONResponse, Response

    async def body(request):
        try:
            d = await request.json()
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}

    def 표(request):
        return request.headers.get("x-gureum-win") or ""

    @app.get("/api/loginwin/sites")
    async def sites():
        ok, why = await 하나(log).쓸수있나()
        return {"ok": True, "목록": [{"열쇠": k, "이름": v[0]} for k, v in 로그인자리.items()], "쓸수있음": ok, "까닭": why, "안내": 지키는말, "막힘안내": 막는말}

    @app.post("/api/loginwin/open")
    async def open_(request: Request):
        d = await body(request)
        return await 하나(log).열기(d.get("사이트"), d.get("너비") or 480, d.get("높이") or 720)

    @app.post("/api/loginwin/attach")
    async def attach(request: Request):
        d = await body(request)
        return 하나(log).붙기(str(d.get("id") or ""), d.get("열쇠"))

    @app.get("/api/loginwin/frame")
    async def frame(request: Request, id: str = "", after: int = 0, wait: float = 10.0):  # noqa: A002
        r = await 하나(log).그림(id, 표(request), after, wait)
        if r[0] == "그림":
            return Response(content=r[2], media_type="image/jpeg",
                            headers={"X-N": str(r[1]), "X-Info": json.dumps(r[3], ensure_ascii=True), "Cache-Control": "no-store"})
        if r[0] == "없음":
            return Response(status_code=204)
        if r[0] == "닫힘":
            return JSONResponse({"ok": False, "닫힘": True, "까닭": r[1]}, status_code=410)
        return JSONResponse({"ok": False, "오류": "이 로그인 창을 볼 수 없어요."}, status_code=403)

    @app.post("/api/loginwin/input")
    async def input_(request: Request):
        d = await body(request)
        return await 하나(log).넣기(str(d.get("id") or ""), 표(request), d.get("일"))

    @app.post("/api/loginwin/blocked")
    async def blocked(request: Request):
        d = await body(request)
        return await 하나(log).막혔음(str(d.get("id") or ""), 표(request))

    @app.post("/api/loginwin/close")
    async def close(request: Request):
        d = await body(request)
        return await 하나(log).닫기(str(d.get("id") or ""), 표(request))
