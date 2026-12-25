"""크롬을 부리는 통로 — 네트워크 포트를 하나도 열지 않는다.
크롬은 --remote-debugging-pipe 로 띄운다. 조작 명령은 그 프로세스에 물린 관(파이프)으로만 오가고, --remote-debugging-port 는 쓰지 않는다.
  · 전용크롬(윈도우) : 이 PC 에 이미 깔린 크롬·엣지를 구름 전용 프로필로 안 보이게 띄우고, 넘겨준 관 손잡이 둘로 주고받는다.
  · 우분투크롬       : 구름 전용 우분투(작업PC.py) 안에서 크롬을 띄우고, 그 wsl.exe 의 표준 입력·출력을 관으로 쓴다(안에서 3<&0 4>&1 로 이어 줌).
  오가는 꼴: JSON 하나 + \\0.
바깥 페이지가 이 PC·집 안 기기를 건드리지 못하게 겹으로 막는다:
  ① 크롬이 이 PC·사설 주소 글자를 아예 못 풀게 해 둠(--host-resolver-rules)
  ② 요청마다 멈춰 세워 주소를 풀어 보고, 안쪽이면 끊음(넘어가는 주소마다 다시)
  ③ 실제로 붙은 상대 주소가 안쪽이면 그 탭을 멈춤      ④ 웹소켓이 안쪽으로 가면 그 탭을 멈춤      ⑤ 새 창·내려받기·알림 창은 받지 않음
읽기·검색에 쓰는 탭은 그때마다 새로 만든 '따로 방'(로그인 정보가 없는 방)에서 열고, 끝나면 방째로 버린다.
여기서는 조작 내용(명령에 실린 값·입력 글자·화면·주소)을 기록에 남기지 않는다 — 남기는 것은 명령 이름과 오류 종류뿐이다.
사이트가 자동 프로그램을 막으면 돌아가는 길을 쓰지 않는다(숨기는 옵션·브라우저 이름 바꾸기를 하지 않음). 못 열면 못 열었다고 알린다."""
import asyncio
import contextlib
import fnmatch
import itertools
import json
import os
import queue
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

import 웹도구

안쪽말 = "이 컴퓨터나 집 안쪽(사설) 주소는 열 수 없어요."
막힘말 = "이 사이트가 자동 크롬을 막았어요"          # 사이트가 자동 프로그램을 거절했을 때 — 돌아가지 않고 이렇게 알리고 멈춘다
못푸는글자 = ("localhost", "*.localhost", "*.local", "127.*", "10.*", "192.168.*", "169.254.*", "0.0.0.0", "[::1]",
          *("172." + str(n) + ".*" for n in range(16, 32)))
안쪽_못풀기 = ", ".join("MAP " + h + " ~NOTFOUND" for h in 못푸는글자)
동시탭 = 3
쉬면끔_초 = 300


def 크롬인자(프로필, 더=()):
    """크롬을 띄울 때 붙이는 것. 포트를 여는 옵션은 없다(시험이 확인)."""
    return ["--headless=new", "--remote-debugging-pipe", "--user-data-dir=" + 프로필, "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--disable-sync", "--disable-component-update", "--disable-background-networking", "--mute-audio",
            "--disable-features=Translate,MediaRouter,OptimizationHints", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--host-resolver-rules=" + 안쪽_못풀기, "--disable-quic", "--window-size=1100,800", *더]


def 깔린크롬(platform=None):
    """이 PC(윈도우·맥·리눅스)에 깔린 크롬 또는 엣지의 실행 파일(없으면 None) — 새로 받지 않고 있는 것만 씀"""
    plat = platform or sys.platform
    if plat == "darwin":
        home = os.path.expanduser("~")
        cands = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            os.path.join(home, "Applications", "Google Chrome.app", "Contents", "MacOS", "Google Chrome"),
        ]
        return next((p for p in cands if os.path.isfile(p)), None)
    if plat.startswith("win"):
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
            for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
                p = os.path.join(base or "", rel)
                if base and os.path.isfile(p):
                    return p
        return None
    return next((shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge") if shutil.which(n)), None)


def 유닉스_명령(exe, 프로필, 더=()):
    """macOS·리눅스에서 포트를 열지 않고 3번·4번 관(파이프)으로 크롬을 띄우는 명령."""
    args = " ".join(_따옴(a) for a in 크롬인자(프로필, 더))
    return ["sh", "-c", f"exec {_따옴(exe)} {args} about:blank 3<&0 4>&1 </dev/null >/dev/null 2>&1"]


def 띄우기_유닉스(exe, 프로필, 더=()):
    os.makedirs(프로필, exist_ok=True)
    return 띄우기_표준입출력(유닉스_명령(exe, 프로필, 더))


def 띄우기_윈도우(exe, 프로필, 더=()):
    """깔린 크롬을 전용 프로필로 띄움 → (프로세스, 쓰는 관, 읽는 관). 크롬에게는 관 손잡이 둘만 넘어간다(그 밖의 손잡이는 물려주지 않음)."""
    import msvcrt

    os.makedirs(프로필, exist_ok=True)
    a_r, a_w = os.pipe()          # 우리가 쓰고 크롬이 읽음
    b_r, b_w = os.pipe()          # 크롬이 쓰고 우리가 읽음
    hr, hw = msvcrt.get_osfhandle(a_r), msvcrt.get_osfhandle(b_w)
    os.set_handle_inheritable(hr, True)
    os.set_handle_inheritable(hw, True)
    si = subprocess.STARTUPINFO()
    si.lpAttributeList = {"handle_list": [hr, hw]}
    try:
        proc = subprocess.Popen([exe, *크롬인자(프로필, 더), f"--remote-debugging-io-pipes={hr},{hw}", "about:blank"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                startupinfo=si, close_fds=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        for fd in (a_r, a_w, b_r, b_w):
            with contextlib.suppress(OSError):
                os.close(fd)
        raise
    os.close(a_r)
    os.close(b_w)
    return proc, os.fdopen(a_w, "wb", buffering=0), os.fdopen(b_r, "rb", buffering=0)


def 우분투_프로필(사용자):
    return "/home/" + 사용자 + "/.config/gureum-chrome"


def 우분투_프로필지우기_명령(배포판, 사용자):
    """구름 전용 우분투 안의 크롬 프로필(로그인 정보)만 지우는 명령 — 정해 둔 그 폴더 하나. 다 지워졌으면 0 으로 끝난다."""
    p = _따옴(우분투_프로필(사용자))
    return ["wsl.exe", "--distribution", 배포판, "--user", 사용자, "--exec", "sh", "-c", f"rm -rf -- {p} && test ! -e {p}"]


def 우분투_명령(배포판, 사용자, 더=()):
    """구름 전용 우분투 안에서 크롬을 띄우는 명령. 크롬의 3번·4번 관을 wsl.exe 의 표준 입력·출력에 잇는다."""
    args = " ".join(_따옴(a) for a in 크롬인자(우분투_프로필(사용자), ("--disable-gpu", *더)))
    return ["wsl.exe", "--distribution", 배포판, "--user", 사용자, "--exec", "sh", "-c",
            "exec google-chrome " + args + " about:blank 3<&0 4>&1 </dev/null >/dev/null 2>&1"]


def _따옴(s):
    return "'" + str(s).replace("'", "'\\''") + "'"


def 띄우기_표준입출력(cmd):
    """명령 하나를 띄우고 그 표준 입력·출력을 관으로 씀 → (프로세스, 쓰는 관, 읽는 관)"""
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return proc, proc.stdin, proc.stdout


class 오류(Exception):
    def __init__(self, 일, 글=""):
        super().__init__(일)
        self.일, self.글 = 일, 글


class 끊김(Exception):
    pass


class 통로:
    """크롬과 주고받는 줄 하나. 읽기·쓰기는 스레드가 하고, 답과 알림은 루프로 넘긴다."""

    def __init__(self, proc, 쓰기, 읽기, loop, log=print):
        self.proc, self._w, self._r, self.loop, self.log = proc, 쓰기, 읽기, loop, log
        self._n = itertools.count(1)
        self._기다림 = {}
        self._듣는이 = {}
        self._q = queue.Queue()
        self.살아있음 = True
        self.끊기면 = None
        threading.Thread(target=self._읽는일, daemon=True).start()
        threading.Thread(target=self._쓰는일, daemon=True).start()

    def _루프로(self, fn, *a):
        with contextlib.suppress(RuntimeError):          # 루프가 이미 닫혔으면 버림
            self.loop.call_soon_threadsafe(fn, *a)

    def _읽는일(self):
        buf = bytearray()
        try:
            while True:
                chunk = self._r.read(65536)
                if not chunk:
                    break
                buf += chunk
                while True:
                    i = buf.find(b"\0")
                    if i < 0:
                        break
                    raw = bytes(buf[:i])
                    del buf[:i + 1]
                    if raw:
                        self._루프로(self._받음, raw)
        except (OSError, ValueError):
            pass
        self._루프로(self._끊어짐)

    def _쓰는일(self):
        while True:
            b = self._q.get()
            if b is None:
                return
            try:
                self._w.write(b)
                self._w.flush()
            except (OSError, ValueError):
                self._루프로(self._끊어짐)
                return

    def _받음(self, raw):
        try:
            m = json.loads(raw)
        except ValueError:
            return
        if not isinstance(m, dict):
            return
        if "id" in m:
            got = self._기다림.pop(m["id"], None)
            if got and not got[0].done():
                if m.get("error"):
                    got[0].set_exception(오류(got[1], str((m["error"] or {}).get("message") or "")[:200]))
                else:
                    got[0].set_result(m.get("result") or {})
            return
        fn = self._듣는이.get(m.get("sessionId") or "")
        if fn:
            try:
                fn(str(m.get("method") or ""), m.get("params") or {}, m.get("sessionId") or "")
            except Exception as ex:  # noqa: BLE001
                self.log(f"크롬 알림을 다루다 오류({str(m.get('method'))[:40]}): {type(ex).__name__}")

    def _끊어짐(self):
        if not self.살아있음:
            return
        self.살아있음 = False
        for fut, _name in list(self._기다림.values()):
            if not fut.done():
                fut.set_exception(끊김())
        self._기다림.clear()
        if self.끊기면:
            self.끊기면()

    def 듣기(self, session, fn):
        self._듣는이[session or ""] = fn

    def 안듣기(self, session):
        self._듣는이.pop(session or "", None)

    async def 부름(self, method, params=None, session=None, timeout=20):
        if not self.살아있음:
            raise 끊김()
        i = next(self._n)
        fut = self.loop.create_future()
        self._기다림[i] = (fut, method)
        msg = {"id": i, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self._q.put(json.dumps(msg, ensure_ascii=False).encode("utf-8") + b"\0")
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            self._기다림.pop(i, None)

    def 닫기(self):
        """관을 닫는다 — 크롬은 조작 관이 닫히면 스스로 꺼진다. 안 꺼지면 우리가 띄운 그 프로세스만 끝냄."""
        self._q.put(None)
        for f in (self._w, self._r):
            with contextlib.suppress(OSError, ValueError):
                f.close()
        proc = self.proc

        def 기다림():
            try:
                proc.wait(timeout=5)
            except (subprocess.TimeoutExpired, OSError):
                with contextlib.suppress(OSError):
                    proc.terminate()

        threading.Thread(target=기다림, daemon=True).start()
        self._루프로(self._끊어짐)


async def _진짜풀이(host, port):
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [i[4][0] for i in infos]


def _안쪽ip(ip):
    try:
        return 웹도구._bad_ip(str(ip).strip("[]").split("%")[0])
    except ValueError:
        return True


class 크롬:
    """띄운 크롬 하나. 탭을 만들고, 탭마다 문지기를 세운다."""

    def __init__(self, 띄우기, 이름="", log=print, 주소풀이=None, 쉬면끔=쉬면끔_초):
        self.띄우기, self.이름, self.log = 띄우기, 이름, log
        self._풀이 = 주소풀이 or _진짜풀이
        self._풀이기억 = {}
        self.쉬면끔 = 쉬면끔
        self.t = None
        self.판 = ""
        self.탭들 = set()
        self._잠 = None
        self._동시 = None
        self._쓴때 = time.time()
        self._지킴이 = None

    @property
    def 살아있음(self):
        return bool(self.t and self.t.살아있음)

    async def 켜기(self):
        if self._잠 is None:
            self._잠, self._동시 = asyncio.Lock(), asyncio.Semaphore(동시탭)
        async with self._잠:
            if self.살아있음:
                return
            self.탭들.clear()
            proc, w, r = await asyncio.to_thread(self.띄우기)
            t = self.t = 통로(proc, w, r, asyncio.get_running_loop(), self.log)
            try:
                v = await t.부름("Browser.getVersion", timeout=40)
                t.듣기("", self._일)
                with contextlib.suppress(오류):
                    await t.부름("Browser.setDownloadBehavior", {"behavior": "deny"})
                await t.부름("Target.setDiscoverTargets", {"discover": True})
            except BaseException:
                t.닫기()
                raise
            self.판 = str(v.get("product") or "")[:60]
            self._쓴때 = time.time()
            if self.쉬면끔 and (self._지킴이 is None or self._지킴이.done()):
                self._지킴이 = asyncio.get_running_loop().create_task(self._쉬면끄기())

    async def _쉬면끄기(self):
        while self.살아있음:
            await asyncio.sleep(min(30, max(1, self.쉬면끔 / 4)))
            if self.살아있음 and not self.탭들 and time.time() - self._쓴때 > self.쉬면끔:
                await self.끄기()
                return

    async def 끄기(self):
        t, self.t = self.t, None
        if t is None:
            return
        for tab in list(self.탭들):
            tab.닫힘 = True
        self.탭들.clear()
        if t.살아있음:
            with contextlib.suppress(오류, 끊김, asyncio.TimeoutError):
                await t.부름("Browser.close", timeout=3)
        t.닫기()

    def _일(self, method, p, _session):
        if method == "Target.targetCreated":
            info = p.get("targetInfo") or {}
            opener = info.get("openerId")
            if info.get("type") == "page" and opener:
                for tab in list(self.탭들):
                    if tab.target == opener:          # 우리 탭이 연 새 창 → 받지 않음
                        tab.새창 += 1
                        tab._일거리(self._조용히("Target.closeTarget", {"targetId": info.get("targetId")}))
        elif method in ("Target.targetDestroyed", "Target.targetCrashed"):
            for tab in list(self.탭들):
                if tab.target == p.get("targetId"):
                    tab._사라짐()

    async def _조용히(self, method, params=None, session=None):
        with contextlib.suppress(오류, 끊김, asyncio.TimeoutError):
            await self.t.부름(method, params, session, timeout=8)

    async def 문지기(self, url):
        """이 주소로 요청을 보내도 되는가 → None(됨) 또는 사용자에게 보여 줄 까닭."""
        try:
            p = urllib.parse.urlsplit(str(url or ""))
            s, host, port = p.scheme.lower(), (p.hostname or "").rstrip(".").lower(), p.port
        except ValueError:
            return "주소가 올바르지 않아요."
        if s in ("data", "blob", "about"):
            return None
        if s not in ("http", "https", "ws", "wss") or not host:
            return "http 나 https 주소만 열 수 있어요."
        if p.username or p.password:
            return "주소에 아이디·비밀번호가 들어 있어 열지 않아요."
        now = time.time()
        c = self._풀이기억.get(host)
        if c and now - c[0] < 30:
            return c[1]
        try:
            ips = list(await self._풀이(host, port or (443 if s in ("https", "wss") else 80)))
        except (OSError, ValueError):
            ips = []
        why = "그 주소를 찾지 못했어요." if not ips else (안쪽말 if any(_안쪽ip(i) for i in ips) else None)
        if len(self._풀이기억) > 500:
            self._풀이기억.clear()
        self._풀이기억[host] = (now, why)
        return why

    async def 새탭(self, 따로=True, ua=None, 크기=None):
        """탭 하나. 따로=True 면 로그인 정보가 없는 새 방에서 열고, 닫을 때 방째로 버린다."""
        await self.켜기()
        t, ctx = self.t, None
        if 따로:
            ctx = (await t.부름("Target.createBrowserContext", {"disposeOnDetach": True})).get("browserContextId")
        a = {"url": "about:blank"}
        if ctx:
            a["browserContextId"] = ctx
        tid = (await t.부름("Target.createTarget", a))["targetId"]
        tab = 탭(self, tid, "", ctx)
        self.탭들.add(tab)
        try:
            tab.s = (await t.부름("Target.attachToTarget", {"targetId": tid, "flatten": True}))["sessionId"]
            await tab._준비(ua, 크기)
        except BaseException:
            await tab.닫기()
            raise
        return tab

    async def 받기(self, url, ua=None, 최대=2_000_000, 제한=10):
        """주소 하나를 크롬으로 열어, 다 그려진 뒤의 글 → {"형식", "원문", "주소", "상태"} 또는 {"오류"}"""
        try:
            await self.켜기()
            async with self._동시:
                tab = await self.새탭(따로=True, ua=ua)
                try:
                    r = await tab.가기(url, 제한)
                    if r.get("오류"):
                        return r
                    st = int(tab.문서.get("상태") or 0)
                    if st in (403, 429):
                        return {"오류": f"{막힘말}(응답 {st}).", "상태": st, "막힘": True}
                    if st >= 400:
                        return {"오류": f"응답 {st}", "상태": st}
                    v = await tab.값("JSON.stringify([document.contentType || '', location.href, "
                                    "(document.documentElement ? document.documentElement.outerHTML : '').slice(0, " + str(int(최대)) + ")])")
                    ctype, cur, src = json.loads(v or '["", "", ""]')
                    why = tab.걸림 or await self.문지기(cur)
                    if why:
                        return {"오류": why}
                    return {"형식": str(ctype).lower(), "원문": src, "주소": cur, "상태": st}
                finally:
                    await tab.닫기()
                    self._쓴때 = time.time()
        except (오류, 끊김, asyncio.TimeoutError, OSError, ValueError) as ex:
            return {"오류": f"크롬으로 페이지를 열지 못했어요({type(ex).__name__})."}


class 탭:
    def __init__(self, 크롬_, target, session, ctx):
        self.크롬, self.target, self.s, self.ctx = 크롬_, target, session, ctx
        self.막힌 = []            # 막은 요청의 까닭(주소는 적지 않음)
        self.걸림 = ""            # 이 탭을 멈춘 까닭(안쪽에 실제로 붙었거나, 웹소켓이 안쪽으로 감)
        self.새창 = 0             # 받지 않은 새 창 수
        self.문서 = {}
        self.문서막힘 = ""
        self.틀 = ""
        self.주소 = ""
        self.닫힘 = False
        self.알림 = None          # 바깥이 듣는 함수(method, params) — 로그인 창이 화면 그림을 받는 데 씀
        self.창허락 = 0           # 사이트가 띄우는 '정말 할까요?' 창에 '예'라고 답할 횟수. 평소 0(늘 '아니요') — 사용자가 확인 카드에서 허락한 누르기 한 번에만 1
        self.창글 = []            # 사이트가 띄운 창의 글(가장 최근 5개) — 무슨 창에 어떻게 답했는지 사용자에게 말해 주려고
        self._다실림 = asyncio.Event()
        self._가는중 = set()
        self._조용한때 = time.time()
        self._자식 = set()
        self._일들 = set()

    async def 부름(self, method, params=None, timeout=20, session=None):
        if self.닫힘 or not self.크롬.t:
            raise 끊김()
        return await self.크롬.t.부름(method, params, session or self.s, timeout)

    def _일거리(self, coro):
        task = asyncio.get_running_loop().create_task(coro)
        self._일들.add(task)
        task.add_done_callback(self._일들.discard)

    async def _준비(self, ua, 크기):
        self.크롬.t.듣기(self.s, self._일)
        await self.부름("Page.enable")
        await self.부름("Network.enable")
        await self.부름("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
        await self.부름("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True})
        if ua:
            await self.부름("Emulation.setUserAgentOverride", {"userAgent": ua})
        if 크기:
            await self.크기(*크기)
        self.틀 = str((((await self.부름("Page.getFrameTree")).get("frameTree") or {}).get("frame") or {}).get("id") or "")

    async def 크기(self, w, h):
        await self.부름("Emulation.setDeviceMetricsOverride", {"width": int(w), "height": int(h), "deviceScaleFactor": 1, "mobile": False})

    def _일(self, method, p, session):
        if self.닫힘:
            return
        if method == "Fetch.requestPaused":
            self._일거리(self._문(session, p))
        elif method == "Network.requestWillBeSent":
            self._가는중.add(p.get("requestId"))
            self._조용한때 = time.time()
        elif method in ("Network.loadingFinished", "Network.loadingFailed"):
            self._가는중.discard(p.get("requestId"))
            self._조용한때 = time.time()
        elif method == "Network.responseReceived":
            r = p.get("response") or {}
            ip = str(r.get("remoteIPAddress") or "")
            if ip and _안쪽ip(ip):
                self._멈춤(안쪽말)
            if session == self.s and p.get("type") == "Document" and p.get("frameId") == self.틀:
                self.문서 = {"상태": int(r.get("status") or 0), "형식": str(r.get("mimeType") or "").lower()}
        elif method == "Network.webSocketCreated":
            self._일거리(self._소켓(str(p.get("url") or "")))
        elif method == "Page.loadEventFired":
            if session == self.s:
                self._다실림.set()
        elif method == "Page.frameNavigated":
            f = p.get("frame") or {}
            if session == self.s and not f.get("parentId"):
                self.주소 = str(f.get("url") or "")
        elif method == "Page.javascriptDialogOpening":
            yes = self.창허락 > 0 and p.get("type") in ("confirm", "alert")
            if yes:
                self.창허락 -= 1
            self.창글 = (self.창글 + [("예" if yes else "아니요", str(p.get("message") or "")[:200])])[-5:]
            self._일거리(self.크롬._조용히("Page.handleJavaScriptDialog", {"accept": yes}, session))
        elif method == "Target.attachedToTarget":
            self._일거리(self._자식붙음(p))
        elif method == "Target.detachedFromTarget":
            cs = p.get("sessionId")
            self._자식.discard(cs)
            if self.크롬.t:
                self.크롬.t.안듣기(cs)
        if self.알림:
            self.알림(method, p, session)

    async def _문(self, session, p):
        why = await self.크롬.문지기(str((p.get("request") or {}).get("url") or ""))
        if why:
            if len(self.막힌) < 50:
                self.막힌.append(why)
            if session == self.s and p.get("resourceType") == "Document" and p.get("frameId") == self.틀:
                self.문서막힘 = why
        with contextlib.suppress(오류, 끊김, asyncio.TimeoutError):
            if why:
                await self.부름("Fetch.failRequest", {"requestId": p.get("requestId"), "errorReason": "AddressUnreachable"}, session=session)
            else:
                await self.부름("Fetch.continueRequest", {"requestId": p.get("requestId")}, session=session)

    async def _소켓(self, url):
        """웹소켓은 요청을 멈춰 세울 수 없다. 크롬이 못 푸는 글자(이 PC·사설 주소 글자)면 어차피 안 이어지니 적어만 두고,
        이름은 바깥인데 풀어 보니 안쪽인 것이면 이 탭을 멈춘다."""
        why = await self.크롬.문지기(url)
        if not why:
            return
        if len(self.막힌) < 50:
            self.막힌.append(why)
        try:
            host = (urllib.parse.urlsplit(url).hostname or "").rstrip(".").lower()
        except ValueError:
            host = ""
        if not any(fnmatch.fnmatchcase(h, pat) for pat in 못푸는글자 for h in (host, "[" + host + "]")):
            self._멈춤(why)

    def _멈춤(self, why):
        if self.걸림:
            return
        self.걸림 = why
        self._다실림.set()

        async def 세움():
            await self.크롬._조용히("Page.stopLoading", None, self.s)
            await self.크롬._조용히("Page.navigate", {"url": "about:blank"}, self.s)

        self._일거리(세움())

    async def _자식붙음(self, p):
        """이 탭에 딸린 것(다른 사이트 틀·일꾼)도 같은 문지기를 거치게 한 뒤에 돌게 한다."""
        cs = p.get("sessionId")
        if not cs or not self.크롬.t:
            return
        self._자식.add(cs)
        self.크롬.t.듣기(cs, self._일)
        for method, params in (("Network.enable", None), ("Fetch.enable", {"patterns": [{"urlPattern": "*"}]}),
                               ("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True})):
            await self.크롬._조용히(method, params, cs)
        await self.크롬._조용히("Runtime.runIfWaitingForDebugger", None, cs)

    def _사라짐(self):
        self.닫힘 = True
        self._다실림.set()
        self.크롬.탭들.discard(self)
        if self.알림:
            self.알림("닫힘", {}, self.s)

    async def 가기(self, url, 제한=10):
        """주소로 감 → {"ok": True} 또는 {"오류"}. 다 실리지 않아도 제한 시간이 지나면 그때까지 그려진 것으로 넘어간다."""
        self._다실림.clear()
        self.문서, self.문서막힘 = {}, ""
        try:
            r = await self.부름("Page.navigate", {"url": url}, timeout=제한 + 5)
        except asyncio.TimeoutError:
            return {"오류": "페이지가 제때 열리지 않았어요."}
        if self.문서막힘 or self.걸림:
            return {"오류": self.문서막힘 or self.걸림}
        if r.get("errorText"):
            return {"오류": "페이지를 열지 못했어요(" + str(r["errorText"]).replace("net::", "")[:40] + ")."}
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(self._다실림.wait(), 제한)
        end = time.time() + 2.5
        while time.time() < end and not self.걸림 and (self._가는중 or time.time() - self._조용한때 < 0.4):
            await asyncio.sleep(0.05)
        if self.문서막힘 or self.걸림:
            return {"오류": self.문서막힘 or self.걸림}
        return {"ok": True}

    async def 쿠키보기(self, urls):
        """그 주소들에 보내질 쿠키의 이름 → {이름: 크롬을 끄면 사라지는가}. 값은 읽어 두지 않는다(이름과 남는지만 본다)."""
        r = await self.부름("Network.getCookies", {"urls": list(urls)})
        now, out = time.time(), {}
        for c in r.get("cookies") or []:
            if not c.get("value"):
                continue
            sess = bool(c.get("session")) or float(c.get("expires") or -1) < 0
            if not sess and float(c.get("expires") or 0) < now:
                continue
            out[str(c.get("name"))] = sess
        return out

    async def 쿠키지우기(self, urls):
        """그 주소들에 보내질 쿠키를 이 크롬에서 지운다 → 지운 수"""
        r = await self.부름("Network.getCookies", {"urls": list(urls)})
        n = 0
        for c in r.get("cookies") or []:
            await self.부름("Network.deleteCookies", {"name": c.get("name"), "domain": c.get("domain"), "path": c.get("path") or "/"})
            n += 1
        return n

    async def 값(self, expr, timeout=15):
        r = await self.부름("Runtime.evaluate", {"expression": expr, "returnByValue": True}, timeout=timeout)
        return (r.get("result") or {}).get("value")

    async def 닫기(self):
        if self.닫힘 and self not in self.크롬.탭들:
            return
        self.닫힘 = True
        self.크롬.탭들.discard(self)
        t = self.크롬.t
        for task in list(self._일들):
            task.cancel()
        if not t or not t.살아있음:
            return
        for s in (self.s, *self._자식):
            t.안듣기(s)
        await self.크롬._조용히("Target.closeTarget", {"targetId": self.target})
        if self.ctx:
            await self.크롬._조용히("Target.disposeBrowserContext", {"browserContextId": self.ctx})


class 받는이:
    """웹도구의 '받는 길'에 거는 것 — 검색·읽기가 페이지를 이 크롬으로 받는다. 돌려주는 꼴은 이 PC 가 직접 받을 때와 같다."""

    def __init__(self, 크롬_):
        self.크롬 = 크롬_

    async def 글받기(self, cfg, url, ua, raw, max_bytes):
        r = await self.크롬.받기(url, ua=ua, 최대=max_bytes, 제한=float(cfg.get("제한시간_초", 10)))
        if r.get("오류"):
            return {"오류": r["오류"]}
        if raw:
            return {"원문": r["원문"], "주소": r["주소"]}
        title, text = 웹도구.html_to_text(r["원문"])
        return {"제목": title, "본문": text, "주소": r["주소"]}

    async def 받기(self, cfg, cur, max_bytes):
        r = await self.크롬.받기(cur, 최대=max_bytes, 제한=float(cfg.get("제한시간_초", 10)))
        if r.get("오류"):
            st = r.get("상태")
            return "", {"오류": f"페이지를 열지 못했어요(응답 {st})." if st and not r.get("막힘") else r["오류"]}, cur
        ctype = r["형식"]
        if ctype and not any(k in ctype for k in ("html", "text", "xml", "json")):
            return "", {"오류": "글로 된 페이지가 아니에요(" + ctype.split(";")[0] + ")."}, r["주소"]
        return ctype or "text/html", r["원문"], r["주소"]


# ---------------------------------------------------------------- 자리별 크롬 하나씩
_크롬들 = {}
_확인 = {}            # 자리 이름 → (됐나, 글, 때) — 실제로 켜서 답을 받아 본 결과만 적는다
_살피는중 = {}


def _띄우는법(이름):
    if 이름 == "전용크롬":
        import 자리

        def go():
            exe = 깔린크롬()
            if not exe:
                raise OSError("크롬 없음")
            prof = 자리.안("크롬프로필")
            return 띄우기_윈도우(exe, prof) if os.name == "nt" else 띄우기_유닉스(exe, prof)
        return go
    if 이름 == "우분투크롬":
        import 작업PC
        return lambda: 띄우기_표준입출력(우분투_명령(작업PC.이름, 작업PC.사용자))
    raise KeyError(이름)


def 하나(이름, log=print):
    if 이름 not in _크롬들:
        _크롬들[이름] = 크롬(_띄우는법(이름), 이름=이름, log=log)
    return _크롬들[이름]


def 확인(이름):
    """→ (True/False/None, 글). None = 아직 켜 보지 않음. 한 번 못 켰어도 1분 뒤에는 다시 켜 보게 None 으로 돌아간다."""
    c = _확인.get(이름)
    if not c or (not c[0] and time.time() - c[2] > 60):
        return None, ""
    return c[0], c[1]


async def 살피기(이름):
    """그 자리의 크롬을 실제로 켜서 답을 받아 본다 → (됐나, 글)"""
    try:
        c = 하나(이름)
        await c.켜기()
        _확인[이름] = (True, c.판, time.time())
    except Exception as ex:  # noqa: BLE001
        _확인[이름] = (False, f"크롬을 켜지 못했어요({type(ex).__name__}).", time.time())
    return _확인[이름][:2]


def 살피기_시작(이름):
    """도는 루프가 있으면 뒤에서 한 번 켜 본다(이미 하는 중이면 그대로 둠)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return False
    old = _살피는중.get(이름)
    if old is None or old.done():
        _살피는중[이름] = loop.create_task(살피기(이름))
    return True


async def 모두끄기():
    for c in list(_크롬들.values()):
        with contextlib.suppress(Exception):
            await c.끄기()
