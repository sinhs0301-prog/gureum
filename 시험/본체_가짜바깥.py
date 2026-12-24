"""시험용 켜기 — 본체를 그대로 켜되, 바깥(인터넷)으로 가는 요청을 가짜 바깥 서버(가짜바깥.py)로 돌린다.
  python 본체_가짜바깥.py <가짜 바깥 포트>
출고하는 본체 코드에는 시험용 갈고리가 없다. 여기서 이 프로세스의 통신 부품만 덧씌운다:
  · 이름 찾기(DNS): 가짜가 흉내 내는 이름은 공개 주소로 답하고, 그 밖의 바깥 이름은 '모름' → 시험 중에 진짜 인터넷으로 나가지 않는다.
  · httpx·urllib: 127.0.0.1 이 아닌 곳으로 가는 요청은 http://127.0.0.1:<포트>/<원래 호스트>/<경로> 로 바꾼다."""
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

import 구름_본체  # noqa: E402

구름_본체.main()
