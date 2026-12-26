"""붙는 다리 — 이 PC 의 구름을 '다른 PC(대표 PC)의 구름'에 붙여 쓰는 쪽.

· 대표 PC 의 문(기기 관문)은 스스로 만든 인증서를 써서 브라우저가 바로 열지 못한다. 그래서 이 PC 의 구름이 127.0.0.1 에서만 듣는 작은 다리를 놓고,
  다리가 '처음 붙일 때 받은 지문과 같은 인증서'일 때만 대표 PC 로 넘긴다. 지문이 다르면 아무것도 보내지 않고 까닭을 보여 준다.
· 기기 열쇠는 이 PC 의 윈도우 보호 저장소로 잠가 둔다(잠그지 못하면 붙이지 않는다). 브라우저 쪽으로는 열쇠가 나가지 않는다.
· 이 PC 의 다른 프로그램·다른 웹 페이지가 다리로 대표 PC 에 말을 걸지 못하게: 화면은 구름이 직접 연 브라우저 창에서만 열린다 —
  한 번 쓰는 표(60초)를 구름이 브라우저에 직접 넘기고(다른 프로그램에게 답으로 주지 않음), 그 창만 쿠키를 받는다. 쿠키 없는 요청·다른 원점에서 온 요청은 막는다.
· 갈 수 있는 곳은 연결 글에 적힌 집 안 주소·테일스케일 주소뿐이다. 이 파일에는 바깥 주소가 하나도 없다.
"""
import asyncio
import contextlib
import hashlib
import html
import json
import os
import secrets
import socket
import ssl
import time
from urllib.parse import parse_qs, urlsplit

import 기기관문

쿠키이름 = "gureum_bridge"
표수명 = 60.0
창수명 = 12 * 3600.0
몸글한도 = 105 * 1024 * 1024
까닭말 = {
    "꺼짐": "대표 PC 에 닿지 못했어요. 대표 PC 와 그 구름이 켜져 있는지, 두 PC 가 같은 공유기(또는 같은 테일스케일)에 있는지 확인해 주세요. 켜지면 저절로 이어져요.",
    "지문다름": "대표 PC 의 인증서가 처음 붙였을 때와 달라서 열지 않았어요. 다른 기기가 대표 PC 인 척하고 있거나, 대표 PC 의 구름을 새로 깔았을 수 있어요. "
            "대표 PC 에서 연결 글을 새로 받아 다시 붙여 주세요.",
    "끊김": "대표 PC 에서 이 PC 를 끊었어요. 다시 쓰려면 대표 PC 에서 연결 글을 새로 받아 붙여 주세요.",
    "표없음": "이 화면은 이 PC 의 구름 설정에서 [대표 PC 화면 열기]를 눌러야 열려요.",
}
_안넘김 = {b"host", b"cookie", b"origin", b"referer", b"connection", b"content-length", b"accept-encoding", b"x-gureum-device", b"x-gureum-token", b"x-sync-device",
        b"sec-fetch-site", b"sec-fetch-mode", b"sec-fetch-dest", b"sec-fetch-user", b"forwarded", b"x-forwarded-for", b"x-forwarded-host", b"x-forwarded-proto",
        b"upgrade", b"te", b"keep-alive", b"proxy-authorization"}
_안돌려줌 = {b"connection", b"transfer-encoding", b"keep-alive", b"set-cookie", b"server", b"date", b"content-encoding"}


class 못닿음(Exception):
    def __init__(self, 까닭):
        super().__init__(까닭)
        self.까닭 = 까닭


def 브라우저열기(url):
    """표가 든 주소를 이 PC 의 기본 브라우저에 직접 넘긴다(HTTP 답으로 돌려주지 않는다)."""
    if os.environ.get("GUREUM_NO_OPEN"):        # 브라우저를 열지 않게 켠 경우(개발용) — 화면도 열리지 않는다
        return
    import webbrowser
    webbrowser.open(url)


def _주소괜찮나(ip):
    return 기기관문.집안주소인가(ip) or 기기관문.테일주소인가(ip)


def 링크풀기(link, 주소허용=None):
    """대표 PC 가 준 연결 글 → {"주소들","포트","코드","지문","PC"}. 꼴이 다르거나 집 안·테일스케일 주소가 아니면 ValueError(사람에게 보일 말)."""
    ok = 주소허용 or _주소괜찮나
    sp = urlsplit(str(link or "").strip())
    q = parse_qs(sp.query)
    one = lambda k: (q.get(k) or [""])[0].strip()          # noqa: E731
    if sp.scheme != "gureum" or sp.netloc != "pair" or one("v") != "2":
        raise ValueError("연결 글이 아니에요. 대표 PC 의 구름 설정 → 폰·다른 기기 연결 → [QR 띄우기] → [연결 글 복사]로 받은 글을 그대로 붙여 주세요.")
    hosts = [h.strip() for h in one("h").split(",") if h.strip()][:6]
    port, code, fp = one("p"), "".join(ch for ch in one("c") if ch.isdigit()), one("f").lower()
    if not hosts or not all(ok(h) for h in hosts):
        raise ValueError("연결 글의 주소가 집 안 주소가 아니에요. 대표 PC 에서 연결 글을 다시 복사해 주세요.")
    if not port.isdigit() or not 1024 <= int(port) <= 65535 or len(code) != 8 or len(fp) != 64 or any(ch not in "0123456789abcdef" for ch in fp):
        raise ValueError("연결 글이 잘렸거나 바뀌었어요. 대표 PC 에서 다시 복사해 주세요.")
    return {"주소들": hosts, "포트": int(port), "코드": code, "지문": fp, "PC": 기기관문.이름다듬기(one("n"), "대표 PC")}


async def 인증서받기(host, port, fp):
    """그 주소의 인증서를 받아 지문이 같을 때만 PEM 으로 돌려준다. 이때 보내는 것은 없다(TLS 인사뿐)."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    try:
        _r, w = await asyncio.wait_for(asyncio.open_connection(host, port, ssl=ctx), 4)
    except (OSError, asyncio.TimeoutError, ssl.SSLError):
        raise 못닿음("꺼짐") from None
    try:
        der = w.get_extra_info("ssl_object").getpeercert(True)
    finally:
        w.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(w.wait_closed(), 2)
    if not der or hashlib.sha256(der).hexdigest() != fp:
        raise 못닿음("지문다름")
    return ssl.DER_cert_to_PEM_cert(der)


def 고정문맥(pem):
    """그 인증서 하나만 믿는 TLS 설정. 대표 PC 가 다른 인증서를 내밀면 요청을 보내기 전에 끊긴다."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_REQUIRED
    ctx.verify_flags |= getattr(ssl, "VERIFY_X509_PARTIAL_CHAIN", 0)
    ctx.load_verify_locations(cadata=pem)
    return ctx


def _지문오류(e):
    while e is not None:
        if isinstance(e, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(e):
            return True
        e = e.__cause__ or e.__context__
    return False


def _쪽(제목, 말, PC="", 다시=False, status=503):
    retry = ("<p class=s id=s>다시 이어 보는 중…</p><script>setInterval(async()=>{try{const r=await fetch('/gate/hello',{cache:'no-store'});"
             "if(r.ok)location.replace('/');else{const d=await r.json();if(d&&d.까닭&&d.까닭!=='꺼짐')location.reload();}}catch(_){}} ,4000);</script>") if 다시 else ""
    body = ("<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>구름 — 대표 PC</title>"
            "<style>body{font-family:system-ui,'Malgun Gothic',sans-serif;background:#f5f6fa;color:#222;margin:0;display:grid;place-items:center;min-height:100vh}"
            "div{max-width:440px;margin:24px;padding:24px;background:#fff;border-radius:16px;box-shadow:0 4px 18px rgba(0,0,0,.08);line-height:1.6}"
            "h1{font-size:19px;margin:0 0 6px}small{color:#667}.s{color:#667;font-size:13px}</style>"
            f"<div><small>{html.escape(PC + ' 의 구름(대표 PC)' if PC else '대표 PC 의 구름')}</small><h1>{html.escape(제목)}</h1><p>{html.escape(말)}</p>{retry}</div></html>").encode("utf-8")
    return status, [(b"content-type", b"text/html; charset=utf-8"), (b"content-length", str(len(body)).encode()), (b"cache-control", b"no-store")], body


class 다리:
    def __init__(self, folder, 기본포트, *, 이PC이름="", 열기=None, 잠금=None, 주소허용=None, log=None, now=time.time):
        self.folder, self.기본포트, self.now = folder, int(기본포트), now
        self.이PC이름 = 기기관문.이름다듬기(이PC이름 or socket.gethostname(), "다른 PC")
        self.열기, self.잠금, self.주소허용 = 열기, 잠금 or 기기관문._잠금, 주소허용 or _주소괜찮나
        self.log = log or (lambda *a, **k: None)
        self.path, self.keypath = os.path.join(folder, "연결.json"), os.path.join(folder, "열쇠.잠금")
        self.연결, self.token, self.client = None, "", None
        self.server, self.task, self.port = None, None, 0
        self.표, self.창 = {}, {}
        self.best, self.down = "", (0.0, "")
        self.짝 = {"상태": "없음", "말": "", "PC": ""}
        self._wait = None
        self._읽기()

    # ---- 저장(연결 정보는 글로, 열쇠는 잠가서만)
    def _읽기(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                c = json.load(f)
            with open(self.keypath, "rb") as f:
                tok = self.잠금(f.read(), False)
        except (OSError, ValueError):
            return
        if isinstance(c, dict) and tok and c.get("지문") and c.get("인증서") and c.get("기기"):
            self.연결, self.token = c, tok.decode("ascii", "ignore")

    def _쓰기(self, c, token):
        blob = self.잠금(token.encode("ascii"), True)
        if not blob or self.잠금(blob, False) != token.encode("ascii"):
            return False
        os.makedirs(self.folder, exist_ok=True)
        with open(self.keypath, "wb") as f:
            f.write(blob)
        self._연결쓰기(c)
        self.연결, self.token = c, token
        return True

    def _연결쓰기(self, c):
        tmp = self.path + ".새"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def _손(self):
        import httpx
        if self.client is None:
            self.client = httpx.AsyncClient(verify=고정문맥(self.연결["인증서"]), trust_env=False, follow_redirects=False,
                                            timeout=httpx.Timeout(120.0, connect=3.0, pool=10.0))
        return self.client

    async def _손놓기(self):
        c, self.client = self.client, None
        if c is not None:
            with contextlib.suppress(Exception):
                await c.aclose()

    # ---- 대표 PC 로 보내기(지문이 같은 인증서일 때만 나간다)
    async def _보내(self, method, target, head, body):
        import httpx
        if self.연결 is None:
            raise 못닿음("끊김")
        if self.down[0] > self.now():
            raise 못닿음(self.down[1])
        c, mism = self.연결, False
        hosts = ([self.best] if self.best in c["주소들"] else []) + [h for h in c["주소들"] if h != self.best]
        for h in hosts:
            try:
                req = self._손().build_request(method, f"https://{h}:{c['포트']}{target}", headers=head, content=body)
                resp = await self._손().send(req, stream=True)
                self.best = h
                return resp
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:
                mism = mism or _지문오류(e)           # 인증서가 다른 주소는 건너뛰고 다음 주소로
            except httpx.TransportError as e:
                if _지문오류(e):
                    mism = True
                    continue
                raise 못닿음("꺼짐") from None
        why = "지문다름" if mism else "꺼짐"
        self.down = (self.now() + 2.0, why)
        raise 못닿음(why)

    def _내머리(self):
        return [("x-gureum-device", self.연결["기기"]), ("x-gureum-token", self.token), ("accept-encoding", "identity")]

    async def 인사(self):
        """대표 PC 에 닿는지 보고, 대표 PC 의 주소가 바뀌었으면 배운다 → {"ok", "까닭", ...}"""
        try:
            r = await self._보내("GET", "/gate/hello", self._내머리(), None)
        except 못닿음 as e:
            return {"ok": False, "까닭": e.까닭, "오류": 까닭말[e.까닭], "대표PC꺼짐": True, "PC": (self.연결 or {}).get("PC", "")}
        try:
            raw = await r.aread()
        finally:
            await r.aclose()
        if r.status_code == 401:
            return {"ok": False, "까닭": "끊김", "오류": 까닭말["끊김"], "PC": self.연결.get("PC", "")}
        try:
            d = json.loads(raw.decode("utf-8"))
        except ValueError:
            d = {}
        if r.status_code != 200 or not d.get("ok"):
            return {"ok": False, "까닭": "꺼짐", "오류": str(d.get("오류") or 까닭말["꺼짐"]), "PC": self.연결.get("PC", "")}
        hosts = [h for h in (d.get("주소들") or []) if isinstance(h, str) and self.주소허용(h)][:6]
        port = d.get("포트")
        if hosts and isinstance(port, int) and 1024 <= port <= 65535 and d.get("지문") == self.연결["지문"] and (hosts != self.연결["주소들"] or port != self.연결["포트"]):
            self.연결.update(주소들=hosts, 포트=port)
            with contextlib.suppress(OSError):
                self._연결쓰기(self.연결)
            self.log("붙는 다리: 대표 PC 의 주소가 바뀌어 새로 배움")
        return {"ok": True, "PC": self.연결.get("PC", ""), "이름": d.get("이름", ""), "권한": d.get("권한", "")}

    # ---- 붙이기(짝짓기)
    async def 짝짓기(self, link):
        import httpx
        try:
            p = 링크풀기(link, self.주소허용)
        except ValueError as e:
            return {"ok": False, "오류": str(e)}
        if self._wait is not None and not self._wait.done():
            self._wait.cancel()
        pem, host, why = "", "", "꺼짐"
        for h in p["주소들"]:
            try:
                pem, host = await 인증서받기(h, p["포트"], p["지문"]), h
                break
            except 못닿음 as e:
                why = "지문다름" if e.까닭 == "지문다름" else why
        if not pem:
            말 = ("그 주소의 PC 가 연결 글의 지문과 다른 인증서를 내밀어서 멈췄어요(아무것도 보내지 않았어요). 대표 PC 에서 연결 글을 다시 복사해 주세요." if why == "지문다름"
                 else "대표 PC 에 닿지 못했어요. 대표 PC 의 '폰·다른 기기 연결'이 켜져 있는지, 두 PC 가 같은 공유기에 있는지, 대표 PC 의 방화벽을 확인해 주세요.")
            self.짝 = {"상태": "실패", "말": 말, "PC": p["PC"]}
            return {"ok": False, "오류": 말, "까닭": why}
        cl = httpx.AsyncClient(verify=고정문맥(pem), trust_env=False, timeout=httpx.Timeout(40.0, connect=4.0))
        try:
            r = await cl.post(f"https://{host}:{p['포트']}/gate/pair", json={"code": p["코드"], "name": self.이PC이름, "kind": "PC"})
            d = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        except (httpx.HTTPError, ValueError):
            await cl.aclose()
            self.짝 = {"상태": "실패", "말": 까닭말["꺼짐"], "PC": p["PC"]}
            return {"ok": False, "오류": 까닭말["꺼짐"]}
        if r.status_code != 200 or not d.get("ok"):
            await cl.aclose()
            말 = str(d.get("오류") or "대표 PC 가 받아 주지 않았어요.")
            self.짝 = {"상태": "실패", "말": 말, "PC": p["PC"]}
            return {"ok": False, "오류": 말}
        self.짝 = {"상태": "기다림", "말": f"'{p['PC']}' 화면에 뜬 카드에서 [붙이기]를 눌러 주세요.", "PC": p["PC"]}
        self._wait = asyncio.get_running_loop().create_task(self._기다리기(cl, host, p, pem, d.get("대기"), float(d.get("초") or 600)))
        return {"ok": True, **self.짝}

    async def _기다리기(self, cl, host, p, pem, 대기, 초):
        import httpx
        end, got = time.time() + 초 + 30, None
        try:
            while time.time() < end:
                try:
                    r = await cl.post(f"https://{host}:{p['포트']}/gate/pair/wait", json={"대기": 대기})
                    got = r.json()
                except (httpx.HTTPError, ValueError):
                    await asyncio.sleep(2)
                    continue
                if got.get("상태") != "기다림":
                    break
            st = (got or {}).get("상태")
            if st != "붙음":
                self.짝 = {"상태": "거절" if st == "거절" else "실패", "PC": p["PC"],
                          "말": "대표 PC 에서 붙이지 않았어요." if st == "거절" else "시간이 지났어요. 대표 PC 에서 연결 글을 다시 받아 주세요."}
                return
            hosts = [h for h in (got.get("주소들") or []) if isinstance(h, str) and self.주소허용(h)][:6] or p["주소들"]
            c = {"PC": 기기관문.이름다듬기(got.get("PC") or p["PC"], "대표 PC"), "주소들": hosts, "포트": p["포트"], "지문": p["지문"], "인증서": pem,
                 "기기": str(got.get("기기") or ""), "붙인때": time.strftime("%Y-%m-%d %H:%M")}
            await self._손놓기()
            if not self._쓰기(c, str(got.get("열쇠") or "")):
                self.짝 = {"상태": "실패", "PC": p["PC"], "말": "이 PC 에서 열쇠를 안전하게 잠글 수 없어서 붙이지 않았어요. 대표 PC 의 기기 목록에서 이 PC 를 끊어 주세요."}
                return
            self.best, self.down = host, (0.0, "")
            await self.시작()
            self.짝 = {"상태": "붙음", "말": f"'{c['PC']}' 의 구름에 붙었어요.", "PC": c["PC"]}
            self.log("붙는 다리: 대표 PC 에 붙음")
        finally:
            with contextlib.suppress(Exception):
                await cl.aclose()

    async def 잊기(self):
        if self._wait is not None and not self._wait.done():
            self._wait.cancel()
        await self.끄기()
        for f in (self.path, self.keypath):
            with contextlib.suppress(OSError):
                os.remove(f)
        self.연결, self.token, self.표, self.창, self.best = None, "", {}, {}, ""
        self.짝 = {"상태": "없음", "말": "", "PC": ""}
        return {"ok": True}

    def 상태(self):
        c = self.연결
        return {"붙음": c is not None, "PC": (c or {}).get("PC", self.짝.get("PC", "")), "붙인때": (c or {}).get("붙인때", ""), "짝": dict(self.짝), "듣는중": self.server is not None, "이PC": self.이PC이름}

    # ---- 듣기(이 PC 의 127.0.0.1 에서만)
    async def 시작(self):
        if self.연결 is None or self.server is not None:
            return
        import uvicorn

        sock = None
        for port in range(self.기본포트, self.기본포트 + 10):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                s.bind(("127.0.0.1", port))
                sock, self.port = s, port
                break
            except OSError:
                s.close()
        if sock is None:
            self.log("붙는 다리: 포트를 열지 못함")
            return
        cfg = uvicorn.Config(self, log_level="warning", access_log=False, lifespan="off", server_header=False, proxy_headers=False, timeout_keep_alive=30)
        self.server = 기기관문.조용한서버꼴()(cfg)
        self.task = asyncio.get_running_loop().create_task(self.server.serve(sockets=[sock]))
        self.log(f"붙는 다리 열림: 127.0.0.1 포트 {self.port}")

    async def 끄기(self):
        srv, task = self.server, self.task
        self.server = self.task = None
        if srv is not None:
            srv.should_exit = True
            if task is not None:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(task, 8)
        await self._손놓기()

    async def 화면열기(self):
        """한 번 쓰는 표를 만들어 이 PC 의 브라우저에 직접 넘긴다. 표는 답으로 돌려주지 않는다."""
        if self.연결 is None:
            return {"ok": False, "오류": "아직 붙은 대표 PC 가 없어요."}
        await self.시작()
        if self.server is None:
            return {"ok": False, "오류": "화면을 열 포트를 잡지 못했어요."}
        t, now = secrets.token_urlsafe(24), self.now()
        self.표 = {k: v for k, v in self.표.items() if v > now}
        self.표[t] = now + 표수명
        try:
            (self.열기 or 브라우저열기)(f"http://127.0.0.1:{self.port}/_open?t={t}")
        except Exception:  # noqa: BLE001
            self.표.pop(t, None)
            return {"ok": False, "오류": "브라우저를 열지 못했어요."}
        return {"ok": True}

    def _창맞나(self, scope):
        now = self.now()
        for part in 기기관문._머리(scope, b"cookie").split(";"):
            k, _, v = part.strip().partition("=")
            if k == 쿠키이름 and v in self.창 and self.창[v] > now:
                self.창[v] = now + 창수명
                return True
        return False

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 4403})
            return
        if scope["type"] != "http":
            return
        put = lambda resp: 기기관문._보내기(send, resp)      # noqa: E731
        method, path = scope.get("method") or "GET", scope.get("path") or "/"
        host = 기기관문._머리(scope, b"host").strip().lower()
        if (scope.get("client") or ("", 0))[0] not in ("127.0.0.1", "::1") or host not in (f"127.0.0.1:{self.port}", f"localhost:{self.port}"):
            return await put(기기관문._json(403, {"ok": False, "오류": "허용되지 않은 요청"}))
        nav = method == "GET" and "text/html" in 기기관문._머리(scope, b"accept")
        PC = (self.연결 or {}).get("PC", "")
        if path == "/_open" and method == "GET":
            t, now = (parse_qs((scope.get("query_string") or b"").decode("latin-1")).get("t") or [""])[0], self.now()
            if self.표.pop(t, 0) < now:
                return await put(_쪽("이 주소는 한 번만 쓸 수 있어요", 까닭말["표없음"], PC, status=403))
            s = secrets.token_urlsafe(32)
            self.창 = dict(sorted(((k, v) for k, v in self.창.items() if v > now), key=lambda x: x[1])[-7:])
            self.창[s] = now + 창수명
            return await put((303, [(b"location", b"/"), (b"set-cookie", f"{쿠키이름}={s}; Path=/; HttpOnly; SameSite=Strict".encode()), (b"cache-control", b"no-store"), (b"content-length", b"0")], b""))
        if not self._창맞나(scope):
            self.log(f"붙는 다리 거절(표 없음): {method} {path[:60]}")
            return await put(_쪽("여기서는 열 수 없어요", 까닭말["표없음"], PC, status=403) if nav else 기기관문._json(403, {"ok": False, "오류": 까닭말["표없음"], "까닭": "표없음"}))
        if method not in ("GET", "HEAD"):
            origin, sfs = 기기관문._머리(scope, b"origin").strip().lower(), 기기관문._머리(scope, b"sec-fetch-site").strip().lower()
            if (origin and origin != "http://" + host) or (sfs and sfs not in ("same-origin", "none")):
                return await put(기기관문._json(403, {"ok": False, "오류": "다른 곳에서 온 요청"}))
        if self.연결 is None:
            return await put(_쪽("붙은 대표 PC 가 없어요", 까닭말["끊김"], status=410) if nav else 기기관문._json(410, {"ok": False, "오류": 까닭말["끊김"], "까닭": "끊김"}))
        if path == "/gate/hello" and method == "GET":
            r = await self.인사()
            return await put(기기관문._json(200 if r["ok"] else 502, r))
        body = await 기기관문._몸글(receive, 몸글한도)
        if body is None:
            return await put(기기관문._json(413, {"ok": False, "오류": "너무 커요"}))
        head = [(k.decode("latin-1"), v.decode("latin-1")) for k, v in scope["headers"] if k not in _안넘김] + self._내머리()
        target = (scope.get("raw_path") or path.encode("utf-8")).decode("latin-1").split("?")[0]
        if scope.get("query_string"):
            target += "?" + scope["query_string"].decode("latin-1")
        try:
            resp = await self._보내(method, target, head, body or None)
        except 못닿음 as e:
            제목 = {"꺼짐": "대표 PC 에 닿지 못했어요", "지문다름": "대표 PC 가 맞는지 확인하지 못했어요", "끊김": "대표 PC 에서 끊었어요"}[e.까닭]
            return await put(_쪽(제목, 까닭말[e.까닭], PC, 다시=e.까닭 == "꺼짐") if nav
                             else 기기관문._json(502, {"ok": False, "오류": 까닭말[e.까닭], "까닭": e.까닭, "대표PC꺼짐": True}))
        try:
            if resp.status_code == 401 and nav:
                return await put(_쪽("대표 PC 에서 끊었어요", 까닭말["끊김"], PC, status=401))
            await send({"type": "http.response.start", "status": resp.status_code, "headers": [(k, v) for k, v in resp.headers.raw if k.lower() not in _안돌려줌]})
            try:
                async for chunk in resp.aiter_raw():
                    if chunk:
                        await send({"type": "http.response.body", "body": chunk, "more_body": True})
            except Exception:  # noqa: BLE001 — 가는 도중에 대표 PC 가 꺼짐
                pass
            await send({"type": "http.response.body", "body": b"", "more_body": False})
        finally:
            await resp.aclose()


def 붙이기(app, bridge, log=None):
    """이 PC 의 구름 화면에서만 쓰는 길(다른 PC 에 붙이기·화면 열기·지우기)."""
    from fastapi import Request
    from fastapi.responses import JSONResponse

    log = log or (lambda *a, **k: None)

    def 막기(request):
        if request.scope.get("gureum_device"):
            return JSONResponse({"ok": False, "오류": 기기관문.대표PC말, "대표PC만": True}, status_code=403)
        return None

    async def body(request):
        try:
            d = await request.json()
        except Exception:  # noqa: BLE001
            d = None
        return d if isinstance(d, dict) else {}

    @app.get("/api/far/state")
    async def far_state(request: Request):
        return 막기(request) or {"ok": True, **bridge.상태()}

    @app.post("/api/far/pair")
    async def far_pair(request: Request):
        bad = 막기(request)
        if bad:
            return bad
        r = await bridge.짝짓기((await body(request)).get("링크"))
        log("붙는 다리: 붙이기 요청 " + ("보냄" if r.get("ok") else "실패"))
        return {**r, **bridge.상태(), "ok": bool(r.get("ok"))}

    @app.post("/api/far/open")
    async def far_open(request: Request):
        return 막기(request) or await bridge.화면열기()

    @app.post("/api/far/forget")
    async def far_forget(request: Request):
        return 막기(request) or await bridge.잊기()
