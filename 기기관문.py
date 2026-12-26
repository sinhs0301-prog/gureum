"""기기 관문 — 내 폰·내 다른 PC 가 이 PC 의 구름에 붙는 문.

· 구름 본체는 그대로 127.0.0.1 에서만 듣는다. 바깥을 듣는 것은 이 관문 하나뿐이다.
· 듣는 주소 = 이 PC 의 집 안 주소(사설 IPv4)와, '밖에서 쓰기'를 켰을 때 사용자 자기 테일스케일 주소. 주소마다 따로 열고(모든 주소로 열지 않음) 주소가 바뀌면 다시 연다.
· HTTPS 만. 인증서는 이 PC 가 스스로 만들고, 그 지문을 QR 로 건네 기기가 그 지문만 믿는다. 개인 열쇠의 암호는 윈도우 보호 저장소로 잠그며, 잠그지 못하면 켜지 않는다.
· 새 기기는 짝 코드(8자리 · 10분 · 한 번)를 내고, 이 PC 화면에서 [붙이기]를 눌러야 열쇠를 받는다. 이 PC 에는 열쇠의 해시만 남는다.
· 붙은 기기가 갈 수 있는 길은 아래 표에 적힌 것뿐이다. 새 기기 붙이기·기기 권한·비밀번호나 열쇠 넣기·전체 지우기·AI 설정·끄기는 이 PC 화면에서만 된다.
· 만든 곳의 서버(중계)를 거치지 않는다. 이 파일에는 바깥 주소가 하나도 없다.
"""
import asyncio
import contextlib
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import shutil
import socket
import subprocess
import time
from urllib.parse import parse_qs, quote

import 보호저장

코드수명 = 600.0          # 짝 코드와 '붙이기' 기다림이 사는 시간(초)
권한들 = ("보기", "대화", "확인")      # 보기만 / 대화까지 / 확인 단추까지
종류들 = ("폰", "PC")
쿠키이름 = "gureum_dev"

# ---- 붙은 기기가 갈 수 있는 길(본체로 넘기는 것). 여기 없는 길은 전부 "대표 PC 에서 해 주세요"
보는길 = frozenset({
    "/", "/api/pan.js", "/api/lang", "/api/room/state", "/api/voice/state", "/api/status", "/api/hello", "/api/ui", "/api/face/state", "/api/face.png", "/api/setup/state",
    "/api/textchat/status", "/api/textchat/events", "/api/sync/events", "/api/sync/history", "/api/sync/devices",
    "/api/kbs/cards", "/api/kbs/sites", "/api/kbs/level", "/api/site/shot", "/api/jobs", "/api/memory", "/api/brains", "/api/brains/roles", "/api/media/list"})
보는머리 = ("/ui/", "/api/media/")                       # 화면 파일 · 미디어 스트리밍(HTTP 206)
대화길 = frozenset({"/api/textchat/send", "/api/textchat/stop", "/api/sync/send", "/api/attach", "/api/jobs/cancel", "/api/clientlog", "/api/room/ask", "/api/voice/stt", "/api/voice/speak"})
확인길 = frozenset({"/api/kbs/card/act"})
카드동작 = frozenset({"답", "그만"})                    # 붙은 기기가 카드에서 누를 수 있는 것. 값 넣기(로그인·열쇠)는 대표 PC 에서만
읽고넘길길 = frozenset({"/api/kbs/card/act", "/api/textchat/send"})   # 몸글을 먼저 읽어 보고 넘기는 길
몸글한도 = 512 * 1024
대표PC말 = "이 일은 구름이 켜져 있는 PC(대표 PC) 화면에서 해 주세요."


class 잠글수없음(Exception):
    pass


# ---------------------------------------------------------------- 주소
def _옥텟(ip):
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
    except ValueError:
        return None
    return a.packed if a.version == 4 else None


def 집안주소인가(ip):
    """사설 IPv4(RFC 1918) 인가 — 10.x · 172.16~31.x · 192.168.x"""
    o = _옥텟(ip)
    return bool(o) and (o[0] == 10 or (o[0] == 172 and 16 <= o[1] <= 31) or (o[0] == 192 and o[1] == 168))


def 테일주소인가(ip):
    """테일스케일이 쓰는 주소 범위(100.64 ~ 100.127) 인가"""
    o = _옥텟(ip)
    return bool(o) and o[0] == 100 and 64 <= o[1] <= 127


def 집안주소들():
    """이 PC 의 집 안 주소들. 인터넷으로 나가는 쪽 주소를 맨 앞에(그 주소가 보통 공유기가 준 주소). 아무 데도 보내지 않는다."""
    out = []
    with contextlib.suppress(OSError):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((socket.inet_ntoa(bytes((198, 51, 100, 1))), 9))       # 문서용 주소 — UDP 는 이어 놓기만 하고 보내지 않음(어느 주소로 나가는지만 앎)
            out.append(s.getsockname()[0])
        finally:
            s.close()
    with contextlib.suppress(OSError):
        for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            out.append(a[4][0])
    seen = []
    for ip in out:
        if 집안주소인가(ip) and ip not in seen:
            seen.append(ip)
    return seen[:4]


def _테일실행파일():
    p = shutil.which("tailscale")
    if p:
        return p
    for q in ("/Applications/Tailscale.app/Contents/MacOS/Tailscale", "/opt/homebrew/bin/tailscale", "/usr/local/bin/tailscale"):
        if os.path.isfile(q):
            return q
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432")):
        q = os.path.join(base, "Tailscale", "tailscale.exe") if base else ""
        if q and os.path.isfile(q):
            return q
    return ""


def 테일상태():
    """사용자가 깔아 둔 테일스케일에서 이 PC 의 주소를 읽기만 한다 → {"깔림", "주소"}. 주소 "" = 안 깔렸거나, 꺼져 있거나, 로그인 전."""
    exe = _테일실행파일()
    if not exe:
        return {"깔림": False, "주소": ""}
    try:
        r = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=5,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ip = (r.stdout or "").strip().splitlines()[0].strip() if r.returncode == 0 and (r.stdout or "").strip() else ""
    except (OSError, subprocess.SubprocessError, IndexError):
        ip = ""
    return {"깔림": True, "주소": ip if 테일주소인가(ip) else ""}


def _잠금(data, lock):
    try:
        return 보호저장._dpapi(data, lock)
    except Exception:  # noqa: BLE001
        return None


def 이름다듬기(s, d="기기"):
    s = "".join(ch for ch in str(s or "") if ch.isprintable() and ch not in "<>&\"'`\\").strip()
    return s[:30] or d


def _해시(token):
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def _지금():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- 인증서(이 PC 가 스스로 만든 것 · 지문으로만 믿게 함)
def 인증서(folder, 잠금=_잠금):
    """→ {"crt", "key", "암호", "지문", "새로"}. 열쇠 파일의 암호는 잠근 채로만 둔다. 잠그지 못하면 잠글수없음. 풀지 못하면(다른 PC·다른 사용자) 새로 만든다."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    os.makedirs(folder, exist_ok=True)
    crt, key, pwf = (os.path.join(folder, n) for n in ("관문.crt", "관문.key", "관문암호.잠금"))

    def fp():
        with open(crt, "rb") as f:
            c = x509.load_pem_x509_certificate(f.read())
        return c.fingerprint(hashes.SHA256()).hex()

    if all(os.path.isfile(p) for p in (crt, key, pwf)):
        with open(pwf, "rb") as f:
            pw = 잠금(f.read(), False)
        if pw:
            try:
                with open(key, "rb") as f:
                    serialization.load_pem_private_key(f.read(), pw)
                return {"crt": crt, "key": key, "암호": pw.decode("ascii"), "지문": fp(), "새로": False}
            except (ValueError, TypeError):
                pass
    pw = secrets.token_urlsafe(32).encode("ascii")
    blob = 잠금(pw, True)
    if not blob or 잠금(blob, False) != pw:
        raise 잠글수없음("이 PC 에서 열쇠를 안전하게 잠글 수 없어요.")
    k = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "gureum-gate")])
    now = datetime.datetime.now(datetime.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=3650))
         .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True).sign(k, hashes.SHA256()))
    for p in (crt, key, pwf):
        with contextlib.suppress(OSError):
            os.remove(p)
    with open(pwf, "wb") as f:
        f.write(blob)
    with open(key, "wb") as f:
        f.write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(pw)))
    with open(crt, "wb") as f:
        f.write(c.public_bytes(serialization.Encoding.PEM))
    return {"crt": crt, "key": key, "암호": pw.decode("ascii"), "지문": fp(), "새로": True}


# ---------------------------------------------------------------- 장부(붙은 기기 · 짝 코드 · 틀린 횟수)
class 장부:
    """붙은 기기 목록과 짝짓기. 파일에는 기기 이름·권한·열쇠의 해시만 적는다(열쇠 자체는 기기만 가진다)."""

    def __init__(self, folder, now=time.time):
        self.folder, self.now = folder, now
        self.path = os.path.join(folder, "기기.json")
        self.d = {"켜짐": False, "밖에서": False, "포트": 0, "기기": {}}
        with contextlib.suppress(OSError, ValueError):
            with open(self.path, encoding="utf-8") as f:
                got = json.load(f)
            if isinstance(got, dict) and isinstance(got.get("기기"), dict):
                self.d.update(got)
        self.code = None            # {"해시", "끝"}
        self.wait = {}              # 대기표 → {"이름","종류","주소","끝","상태","카드","기기","열쇠"}
        self.fails = {}             # 주소 → {"n", "까지"}
        self.pair_fails = []        # 짝짓기에서 틀린 시각들(전체)
        self.last_paired = None     # 마지막으로 붙은 기기(화면의 QR 칸이 "연결됨"을 보여 주려고)
        self._saved_seen = {}

    def 저장(self):
        os.makedirs(self.folder, exist_ok=True)
        tmp = self.path + ".새"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    # ---- 틀린 횟수
    def 잠겼나(self, ip):
        f = self.fails.get(ip)
        return bool(f) and f["까지"] > self.now()

    def 틀림(self, ip, 짝짓기=False):
        f = self.fails.setdefault(ip, {"n": 0, "까지": 0.0})
        f["n"] += 1
        if f["n"] >= 5:
            f["까지"] = self.now() + min(3600.0, 30.0 * (2 ** (f["n"] - 5)))
        if 짝짓기:
            t = self.now()
            self.pair_fails = [x for x in self.pair_fails if t - x < 900] + [t]

    def 맞음(self, ip):
        self.fails.pop(ip, None)

    def 짝짓기잠김(self):
        t = self.now()
        self.pair_fails = [x for x in self.pair_fails if t - x < 900]
        return len(self.pair_fails) >= 30

    # ---- 짝 코드
    def 새코드(self):
        code = "".join(secrets.choice("0123456789") for _ in range(8))
        self.code = {"해시": _해시(code), "끝": self.now() + 코드수명}
        self.last_paired = None
        return code

    def 코드맞나(self, code):
        """맞으면 그 코드는 바로 못 쓰게 된다(한 번만)."""
        c = self.code
        if not c or c["끝"] < self.now():
            self.code = None
            return False
        code = "".join(ch for ch in str(code or "") if ch.isdigit())
        if len(code) != 8 or not hmac.compare_digest(_해시(code), c["해시"]):
            return False
        self.code = None
        return True

    def 기다림넣기(self, 이름, 종류, ip):
        self.wait = {k: v for k, v in self.wait.items() if v["끝"] > self.now()}
        t = secrets.token_urlsafe(24)
        self.wait[t] = {"이름": 이름, "종류": 종류, "주소": ip, "끝": self.now() + 코드수명, "상태": "기다림", "카드": "", "기기": "", "열쇠": ""}
        return t

    def 붙이기(self, 대기표):
        """대표 PC 에서 [붙이기]를 눌렀을 때만 부른다 → 기기 번호. 열쇠는 기기가 한 번 받아 가면 여기서 지워진다."""
        w = self.wait.get(대기표)
        if not w or w["상태"] != "기다림" or w["끝"] < self.now():
            return ""
        did, token = "d" + secrets.token_hex(6), secrets.token_urlsafe(32)
        self.d["기기"][did] = {"이름": w["이름"], "종류": w["종류"], "권한": "확인", "열쇠해시": _해시(token), "등록": _지금(), "마지막": "", "마지막주소": ""}
        self.저장()
        w.update(상태="붙음", 기기=did, 열쇠=token)
        self.last_paired = {"기기": did, "이름": w["이름"]}
        return did

    def 받아가기(self, 대기표):
        """기기가 물어볼 때 → ("기다림"|"거절"|"없음", None) 또는 ("붙음", {기기, 열쇠}) — 열쇠는 이때 한 번만 나간다."""
        w = self.wait.get(대기표)
        if not w or w["끝"] < self.now():
            self.wait.pop(대기표, None)
            return "없음", None
        if w["상태"] == "붙음":
            self.wait.pop(대기표, None)
            return "붙음", {"기기": w["기기"], "열쇠": w["열쇠"]}
        return w["상태"], None

    # ---- 붙은 기기
    def 확인(self, did, token):
        dev = self.d["기기"].get(str(did or ""))
        if not dev or not token:
            return None
        return dev if hmac.compare_digest(_해시(token), dev.get("열쇠해시", "")) else None

    def 다녀감(self, did, ip):
        dev = self.d["기기"].get(did)
        if not dev:
            return
        dev["마지막"], dev["마지막주소"] = _지금(), ip
        if self.now() - self._saved_seen.get(did, 0) > 120:
            self._saved_seen[did] = self.now()
            with contextlib.suppress(OSError):
                self.저장()

    def 지우기(self, did):
        if self.d["기기"].pop(str(did or ""), None) is None:
            return False
        self.저장()
        return True

    def 권한바꾸기(self, did, 권한):
        dev = self.d["기기"].get(str(did or ""))
        if not dev or 권한 not in 권한들:
            return False
        dev["권한"] = 권한
        self.저장()
        return True

    def 목록(self):
        return [{"기기": k, "이름": v.get("이름", ""), "종류": v.get("종류", "폰"), "권한": v.get("권한", "확인"), "등록": v.get("등록", ""), "마지막": v.get("마지막", "")}
                for k, v in self.d["기기"].items()]


# ---------------------------------------------------------------- 길 고르기
def 갈수있나(method, path, 권한):
    """붙은 기기의 요청을 본체로 넘겨도 되는가 → (True, "") 또는 (False, 까닭). 표에 없는 길은 전부 대표 PC 에서만."""
    if ".." in path or "\\" in path or "//" in path or "\x00" in path:
        return False, "길"
    m = str(method).upper()
    if m in ("GET", "HEAD"):
        if path in 보는길 or path.startswith(보는머리):
            return True, ""
        return False, "대표PC"
    if m != "POST":
        return False, "대표PC"
    if path in 대화길:
        return (True, "") if 권한 in ("대화", "확인") else (False, "권한")
    if path in 확인길:
        return (True, "") if 권한 == "확인" else (False, "권한")
    return False, "대표PC"


def _json(status, obj, extra=()):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    head = [(b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(body)).encode()),
            (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"), *extra]
    return status, head, body


async def _보내기(send, resp):
    status, head, body = resp
    await send({"type": "http.response.start", "status": status, "headers": head})
    await send({"type": "http.response.body", "body": body})


async def _몸글(receive, limit=몸글한도):
    buf = b""
    while True:
        m = await receive()
        if m["type"] != "http.request":
            return None
        buf += m.get("body", b"")
        if len(buf) > limit:
            return None
        if not m.get("more_body"):
            return buf


def _머리(scope, name):
    for k, v in scope.get("headers") or ():
        if k == name:
            return v.decode("latin-1")
    return ""


def 조용한서버꼴():
    """본체 서버가 이미 끄기 신호를 받는다 — 곁에 여는 서버(관문·붙는 다리)는 신호를 가로채지 않는다."""
    import uvicorn

    class 조용한서버(uvicorn.Server):
        @contextlib.contextmanager
        def capture_signals(self):
            yield

        def install_signal_handlers(self):
            return None

    return 조용한서버


# ---------------------------------------------------------------- 관문
class 관문:
    def __init__(self, app, 본체포트, folder, 기본포트, *, 확인띄우기=None, 카드찾기=None, 대표PC카드=None, 소식찾기=None, 판="", log=None,
                 주소들=None, 테일=None, 잠금=None, 상대허용=None, now=time.time):
        self.app, self.본체포트, self.folder, self.기본포트 = app, int(본체포트), folder, int(기본포트)
        self.확인띄우기, self.카드찾기, self.대표PC카드 = 확인띄우기, 카드찾기, 대표PC카드 or (lambda c: False)
        self.소식찾기 = 소식찾기      # 함수(기기, 뒤) → [{"번호": 생긴 때(1/1000초), "제목": 짧은 글}] — 폰의 '새 소식 알림'이 묻는 것
        self.판, self.log = 판, log or (lambda *a, **k: None)
        self.주소들 = 주소들 or (lambda: 집안주소들())
        self.테일 = 테일 or (lambda: 테일상태())
        self.잠금, self.상대허용 = 잠금 or _잠금, 상대허용
        self.기다림초 = 25.0
        self.장부 = 장부(folder, now)
        self.cert, self.server, self.task, self.watch = None, None, None, None
        self.listening, self.port, self.tail, self.socks = [], 0, {"깔림": False, "주소": ""}, []
        self.wanted = None          # 마지막으로 열 때 열려고 한 주소들 — 이것이 바뀔 때만 다시 연다(못 연 주소 하나 때문에 되풀이해 닫았다 열지 않게)
        self.오류 = ""
        self._lock = asyncio.Lock()

    # ---- 켜기·끄기
    def 원하는주소(self):
        want = list(self.주소들())
        if self.장부.d.get("밖에서") and self.tail.get("주소"):
            want.append(self.tail["주소"])
        return want

    async def 시작(self):
        """본체가 켜질 때 — 지난번에 켜 두었으면 다시 연다."""
        if self.장부.d.get("켜짐"):
            await self.켜기()

    async def 켜기(self):
        async with self._lock:
            try:
                self.cert = await asyncio.to_thread(인증서, self.folder, self.잠금)
            except 잠글수없음 as e:
                self.오류 = str(e) + " 그래서 폰·다른 기기 연결을 켜지 않았어요."
                self.log("기기 관문: 열쇠를 잠글 수 없어 켜지 않음")
                return {"ok": False, "오류": self.오류}
            except Exception as e:  # noqa: BLE001
                self.오류 = "연결에 쓸 인증서를 만들지 못했어요."
                self.log(f"기기 관문: 인증서 실패 {type(e).__name__}")
                return {"ok": False, "오류": self.오류}
            if self.cert["새로"] and self.장부.d["기기"]:
                self.장부.d["기기"] = {}           # 인증서가 바뀌면 옛 기기는 어차피 이 PC 를 못 믿는다 → 목록을 비우고 다시 붙이게 함
                self.log("기기 관문: 인증서를 새로 만들어 붙어 있던 기기 목록을 비움")
            self.tail = await asyncio.to_thread(self.테일)
            self.장부.d["켜짐"] = True
            self.장부.저장()
            await self._열기()
            if self.watch is None:
                self.watch = asyncio.get_running_loop().create_task(self._지켜보기())
            return {"ok": bool(self.listening), "오류": self.오류}

    async def 끄기(self, 기억=True):
        async with self._lock:
            if self.watch:
                self.watch.cancel()
                self.watch = None
            await self._닫기()
            if 기억:
                self.장부.d["켜짐"] = False
                self.장부.저장()
            self.오류 = ""
            return {"ok": True}

    async def 밖에서(self, on):
        async with self._lock:
            self.장부.d["밖에서"] = bool(on)
            self.장부.저장()
            self.tail = await asyncio.to_thread(self.테일)
            if self.장부.d.get("켜짐"):
                await self._열기()
        return {"ok": True, **self.상태()}

    async def _닫기(self):
        srv, task = self.server, self.task
        self.server = self.task = None
        self.listening, self.socks, self.wanted = [], [], None
        if srv is not None:
            srv.should_exit = True
            if task is not None:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(task, 8)

    async def _열기(self):
        import uvicorn

        조용한서버 = 조용한서버꼴()
        want = self.원하는주소()
        if self.server is not None and sorted(want) == self.wanted:
            return
        await self._닫기()
        self.wanted = sorted(want)
        if not want:
            self.오류 = "이 PC 가 집 안 망(공유기)에 이어져 있지 않아요. 와이파이나 랜선을 확인해 주세요."
            return
        ports = [int(self.장부.d.get("포트") or 0)] if self.장부.d.get("포트") else [self.기본포트 + i for i in range(10)]
        socks, used = [], 0
        for port in ports:
            socks, bound = [], []
            for ip in want:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    s.bind((ip, port))
                    socks.append(s)
                    bound.append(ip)
                except OSError:
                    s.close()
            if socks:
                used, want = port, bound
                break
        if not socks:
            self.오류 = "연결에 쓸 포트를 열지 못했어요. 다른 프로그램이 쓰고 있는지 확인해 주세요."
            self.log("기기 관문: 포트를 열지 못함")
            return

        cfg = uvicorn.Config(self, log_level="warning", access_log=False, lifespan="off", server_header=False, timeout_keep_alive=30,
                             proxy_headers=False,        # 상대 주소는 실제로 이어진 주소만 본다(X-Forwarded-For 를 믿지 않음)
                             ssl_certfile=self.cert["crt"], ssl_keyfile=self.cert["key"], ssl_keyfile_password=self.cert["암호"])
        self.server = 조용한서버(cfg)
        self.task = asyncio.get_running_loop().create_task(self.server.serve(sockets=socks))
        self.listening, self.port, self.오류, self.socks = want, used, "", socks
        if self.장부.d.get("포트") != used:
            self.장부.d["포트"] = used
            self.장부.저장()
        self.log(f"기기 관문 열림: 주소 {len(want)}개 · 포트 {used}")

    async def _지켜보기(self):
        while True:
            await asyncio.sleep(20)
            with contextlib.suppress(Exception):
                async with self._lock:
                    if self.장부.d.get("밖에서"):
                        self.tail = await asyncio.to_thread(self.테일)
                    if self.장부.d.get("켜짐") and (sorted(self.원하는주소()) != self.wanted or self.server is None):
                        await self._열기()

    def 상태(self):
        return {"켜짐": bool(self.장부.d.get("켜짐")), "듣는중": bool(self.listening), "주소수": len(self.listening), "포트": self.port,
                "밖에서": bool(self.장부.d.get("밖에서")), "테일깔림": bool(self.tail.get("깔림")), "테일주소있음": bool(self.tail.get("주소")),
                "오류": self.오류, "기기수": len(self.장부.d["기기"])}

    def 짝링크(self, code):
        return ("gureum://pair?v=2&h=" + ",".join(self.listening) + f"&p={self.port}&c={code}&f={self.cert['지문']}&n=" + quote(socket.gethostname()[:30]))

    # ---- 들어온 요청
    def _상대괜찮나(self, ip):
        if self.상대허용 is not None:
            return bool(self.상대허용(ip))
        return 집안주소인가(ip) or (bool(self.장부.d.get("밖에서")) and 테일주소인가(ip))

    def _호스트맞나(self, scope):
        h = _머리(scope, b"host").strip().lower()
        name, _, port = h.rpartition(":")
        return bool(name) and name in self.listening and port == str(self.port)

    def _누구(self, scope):
        did, token = _머리(scope, b"x-gureum-device"), _머리(scope, b"x-gureum-token")
        if not (did and token):
            for part in _머리(scope, b"cookie").split(";"):
                k, _, v = part.strip().partition("=")
                if k == 쿠키이름 and "." in v:
                    did, _, token = v.partition(".")
        dev = self.장부.확인(did, token)
        return (did, dev) if dev else ("", None)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 4403})
            return
        if scope["type"] != "http":
            return
        ip = (scope.get("client") or ("", 0))[0]
        path, method = scope.get("path") or "/", scope.get("method") or "GET"
        if not self._상대괜찮나(ip) or not self._호스트맞나(scope):
            self.log(f"기기 관문 거절(주소): {method} {path[:60]}")
            return await _보내기(send, _json(403, {"ok": False, "오류": "이 주소에서는 붙을 수 없어요."}))
        if self.장부.잠겼나(ip):
            return await _보내기(send, _json(429, {"ok": False, "오류": "여러 번 틀려서 잠시 막았어요. 조금 뒤에 다시 해 주세요.", "까닭": "잠김"}))
        if path == "/gate/pair" and method == "POST":
            return await _보내기(send, await self._짝짓기(ip, receive))
        if path == "/gate/pair/wait" and method == "POST":
            return await _보내기(send, await self._기다리기(receive))
        did, dev = self._누구(scope)
        if not dev:
            if _머리(scope, b"x-gureum-device") or 쿠키이름 + "=" in _머리(scope, b"cookie"):
                self.장부.틀림(ip)
            return await _보내기(send, _json(401, {"ok": False, "오류": "이 기기는 붙어 있지 않아요. 대표 PC 에서 QR 을 띄워 다시 붙여 주세요.", "까닭": "안붙음"}))
        self.장부.맞음(ip)
        self.장부.다녀감(did, ip)
        if path == "/gate/hello" and method == "GET":
            return await _보내기(send, _json(200, {"ok": True, "기기": did, "이름": dev["이름"], "권한": dev.get("권한", "확인"), "PC": socket.gethostname()[:30],
                                                 "주소들": list(self.listening), "포트": self.port, "지문": self.cert["지문"], "판": self.판,
                                                 "때": int(self.장부.now() * 1000)}))
        if path == "/gate/news" and method == "GET":
            # 폰이 가끔(15분쯤마다) 묻는다: 내가 마지막으로 본 때 뒤로 새 소식이 몇 건인가. 내용은 주지 않는다 — 건수와 짧은 제목(무슨 일인지)만.
            try:
                after = max(0, int((parse_qs((scope.get("query_string") or b"").decode("ascii", "replace")).get("after") or ["0"])[0]))
            except ValueError:
                after = 0
            try:
                items = sorted((x for x in (self.소식찾기(dev, after) if self.소식찾기 else []) if int(x["번호"]) > after), key=lambda x: int(x["번호"]))
            except Exception as ex:  # noqa: BLE001
                self.log(f"기기 관문: 새 소식을 찾다가 문제({type(ex).__name__})")
                items = []
            self.log(f"기기 관문: 새 소식 물음 — {dev['이름']} · {len(items)}건")
            return await _보내기(send, _json(200, {"ok": True, "때": int(self.장부.now() * 1000), "끝": max([after] + [int(x["번호"]) for x in items]),
                                                 "개수": len(items), "제목": [str(x["제목"])[:40] for x in items[-5:]]}))
        if method not in ("GET", "HEAD"):
            origin = _머리(scope, b"origin").strip().lower()
            if origin and origin != "https://" + _머리(scope, b"host").strip().lower():
                return await _보내기(send, _json(403, {"ok": False, "오류": "허용되지 않은 요청"}))
        ok, why = 갈수있나(method, path, dev.get("권한", "확인"))
        if not ok:
            if why == "권한":
                return await _보내기(send, _json(403, {"ok": False, "오류": "이 기기는 그 일을 할 수 없게 되어 있어요. 대표 PC 의 기기 목록에서 바꿀 수 있어요.", "까닭": "권한"}))
            return await _보내기(send, _json(403, {"ok": False, "오류": 대표PC말, "대표PC만": True}))
        body = None
        if path in 읽고넘길길:
            body = await _몸글(receive)
            try:
                d = json.loads(body.decode("utf-8")) if body is not None else None
            except (ValueError, UnicodeDecodeError):
                d = None
            if not isinstance(d, dict):
                return await _보내기(send, _json(400, {"ok": False, "오류": "형식"}))
            if path == "/api/kbs/card/act":
                c = self.카드찾기(str(d.get("id") or "")) if self.카드찾기 else None
                if d.get("동작") not in 카드동작 or (c is not None and self.대표PC카드(c)):      # 대표 PC 에서만 하는 카드는 답도 그만두기도 못 함
                    return await _보내기(send, _json(403, {"ok": False, "오류": 대표PC말, "대표PC만": True}))
            else:
                d.pop("시험키", None)
            body = json.dumps(d, ensure_ascii=False).encode("utf-8")
        await self._넘기기(scope, receive, send, did, dev, body)

    async def _넘기기(self, scope, receive, send, did, dev, body):
        """본체(같은 프로그램 안)로 넘긴다. 본체가 보는 것은 '이 PC 에서 온 요청' + 어느 기기인지."""
        drop = {b"host", b"origin", b"referer", b"cookie", b"x-gureum-device", b"x-gureum-token", b"x-sync-device", b"content-length",
                b"sec-fetch-site", b"sec-fetch-mode", b"sec-fetch-dest", b"sec-fetch-user", b"forwarded", b"x-forwarded-for"}
        keep_len = [(k, v) for k, v in scope["headers"] if k == b"content-length"] if body is None else [(b"content-length", str(len(body)).encode())]
        head = [(k, v) for k, v in scope["headers"] if k not in drop] + keep_len
        head += [(b"host", f"127.0.0.1:{self.본체포트}".encode()), (b"x-sync-device", quote(dev["이름"]).encode())]
        s2 = dict(scope, headers=head, client=("127.0.0.1", 0), server=("127.0.0.1", self.본체포트), scheme="http",
                  gureum_device={"기기": did, "이름": dev["이름"], "종류": dev.get("종류", "폰"), "권한": dev.get("권한", "확인")})
        if body is None:
            return await self.app(s2, receive, send)
        sent = {"v": False}

        async def receive2():
            if not sent["v"]:
                sent["v"] = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(s2, receive2, send)

    # ---- 짝짓기
    async def _짝짓기(self, ip, receive):
        if self.장부.짝짓기잠김():
            return _json(429, {"ok": False, "오류": "짝짓기를 잠시 막았어요. 15분쯤 뒤에 다시 해 주세요.", "까닭": "잠김"})
        raw = await _몸글(receive, 4096)
        try:
            d = json.loads(raw.decode("utf-8")) if raw else None
        except (ValueError, UnicodeDecodeError):
            d = None
        if not isinstance(d, dict):
            return _json(400, {"ok": False, "오류": "형식"})
        if not self.장부.코드맞나(d.get("code")):
            self.장부.틀림(ip, 짝짓기=True)
            self.log("기기 관문: 틀린 짝 코드")
            return _json(403, {"ok": False, "오류": "코드가 맞지 않거나 시간이 지났어요. 대표 PC 에서 QR 을 다시 띄워 주세요.", "까닭": "코드"})
        이름 = 이름다듬기(d.get("name"), "새 기기")
        종류 = d.get("kind") if d.get("kind") in 종류들 else "폰"
        t = self.장부.기다림넣기(이름, 종류, ip)
        if self.확인띄우기 is None:
            return _json(500, {"ok": False, "오류": "대표 PC 에서 확인을 띄우지 못했어요."})

        async def run():
            did = self.장부.붙이기(t)
            if not did:
                return "시간이 지나 붙이지 못했어요. QR 을 다시 띄워 주세요."
            self.log(f"기기 관문: 새 기기 붙임({종류})")
            return f"'{이름}'을(를) 붙였어요. 설정 → 폰·다른 기기 연결에서 권한을 바꾸거나 끊을 수 있어요."

        c = self.확인띄우기(이름, 종류, ip, run)
        self.장부.wait[t]["카드"] = (c or {}).get("id", "")
        return _json(200, {"ok": True, "대기": t, "말": "대표 PC 화면에서 [붙이기]를 눌러 주세요.", "초": int(코드수명)})

    async def _기다리기(self, receive):
        raw = await _몸글(receive, 4096)
        try:
            t = str((json.loads(raw.decode("utf-8")) or {}).get("대기") or "") if raw else ""
        except (ValueError, UnicodeDecodeError, AttributeError):
            t = ""
        end = time.time() + self.기다림초
        while True:
            st, got = self.장부.받아가기(t)
            if st == "기다림":
                w = self.장부.wait.get(t) or {}
                c = self.카드찾기(w.get("카드")) if (self.카드찾기 and w.get("카드")) else None
                if w.get("카드") and (c is None or c.get("끝남")):        # 대표 PC 에서 [거절]을 눌렀거나 카드가 닫힘
                    self.장부.wait.pop(t, None)
                    st = "거절"
            if st == "붙음":
                return _json(200, {"ok": True, "상태": "붙음", **got, "PC": socket.gethostname()[:30], "주소들": list(self.listening), "포트": self.port, "지문": self.cert["지문"]})
            if st in ("거절", "없음"):
                return _json(200, {"ok": False, "상태": st, "오류": "대표 PC 에서 붙이지 않았어요." if st == "거절" else "시간이 지났어요. QR 을 다시 띄워 주세요."})
            if time.time() >= end:
                return _json(200, {"ok": True, "상태": "기다림"})
            await asyncio.sleep(0.4)


# ---------------------------------------------------------------- 본체에 붙이기(이 PC 화면에서만 쓰는 길)
def _qr_svg(text, scale=5, border=3):
    import qrcodegen
    q = qrcodegen.QrCode.encode_text(text, qrcodegen.QrCode.Ecc.MEDIUM)
    n = q.get_size()
    parts = [f"M{x + border},{y + border}h1v1h-1z" for y in range(n) for x in range(n) if q.get_module(x, y)]
    w = n + border * 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {w}" width="{w * scale}" height="{w * scale}" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="#fff"/><path d="{"".join(parts)}" fill="#000"/></svg>')


def 붙이기(app, gate, log=None):
    """본체 앱에 기기 관리 길을 붙인다. 본체 문지기가 이 PC(127.0.0.1)에서 온 것만 들이고, 관문의 길 표에는 이 길들이 없다 → 붙은 기기는 못 부른다."""
    from fastapi import Request
    from fastapi.responses import JSONResponse

    log = log or (lambda *a, **k: None)

    async def body(request):
        try:
            d = await request.json()
        except Exception:  # noqa: BLE001
            d = None
        return d if isinstance(d, dict) else {}

    def 대표PC만(request):
        if request.scope.get("gureum_device"):
            return JSONResponse({"ok": False, "오류": 대표PC말, "대표PC만": True}, status_code=403)
        return None

    @app.get("/api/gate/state")
    async def gate_state(request: Request):
        return 대표PC만(request) or {"ok": True, **gate.상태()}

    @app.post("/api/gate/set")
    async def gate_set(request: Request):
        bad = 대표PC만(request)
        if bad:
            return bad
        d = await body(request)
        r = {"ok": True}
        if "켜기" in d:
            r = await (gate.켜기() if d["켜기"] else gate.끄기())
        if "밖에서" in d:
            await gate.밖에서(bool(d["밖에서"]))
        return {**r, **gate.상태(), "ok": bool(r.get("ok", True))}

    @app.get("/api/phone/devices")
    async def phone_devices(request: Request):
        return 대표PC만(request) or {"ok": True, "기기": gate.장부.목록()}

    @app.post("/api/phone/qr")
    async def phone_qr(request: Request):
        bad = 대표PC만(request)
        if bad:
            return bad
        if not gate.listening:
            return {"ok": False, "오류": gate.오류 or "먼저 위의 '폰·다른 기기 연결'을 켜 주세요."}
        code = gate.장부.새코드()
        link = gate.짝링크(code)
        log("기기 관문: 짝 코드를 새로 띄움")
        return {"ok": True, "코드": code, "분": int(코드수명 // 60), "주소": f"집 안 주소 {len(gate.listening)}개 · 포트 {gate.port}", "링크": link, "svg": _qr_svg(link)}

    @app.get("/api/phone/qr/status")
    async def phone_qr_status(request: Request):
        bad = 대표PC만(request)
        if bad:
            return bad
        waiting = [{"이름": w["이름"], "종류": w["종류"], "카드": w["카드"]} for w in gate.장부.wait.values() if w["상태"] == "기다림" and w["카드"] and w["끝"] > time.time()]
        return {"ok": True, "연결": gate.장부.last_paired, "기다림": waiting[:5]}

    @app.post("/api/phone/remove")
    async def phone_remove(request: Request):
        bad = 대표PC만(request)
        if bad:
            return bad
        ok = gate.장부.지우기((await body(request)).get("device"))
        if ok:
            log("기기 관문: 기기 하나를 끊음")
        return {"ok": ok}

    @app.post("/api/gate/perm")
    async def gate_perm(request: Request):
        bad = 대표PC만(request)
        if bad:
            return bad
        d = await body(request)
        return {"ok": gate.장부.권한바꾸기(d.get("device"), d.get("권한"))}


if __name__ == "__main__":
    # 방화벽 여는 bat 이 묻는 것: 포트|구름을 돌리는 프로그램|집 밖에서 쓰기(1/0)|테일스케일 주소 범위. 아무것도 바꾸지 않고 읽기만 한다.
    import sys

    import 자리

    _d = 장부(os.path.join(자리.데이터(), "기기관문")).d
    _port = int(_d.get("포트") or 0)
    if not _port:
        with contextlib.suppress(OSError, ValueError):
            with open(os.path.join(자리.소스(), "설정_기본.json"), encoding="utf-8") as _f:
                _port = int((json.load(_f).get("포트") or {}).get("관문") or 0)
    print(f"{_port}|{getattr(sys, '_base_executable', None) or sys.executable}|{1 if _d.get('밖에서') else 0}|{socket.inet_ntoa(bytes((100, 64, 0, 0)))}/10")
