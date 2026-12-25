"""시험용 켜기 — 본체를 그대로 켜되, 바깥(인터넷)으로 가는 요청을 가짜 바깥 서버(가짜바깥.py)로 돌린다.
  python 본체_가짜바깥.py <가짜 바깥 포트>
출고하는 본체 코드에는 시험용 갈고리가 없다. 여기서 이 프로세스의 통신 부품만 덧씌운다:
  · 이름 찾기(DNS): 가짜가 흉내 내는 이름은 공개 주소로 답하고, 그 밖의 바깥 이름은 '모름' → 시험 중에 진짜 인터넷으로 나가지 않는다.
  · httpx·urllib: 127.0.0.1 이 아닌 곳으로 가는 요청은 http://127.0.0.1:<포트>/<원래 호스트>/<경로> 로 바꾼다.
  · 메일(환경변수 GAJJA_MAIL 이 있을 때): 메일 서버로 가는 길 둘을 가짜 메일 서버로 바꾼다.
  · 기기 관문(환경변수 GAJJA_GATE 가 있을 때): 집 안 주소 대신 127.0.0.1 로만 열고 받는다(시험 중에 집 안 망으로 문을 열지 않음).
    GAJJA_GATE_AS(에뮬레이터 폰이 이 PC 를 보는 주소) · GAJJA_PC_NAME(지어낸 PC 이름)은 폰 앱 시험·그림용."""
import os
import socket
import sys
import urllib.parse
import urllib.request

import httpx

PORT = int(sys.argv[1])
SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)
sys.argv = [os.path.join(SRC, "구름_본체.py")]
KNOWN = ("search.naver.com", "m.place.naver.com", "search.danawa.com", "www.youtube.com", "api.open-meteo.com", "geocoding-api.open-meteo.com",
         "air-quality-api.open-meteo.com", "api.frankfurter.dev", "open.er-api.com")
LOCAL = ("127.0.0.1", "localhost", "::1")
PUBLIC_IP = ".".join(("93", "184", "216", "34"))


def known(host):
    return host in KNOWN or str(host).endswith(".example.kr")


_gai = socket.getaddrinfo


def fake_gai(host, port, *a, **k):
    h = host.decode() if isinstance(host, bytes) else str(host or "")
    if h in LOCAL or h.replace(".", "").isdigit() or ":" in h:
        return _gai(host, port, *a, **k)
    if known(h):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_IP, int(port or 0)))]
    raise socket.gaierror(11001, "시험: 모르는 바깥 이름")


socket.getaddrinfo = fake_gai
_send = httpx.AsyncHTTPTransport.handle_async_request


async def fake_send(self, request):
    host = request.url.host
    if host not in LOCAL:
        if not known(host):
            raise httpx.ConnectError("시험: 바깥으로 나가지 않음 — " + host)
        request.url = httpx.URL(f"http://127.0.0.1:{PORT}/{host}{request.url.raw_path.decode('ascii')}")
        request.headers["host"] = f"127.0.0.1:{PORT}"
    return await _send(self, request)


httpx.AsyncHTTPTransport.handle_async_request = fake_send
_open = urllib.request.urlopen


def fake_open(req, *a, **k):
    url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
    sp = urllib.parse.urlsplit(url)
    if sp.hostname not in LOCAL:
        if not known(sp.hostname):
            raise OSError("시험: 바깥으로 나가지 않음 — " + str(sp.hostname))
        new = f"http://127.0.0.1:{PORT}/{sp.hostname}{sp.path}" + ("?" + sp.query if sp.query else "")
        req = urllib.request.Request(new, headers=dict(req.header_items())) if isinstance(req, urllib.request.Request) else new
    return _open(req, *a, **k)


urllib.request.urlopen = fake_open

if os.environ.get("GAJJA_MAIL"):            # "IMAP 포트,SMTP 포트" — 메일은 가짜 메일 서버(가짜메일서버.py)로만 간다. 지어낸 메일 회사 한 줄을 표에 더함
    import imaplib
    import smtplib

    import 메일  # noqa: E402

    _ip, _sp = (int(x) for x in os.environ["GAJJA_MAIL"].split(","))
    메일.메일표["시험메일"] = {"이름": "가상 메일", "부르는말": ["가상 메일", "가상메일"], "도메인": ["mail.example"], "IMAP": ("imap.mail.example", 993),
                         "SMTP": ("smtp.mail.example", 465, "SSL"), "안내": "https://help.mail.example/app-password", "비번이름": "앱 비밀번호",
                         "준비": "먼저 가상 메일 사이트의 보안 설정에서 2단계 인증을 켜고 앱 비밀번호를 만들어 주세요(지어낸 메일 — 시험용)."}
    메일.잇기_imap = lambda host, port: imaplib.IMAP4("127.0.0.1", _ip, timeout=10)
    메일.잇기_smtp = lambda host, port, 방식: smtplib.SMTP("127.0.0.1", _sp, timeout=10)
    메일.보낸함기다림 = 0.5
    _안인가, _표시 = 메일.바깥곳, os.environ.get("GAJJA_BAKKAT_AI")   # 이 파일이 있는 동안만 '지금 AI 가 이 PC 밖(파일에 적힌 이름의 회사)'이라고 답함(읽기 전에 묻는지 보려고)

    def _밖인척(b, *a):
        if _표시 and os.path.isfile(_표시):
            name = open(_표시, encoding="utf-8").read().strip() or "가상 클라우드"
            return "종류:" + name, name
        return _안인가(b, *a)

    메일.바깥곳 = _밖인척

if os.environ.get("GAJJA_GATE"):       # 기기 관문 시험: 실제 집 안 주소로 열지 않고 이 PC 안(127.0.0.1)에서만 듣고 받는다
    import 기기관문  # noqa: E402

    기기관문.집안주소들 = lambda: ["127.0.0.1"]
    _집안 = 기기관문.집안주소인가
    기기관문.집안주소인가 = lambda ip: ip == "127.0.0.1" or _집안(ip)
    기기관문.테일상태 = lambda: {"깔림": False, "주소": ""}
    _as = os.environ.get("GAJJA_GATE_AS", "")   # 에뮬레이터 폰 시험: 폰에서는 이 PC 가 다른 주소로 보인다 → 연결 글과 받는 이름에 그 주소를 쓴다(듣는 곳은 그대로 127.0.0.1)
    if _as:
        _링크, _호스트 = 기기관문.관문.짝링크, 기기관문.관문._호스트맞나
        기기관문.관문.짝링크 = lambda self, code: _링크(self, code).replace("h=127.0.0.1", "h=" + _as)
        기기관문.관문._호스트맞나 = lambda self, scope: 기기관문._머리(scope, b"host").strip().lower() == f"{_as}:{self.port}" or _호스트(self, scope)
    if os.environ.get("GAJJA_PC_NAME"):         # 그림에 실제 PC 이름이 찍히지 않게 지어낸 이름을 쓴다
        socket.gethostname = lambda: os.environ["GAJJA_PC_NAME"]
    if os.environ.get("GAJJA_BRIDGE_OPEN"):    # 붙는 다리 시험: 브라우저를 여는 대신, 브라우저에 넘겼을 주소를 이 파일에 적는다(가짜 브라우저가 읽어 감)
        import 붙는다리  # noqa: E402

        def _열린주소적기(url):
            with open(os.environ["GAJJA_BRIDGE_OPEN"], "a", encoding="utf-8") as f:
                f.write(url + "\n")

        붙는다리.브라우저열기 = _열린주소적기

_site = None
if os.environ.get("GAJJA_SITE"):       # 사이트 일 시험: 이 PC 에 깔린 크롬 안에서 지어낸 사이트(*.example)만 대신 답한다(시험/지어낸사이트.py) — 바깥 접속 0
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import 지어낸사이트 as _site  # noqa: E402
    import 로그인창  # noqa: E402
    import 사이트연결  # noqa: E402
    import 크롬통로  # noqa: E402

    크롬통로.탭 = _site.시험탭
    사이트연결.사이트표["가상몰"] = dict(_site.시험곳)
    로그인창.로그인자리["가상몰"] = ("가상몰", "https://login.shop.example/")

import 구름_본체  # noqa: E402

if _site is not None:
    async def _site_state(request: 구름_본체.Request):
        if request.method == "POST":
            d = await request.json()
            if "쿠키" in d:
                _site.쿠키넣기["값"] = d["쿠키"]
            if d.get("비움"):
                del _site.요청[:]
        return {"ok": True, "크롬": 크롬통로.깔린크롬() is not None, "요청": [list(q) for q in _site.요청], "바깥": list(_site.바깥)}

    구름_본체.app.add_api_route("/api/_gajja/site", _site_state, methods=["GET", "POST"])
    _r = 구름_본체.app.router.routes
    _r.insert(0, _r.pop())          # 본체의 '아직 없는 기능' 받이보다 앞에 둠

구름_본체.main()
