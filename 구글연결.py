"""구글 로그인(데스크톱 앱 방식) — 이 PC 의 기본 브라우저로 구글 화면을 열고, 127.0.0.1 임의 포트로 돌아오게 한다(PKCE).
구름은 구글 비밀번호를 보지 않는다. 받은 새로 고침 토큰은 윈도우 계정으로 잠가(보호저장) 사용자 자료 폴더에만 둔다.
클라이언트(데스크톱 앱 유형) 값은 저장소에 없다:
  ① 설치 파일을 만들 때 넣는 파일(소스 옆 구글_클라이언트.json — 저장소에 올리지 않음)  ② 사용자가 직접 넣은 것(사용자 자료 폴더)
'연결됐는지'는 이 파일의 상태()만 답한다 — 화면·AI 가 지어내지 않게."""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import 보호저장
import 자리

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
CAL_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
SCOPES = "openid email " + CAL_SCOPE
_TOK = {"값": "", "까지": 0.0, "열쇠": ""}
_LOCK = threading.Lock()
끊을때 = []          # 연결을 끊을 때 부를 것(일정 기억 비우기 등)


class 닿지못함(RuntimeError):
    """구글에 닿지 못함(인터넷·구글 장애) — 로그인이 풀린 것과 다름."""


def _가짜():
    f = os.environ.get("GUREUM_FAKE_GOOGLE", "").rstrip("/")
    return f if f.startswith("http://127.0.0.1:") else ""


def _주소(url):
    """구글 주소. 시험할 때만 이 PC(127.0.0.1)의 가짜 구글로 바꿀 수 있음 — 다른 주소는 안 받음."""
    f = _가짜()
    if not f:
        return url
    return f + ("/auth" if url == AUTH_URL else "/revoke" if url == REVOKE_URL else "/token")


def _시험용열기(url):
    """가짜 구글(127.0.0.1)로 시험할 때만: 진짜 브라우저 창을 띄우지 않고 주소를 따라감."""
    import httpx
    if _가짜() and url.startswith(_가짜()):
        httpx.get(url, follow_redirects=True, timeout=10.0, trust_env=False)


def 달력주소():
    f = _가짜()
    return (f + "/calendar/v3") if f else "https://www.googleapis.com/calendar/v3"


def _비밀파일():
    return 자리.안("비밀", "구글.json")


def _읽기():
    try:
        d = 보호저장.읽기(_비밀파일())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _쓰기(d):
    return 보호저장.쓰기(_비밀파일(), d)


def 클라이언트():
    """→ (ID, 값) 또는 None. 사용자가 넣은 것이 먼저, 없으면 설치 파일에 든 것."""
    d = _읽기()
    if d.get("내_클라이언트_ID") and d.get("내_클라이언트_값"):
        return str(d["내_클라이언트_ID"]), str(d["내_클라이언트_값"])
    try:
        with open(os.path.join(자리.소스(), "구글_클라이언트.json"), encoding="utf-8") as f:
            j = json.load(f)
        if j.get("client_id") and j.get("client_secret"):
            return str(j["client_id"]), str(j["client_secret"])
    except (OSError, ValueError, AttributeError):
        pass
    return None


def 내클라이언트넣기(cid, sec):
    cid, sec = str(cid or "").strip(), str(sec or "").strip()
    if not re.fullmatch(r"[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com", cid) or not sec or len(sec) > 200:
        return "클라이언트 ID 와 비밀번호를 둘 다 넣어 주세요. ID 는 .apps.googleusercontent.com 으로 끝나요."
    d = _읽기()
    d.update({"내_클라이언트_ID": cid, "내_클라이언트_값": sec})
    return "" if _쓰기(d) == "보호" else "값을 잠가 저장하지 못했어요."


def 가린계정(email):
    name, _, dom = str(email or "").partition("@")
    return (name[:1] + "···@" + dom) if name and dom else ""       # 별표는 화면이 굵은 글씨 표시로 읽어서 가운뎃점으로


def 상태():
    """저장된 사실만 — {"연결": 참/거짓, "계정": 가린 이메일, "클라이언트": 값이 있나}."""
    d = _읽기()
    return {"연결": bool(d.get("새로고침")), "계정": 가린계정(d.get("계정")), "때": d.get("때") or "", "클라이언트": 클라이언트() is not None}


def _post(url, data, timeout=20):
    import httpx
    try:
        r = httpx.post(url, data=data, timeout=timeout, trust_env=bool(not _가짜()))
    except httpx.HTTPError as ex:
        raise 닿지못함("구글에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.") from ex
    if r.status_code >= 500:
        raise 닿지못함("구글이 잠시 답하지 않아요. 조금 뒤에 다시 해 주세요.")
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code >= 400:
        raise RuntimeError(str(j.get("error_description") or j.get("error") or f"구글이 거절함({r.status_code})"))
    return j


def _claims(tok):
    try:
        p = str(tok).split(".")[1]
        return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    except (IndexError, ValueError):
        return {}


def 로그인(open_browser=None, wait=300, cancel=None):
    """브라우저로 구글 로그인 → 가린 계정. 실패하면 RuntimeError(쉬운 말). 오래 걸리므로 일꾼 스레드에서 부를 것."""
    cl = 클라이언트()
    if cl is None:
        raise RuntimeError("이 판에는 구글 로그인에 필요한 값이 아직 들어 있지 않아요.")
    cid, sec = cl
    open_browser = open_browser or (_시험용열기 if _가짜() else webbrowser.open)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(16)
    got = {}
    done = threading.Event()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if (q.get("state") or [""])[0] == state:
                got.update({k: v[0] for k, v in q.items()})
                done.set()
            body = "<meta charset=utf-8><body style='font-family:sans-serif;padding:40px'>구름: 로그인이 끝났어요. 이 창은 닫아도 돼요.".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    redirect = f"http://127.0.0.1:{srv.server_address[1]}/"
    q = {"client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES, "state": state,
         "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"}
    try:
        open_browser(_주소(AUTH_URL) + "?" + urllib.parse.urlencode(q))
        end = time.time() + wait
        while not done.wait(0.5):
            if cancel is not None and cancel.is_set():
                raise RuntimeError("로그인을 그만뒀어요.")
            if time.time() > end:
                raise RuntimeError("로그인을 기다리다 시간이 지났어요. 다시 눌러 주세요.")
    finally:
        srv.shutdown()
        srv.server_close()
    if got.get("error") or not got.get("code"):
        raise RuntimeError("구글 로그인이 취소됐어요.")
    j = _post(_주소(TOKEN_URL), {"code": got["code"], "client_id": cid, "client_secret": sec, "redirect_uri": redirect,
                               "grant_type": "authorization_code", "code_verifier": verifier})
    if CAL_SCOPE not in str(j.get("scope") or "").split():
        raise RuntimeError("구글 화면에서 달력 칸에 체크하지 않았어요. 다시 눌러 체크한 뒤 계속해 주세요.")
    claims = _claims(j.get("id_token"))
    if claims.get("aud") != cid or not claims.get("email") or not j.get("refresh_token"):
        raise RuntimeError("구글이 준 로그인 정보가 이상해요. 다시 해 주세요.")
    with _LOCK:
        d = _읽기()
        d.update({"새로고침": j["refresh_token"], "계정": claims["email"], "때": time.strftime("%Y-%m-%d %H:%M")})
        if _쓰기(d) != "보호":
            raise RuntimeError("로그인 정보를 잠가 저장하지 못했어요.")
        _TOK.update(값="", 열쇠="")
    return 가린계정(claims["email"])


def 토큰():
    """달력을 부를 때 쓰는 짧은 토큰. 로그인이 없거나 풀렸으면 PermissionError, 구글에 못 닿으면 ConnectionError."""
    d = _읽기()
    rt = d.get("새로고침")
    cl = 클라이언트()
    if not rt or cl is None:
        raise PermissionError("구글 캘린더가 연결돼 있지 않아요.")
    if _TOK["열쇠"] == rt and time.time() < _TOK["까지"]:
        return _TOK["값"]
    try:
        j = _post(_주소(TOKEN_URL), {"client_id": cl[0], "client_secret": cl[1], "refresh_token": rt, "grant_type": "refresh_token"})
    except 닿지못함 as ex:
        raise ConnectionError(str(ex)) from ex
    except RuntimeError as ex:
        raise PermissionError("구글 로그인이 풀렸어요. 연결 카드에서 다시 로그인해 주세요.") from ex
    _TOK.update(값=j["access_token"], 까지=time.time() + max(60, int(j.get("expires_in") or 3600) - 120), 열쇠=rt)
    return _TOK["값"]


def 끊기():
    """이 PC 의 로그인 정보를 지우고 구글 쪽 허락도 거둠 → 사용자에게 보여 줄 말."""
    with _LOCK:
        d = _읽기()
        rt = d.pop("새로고침", None)
        d.pop("계정", None)
        d.pop("때", None)
        _쓰기(d)
        _TOK.update(값="", 열쇠="")
    for f in list(끊을때):
        try:
            f()
        except Exception:  # noqa: BLE001
            pass
    if not rt:
        return "구글 캘린더는 연결돼 있지 않았어요."

    def revoke():
        import httpx
        try:
            httpx.post(_주소(REVOKE_URL), data={"token": rt}, timeout=10.0, trust_env=bool(not _가짜()))
        except httpx.HTTPError:
            pass
    threading.Thread(target=revoke, daemon=True, name="google-revoke").start()
    return "구글 캘린더 연결을 끊었어요. 이 PC 에 있던 로그인 정보를 지우고 구글 쪽 허락도 거뒀어요."
