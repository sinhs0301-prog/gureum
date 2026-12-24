import hmac
import os
import secrets
import socket
import threading
import time

STATE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
LOOP_NAMES = frozenset({"127.0.0.1", "localhost", "::1"})
SHUTDOWN_HEADER = "X-Jarvis-Shutdown"
SHUTDOWN_FILE = "끄기_비밀.txt"


def split_host(host_header):
    """'127.0.0.1:29100' → ('127.0.0.1', 29100). 이상하면 ('', None)."""
    h = str(host_header or "").strip().lower()
    if not h or any(c in h for c in " /\\@?#"):
        return "", None
    if h.startswith("["):
        end = h.find("]")
        if end < 0:
            return "", None
        name, rest = h[1:end], h[end + 1:]
        if rest and not rest.startswith(":"):
            return "", None
        port = rest[1:]
    else:
        if h.count(":") > 1:
            return "", None
        name, _, port = h.partition(":")
    if port and not port.isdigit():
        return "", None
    return name.rstrip("."), (int(port) if port else None)


def ctype_main(ctype):
    return str(ctype or "").split(";")[0].strip().lower()


def _is_json(ct):
    return ct == "application/json" or (ct.startswith("application/") and ct.endswith("+json"))


def check(method, path, headers, allowed_names, port, binary_types=None):
    """요청 하나 검사 → None(통과) 또는 (상태코드, 이유). headers = 소문자 이름으로 get 되는 것(dict·Starlette Headers·http.server 메시지).
    allowed_names = 허용 Host 이름(소문자), port = 이 서버가 듣는 포트, binary_types = {경로: (허용 이진 형식…)}(끝이 '/' 면 그 종류 전부)."""
    host = headers.get("host")
    name, hport = split_host(host)
    if not name or name not in allowed_names or hport != int(port):
        return 403, f"허용 안 된 Host({str(host or '')[:80]!r})"
    m = str(method or "").upper()
    if m not in STATE_METHODS:
        return None
    origin = headers.get("origin")
    if origin is not None and str(origin).strip().lower() != "http://" + str(host).strip().lower():
        return 403, f"다른 원점에서 온 요청(Origin {str(origin)[:80]!r})"
    sfs = str(headers.get("sec-fetch-site") or "").strip().lower()
    if sfs and sfs not in ("same-origin", "none"):
        return 403, f"다른 사이트에서 온 요청(Sec-Fetch-Site {sfs})"
    ct = ctype_main(headers.get("content-type"))
    if _is_json(ct):
        return None
    for want in (binary_types or {}).get(path, ()):
        if ct == want or (want.endswith("/") and ct.startswith(want) and len(ct) > len(want)):
            return None
    return 415, f"받지 않는 형식(Content-Type {ct or '없음'!r})"


class LocalNames:
    """이 PC 의 이름·주소 + 설정의 허용 이름 — Host 검사용."""

    def __init__(self, extra=()):
        self.extra = {str(x).strip().lower().rstrip(".") for x in extra if str(x).strip()}
        self.names, self.t = set(), 0.0
        self.lock = threading.Lock()
        self.refresh(force=True)

    def refresh(self, force=False):
        with self.lock:
            if not force and time.time() - self.t < 10:
                return
            self.t = time.time()
            s = set(LOOP_NAMES) | self.extra
            try:
                hn = socket.gethostname()
                s |= {hn.lower(), socket.getfqdn().lower()}
                for a in socket.getaddrinfo(hn, None):
                    s.add(str(a[4][0]).split("%")[0].lower())
            except OSError:
                pass
            self.names = s

    def allowed(self, host_header):
        name, _ = split_host(host_header)
        if name and name not in self.names:
            self.refresh()
        return self.names


def shutdown_secret(root):
    """끄기 비밀값 — 없으면 만든다. 값은 화면·기록에 내보내지 않는다."""
    d = os.path.join(root, "비밀")
    path = os.path.join(d, SHUTDOWN_FILE)
    try:
        v = open(path, encoding="utf-8").read().strip()
        if len(v) >= 24:
            return v
    except OSError:
        pass
    os.makedirs(d, exist_ok=True)
    v = secrets.token_urlsafe(32)
    try:
        with open(path, "x", encoding="utf-8") as f:
            f.write(v)
    except FileExistsError:
        return open(path, encoding="utf-8").read().strip()
    return v


def same_secret(got, want):
    return bool(want) and hmac.compare_digest(str(got or "").encode("utf-8", "replace"), str(want).encode("utf-8"))
