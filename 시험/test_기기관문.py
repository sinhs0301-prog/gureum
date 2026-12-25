"""기기 관문(기기관문.py) 시험 — 실제 TLS 로 이 PC 안에서만 돌린다(바깥 접속 0). 가짜 본체 + 가짜 기기(지문 고정)."""
import asyncio
import atexit
import hashlib
import http.client
import json
import os
import shutil
import socket
import ssl
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _임시(prefix):
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


os.environ["GUREUM_DATA"] = _임시("gureum_gate_")
import 기기관문  # noqa: E402

LO = "127.0.0.1"
P = {"n": 29150}


def 포트():
    P["n"] += 1
    return P["n"]


def ip(*o):
    return ".".join(str(x) for x in o)


def 가짜잠금(data, lock):                    # 시험용 '보호 저장소' — 뒤집어 놓기만 함(평문 그대로는 아님을 볼 수 있게)
    return (b"LOCK" + data[::-1]) if lock else (data[4:][::-1] if data.startswith(b"LOCK") else None)


def 다른PC잠금(data, lock):                 # 자료 폴더를 다른 PC(다른 윈도우 사용자)로 옮긴 경우 — 옛 잠금은 못 풀고, 새로 잠그기는 됨
    return (b"LCK2" + data[::-1]) if lock else (data[4:][::-1] if data.startswith(b"LCK2") else None)


def 못잠금(data, lock):
    return None


class 지문다름(Exception):
    pass


def 요청(port, method, path, body=None, headers=None, fp=None, host=None, timeout=10):
    """가짜 기기 — 인증서를 기관에 묻지 않고, 받은 인증서의 지문이 QR 로 받은 지문과 같을 때만 말을 건다."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    c = http.client.HTTPSConnection(LO, port, context=ctx, timeout=timeout)
    try:
        c.connect()
        got = hashlib.sha256(c.sock.getpeercert(True)).hexdigest()
        if fp is not None and got != fp:
            raise 지문다름(got)
        h = dict(headers or {})
        if host:
            h["Host"] = host
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        raw = r.read()
        try:
            return r.status, json.loads(raw.decode("utf-8"))
        except ValueError:
            return r.status, raw
    finally:
        c.close()


class 가짜본체:
    """본체 자리에 앉아, 관문이 무엇을 넘겼는지만 적는다."""

    def __init__(self):
        self.seen = []

    async def __call__(self, scope, receive, send):
        body = b""
        while True:
            m = await receive()
            body += m.get("body", b"")
            if not m.get("more_body"):
                break
        self.seen.append({"길": scope["path"], "방법": scope["method"], "머리": {k.decode(): v.decode("latin-1") for k, v in scope["headers"]},
                          "상대": scope["client"][0], "기기": scope.get("gureum_device"), "몸글": body.decode("utf-8", "replace")})
        out = json.dumps({"ok": True, "본체": True, "길": scope["path"]}, ensure_ascii=False).encode()
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": out})


def 세우기(folder, **kw):
    app, cards, asked = 가짜본체(), {}, []

    def 띄우기(이름, 종류, addr, run):
        c = {"id": "c%d" % (len(cards) + 1), "곳": "새 기기 붙이기:x", "끝남": False}
        cards[c["id"]] = c
        asked.append({"이름": 이름, "종류": 종류, "주소": addr, "run": run, "카드": c})
        return c

    kw.setdefault("주소들", lambda: [LO])
    kw.setdefault("상대허용", lambda a: a == LO)
    kw.setdefault("잠금", 가짜잠금)
    kw.setdefault("테일", lambda: {"깔림": False, "주소": ""})
    g = 기기관문.관문(app, 29100, folder, 포트(), 확인띄우기=띄우기, 카드찾기=cards.get,
                  대표PC카드=lambda c: str(c.get("곳", "")).startswith("새 기기 붙이기:"), 판="시험", **kw)
    g.기다림초 = 0.3
    return g, app, cards, asked


async def 붙이고(g, asked, name="가상 폰", kind="폰"):
    code = g.장부.새코드()
    st, r = await asyncio.to_thread(요청, g.port, "POST", "/gate/pair", {"code": code, "name": name, "kind": kind}, None, g.cert["지문"], f"{LO}:{g.port}")
    assert st == 200 and r["ok"], (st, r)
    await asked[-1]["run"]()
    asked[-1]["카드"]["끝남"] = True
    st, got = await asyncio.to_thread(요청, g.port, "POST", "/gate/pair/wait", {"대기": r["대기"]}, None, g.cert["지문"], f"{LO}:{g.port}")
    assert st == 200 and got["상태"] == "붙음", got
    return got, {"X-Gureum-Device": got["기기"], "X-Gureum-Token": got["열쇠"]}


# ---------------------------------------------------------------- 주소
def test_address_ranges():
    집 = [ip(10, 1, 2, 3), ip(172, 16, 0, 9), ip(172, 31, 255, 1), ip(192, 168, 1, 20)]
    밖 = [ip(8, 8, 8, 8), ip(172, 15, 0, 1), ip(172, 32, 0, 1), ip(192, 167, 1, 1), ip(169, 254, 1, 1), ip(127, 0, 0, 1), ip(100, 64, 0, 1), "::1", "", "이름"]
    assert all(기기관문.집안주소인가(a) for a in 집) and not any(기기관문.집안주소인가(a) for a in 밖)
    assert 기기관문.테일주소인가(ip(100, 64, 0, 1)) and 기기관문.테일주소인가(ip(100, 127, 255, 254))
    assert not any(기기관문.테일주소인가(a) for a in (ip(100, 63, 0, 1), ip(100, 128, 0, 1), ip(10, 0, 0, 1), "fd7a::1"))
    assert all(기기관문.집안주소인가(a) for a in 기기관문.집안주소들())            # 이 PC 에서 찾은 것은 전부 집 안 주소뿐
    t = 기기관문.테일상태()
    assert set(t) == {"깔림", "주소"} and (not t["주소"] or 기기관문.테일주소인가(t["주소"]))


# ---------------------------------------------------------------- 인증서
def test_cert_is_locked_or_not_made():
    d = _임시("gureum_gate_c_")
    try:
        기기관문.인증서(d, 못잠금)
        raise AssertionError("잠그지 못하는데 만들었음")
    except 기기관문.잠글수없음:
        pass
    assert os.listdir(d) == [], os.listdir(d)                                     # 잠그지 못하면 아무것도 남기지 않음(평문 열쇠 없음)
    a = 기기관문.인증서(d, 가짜잠금)
    key = open(a["key"], "rb").read()
    assert a["새로"] and b"ENCRYPTED PRIVATE KEY" in key and len(a["지문"]) == 64
    pwf = open(os.path.join(d, "관문암호.잠금"), "rb").read()
    assert a["암호"].encode() not in pwf and a["암호"].encode() not in key           # 암호는 잠근 꼴로만 파일에 있음
    b = 기기관문.인증서(d, 가짜잠금)
    assert not b["새로"] and b["지문"] == a["지문"] and b["암호"] == a["암호"]
    c = 기기관문.인증서(d, 다른PC잠금)   # 다른 PC 로 옮겨 풀 수 없게 된 경우 → 새로 만듦(옛 열쇠를 평문으로 살리지 않음)
    assert c["새로"] and c["지문"] != a["지문"]


# ---------------------------------------------------------------- 장부
def test_pairing_code_once_and_lockout():
    t = {"now": 1000.0}
    j = 기기관문.장부(_임시("gureum_gate_j_"), now=lambda: t["now"])
    code = j.새코드()
    assert len(code) == 8 and code.isdigit()
    assert not j.코드맞나("0" * 8 if code != "0" * 8 else "1" * 8) and j.코드맞나(code[:4] + " " + code[4:]) and not j.코드맞나(code)   # 한 번만
    old = j.새코드()
    new = j.새코드()
    assert not j.코드맞나(old) or old == new                                        # 새로 띄우면 앞의 것은 못 씀
    j.새코드()
    t["now"] += 기기관문.코드수명 + 1
    assert j.code is not None and not j.코드맞나("12345678") and j.code is None      # 시간이 지나면 못 씀
    a = ip(192, 168, 1, 20)
    for _ in range(4):
        j.틀림(a, 짝짓기=True)
    assert not j.잠겼나(a)
    j.틀림(a, 짝짓기=True)
    assert j.잠겼나(a)
    t["now"] += 31
    assert not j.잠겼나(a)
    j.틀림(a)
    t["now"] += 31
    assert j.잠겼나(a)                                                             # 두 배씩 늘어남(60초)
    t["now"] += 30
    assert not j.잠겼나(a)
    for _ in range(40):
        j.틀림(a)
    t["now"] += 3599
    assert j.잠겼나(a)
    t["now"] += 2
    assert not j.잠겼나(a)                                                          # 최대 1시간
    assert not j.짝짓기잠김()
    for i in range(30):
        j.틀림(ip(10, 0, 0, i + 1), 짝짓기=True)
    assert j.짝짓기잠김()
    t["now"] += 901
    assert not j.짝짓기잠김()


def test_device_key_only_as_hash_and_given_once():
    d = _임시("gureum_gate_k_")
    j = 기기관문.장부(d)
    w = j.기다림넣기("가상 폰", "폰", ip(192, 168, 1, 20))
    assert j.받아가기(w) == ("기다림", None) and j.목록() == []                      # [붙이기] 전에는 기기가 생기지 않음
    did = j.붙이기(w)
    assert did and j.붙이기(w) == ""                                               # 두 번 붙지 않음
    st, got = j.받아가기(w)
    assert st == "붙음" and got["기기"] == did and len(got["열쇠"]) >= 40
    assert j.받아가기(w) == ("없음", None)                                          # 열쇠는 한 번만 나감
    raw = open(os.path.join(d, "기기.json"), encoding="utf-8").read()
    assert got["열쇠"] not in raw and hashlib.sha256(got["열쇠"].encode()).hexdigest() in raw
    assert j.확인(did, got["열쇠"]) and not j.확인(did, got["열쇠"] + "x") and not j.확인("dffffffffffff", got["열쇠"]) and not j.확인(did, "")
    j2 = 기기관문.장부(d)                                                           # 다시 켜도 그대로
    assert j2.확인(did, got["열쇠"]) and j2.목록()[0]["권한"] == "확인"
    assert j2.권한바꾸기(did, "보기") and not j2.권한바꾸기(did, "주인") and j2.목록()[0]["권한"] == "보기"
    assert j2.지우기(did) and not j2.확인(did, got["열쇠"]) and not j2.지우기(did)
    w2 = j.기다림넣기("가상 폰", "폰", ip(192, 168, 1, 20))
    j.wait[w2]["상태"] = "거절"
    assert j.붙이기(w2) == ""


# ---------------------------------------------------------------- 길 표
def test_route_table():
    go = 기기관문.갈수있나
    for p in ("/", "/ui/index.html", "/api/status", "/api/textchat/events", "/api/sync/history", "/api/kbs/cards"):
        assert all(go("GET", p, k)[0] for k in 기기관문.권한들), p
    for p in ("/api/textchat/send", "/api/sync/send", "/api/attach"):
        assert go("POST", p, "보기") == (False, "권한") and go("POST", p, "대화")[0] and go("POST", p, "확인")[0], p
    assert go("POST", "/api/kbs/card/act", "대화") == (False, "권한") and go("POST", "/api/kbs/card/act", "확인")[0]
    대표PC = [("POST", "/api/brains/save"), ("POST", "/api/brains/delete"), ("POST", "/api/brains/test"), ("POST", "/api/ui"), ("POST", "/api/shutdown"),
            ("POST", "/api/phone/qr"), ("GET", "/api/phone/devices"), ("POST", "/api/phone/remove"), ("POST", "/api/gate/set"), ("POST", "/api/gate/perm"),
            ("GET", "/api/gate/state"), ("POST", "/api/kbs/connect"), ("POST", "/api/kbs/profile/delete"), ("POST", "/api/kbs/logins/delete"),
            ("POST", "/api/memory/delete"), ("POST", "/api/memory/add"), ("POST", "/api/workpc/start"), ("POST", "/api/workpc/delete"),
            ("POST", "/api/loginwin/open"), ("POST", "/api/loginwin/input"), ("GET", "/api/loginwin/frame"), ("POST", "/api/jobs/open"),
            ("DELETE", "/api/textchat/send"), ("PUT", "/"), ("GET", "/gate/secret"), ("GET", "/api/없는길")]
    for m, p in 대표PC:
        assert go(m, p, "확인") == (False, "대표PC"), (m, p)
    for p in ("/ui/../구름_본체.py", "/ui/..\\x", "/ui//x", "/ui/a\x00b"):
        assert go("GET", p, "확인") == (False, "길"), p


# ---------------------------------------------------------------- 끝에서 끝(실제 TLS)
def test_gate_end_to_end():
    async def run():
        g, app, cards, asked = 세우기(_임시("gureum_gate_e_"))
        r = await g.켜기()
        assert r["ok"] and g.listening == [LO], (r, g.listening)
        try:
            fp, host = g.cert["지문"], f"{LO}:{g.port}"
            req = lambda *a, **k: asyncio.to_thread(요청, g.port, *a, **{"fp": fp, "host": host, **k})   # noqa: E731
            assert [s.getsockname()[0] for s in g.socks] == [LO]          # 정한 주소로만 들음(모든 주소로 열지 않음)
            lan = [a for a in 기기관문.집안주소들()]
            if lan:
                s = socket.socket()
                s.settimeout(2)
                assert s.connect_ex((lan[0], g.port)) != 0, "듣기로 하지 않은 주소에서도 열려 있음"
                s.close()
            try:
                await asyncio.to_thread(요청, g.port, "GET", "/", None, None, "0" * 64, host)
                raise AssertionError("지문이 다른데 말을 걺")
            except 지문다름:
                pass
            # 붙기 전: 아무것도 본체로 가지 않음
            st, r = await req("GET", "/")
            assert st == 401 and r["까닭"] == "안붙음"
            st, r = await req("GET", "/api/status", headers={"X-Gureum-Device": "d000000000000", "X-Gureum-Token": "x" * 40})
            assert st == 401
            st, r = await req("GET", "/", host="example.com")
            assert st == 403
            st, r = await req("GET", "/", host=f"{LO}:{g.port + 1}")
            assert st == 403
            assert app.seen == []
            # 짝짓기: 틀린 코드 · 맞는 코드 · 대표 PC 가 누르기 전
            g.장부.새코드()
            st, r = await req("POST", "/gate/pair", {"code": "00000000", "name": "x"})
            assert st == 403 and r["까닭"] == "코드" and asked == []
            code = g.장부.새코드()
            st, r = await req("POST", "/gate/pair", {"code": code, "name": "가상 <b>폰</b>\n", "kind": "이상한것"})
            assert st == 200 and r["ok"] and len(asked) == 1 and asked[0]["이름"] == "가상 b폰/b" and asked[0]["종류"] == "폰" and asked[0]["주소"] == LO
            st, w = await req("POST", "/gate/pair/wait", {"대기": r["대기"]})
            assert w == {"ok": True, "상태": "기다림"} and g.장부.목록() == []
            st, r2 = await req("POST", "/gate/pair", {"code": code, "name": "두 번째"})
            assert st == 403 and len(asked) == 1                                                        # 코드는 한 번만
            await asked[0]["run"]()
            asked[0]["카드"]["끝남"] = True
            st, got = await req("POST", "/gate/pair/wait", {"대기": r["대기"]})
            assert got["상태"] == "붙음" and got["지문"] == fp and got["주소들"] == [LO] and got["포트"] == g.port
            st, again = await req("POST", "/gate/pair/wait", {"대기": r["대기"]})
            assert again["상태"] == "없음" and "열쇠" not in again                                       # 열쇠는 한 번만 나감
            me = {"X-Gureum-Device": got["기기"], "X-Gureum-Token": got["열쇠"]}
            # 붙은 뒤
            st, h = await req("GET", "/gate/hello", headers=me)
            assert st == 200 and h["주소들"] == [LO] and h["권한"] == "확인" and h["이름"] == "가상 b폰/b" and "열쇠" not in h
            st, r = await req("GET", "/api/status", headers={**me, "Cookie": "a=b", "X-Forwarded-For": ip(8, 8, 8, 8)})
            assert app.seen, (st, r)
            s = app.seen[-1]
            assert st == 200 and r["본체"] and s["머리"]["host"] == f"{LO}:29100" and s["상대"] == LO and s["기기"]["이름"] == "가상 b폰/b"
            assert not any(k in s["머리"] for k in ("x-gureum-token", "x-gureum-device", "cookie", "origin", "x-forwarded-for")) and got["열쇠"] not in json.dumps(s, ensure_ascii=False)
            st, r = await req("GET", "/api/status", headers={"Cookie": f"other=1; {기기관문.쿠키이름}={got['기기']}.{got['열쇠']}"})
            assert st == 200 and r["본체"]                                                              # 화면(웹뷰)은 쿠키로
            n = len(app.seen)
            for m, p, b in (("POST", "/api/brains/save", {"종류": "로컬"}), ("POST", "/api/shutdown", {}), ("POST", "/api/phone/qr", {}), ("POST", "/api/gate/perm", {"device": got["기기"], "권한": "확인"}),
                            ("POST", "/api/kbs/connect", {"id": "네이버메일"}), ("GET", "/api/phone/devices", None), ("POST", "/api/ui", {"두뇌": "x"})):
                st, r = await req(m, p, b, headers=me)
                assert st == 403 and r.get("대표PC만") is True, (m, p, st, r)
            st, r = await req("POST", "/api/kbs/card/act", {"id": "k1", "동작": "로그인", "아이디": "a", "비번": "b"}, headers=me)
            assert st == 403 and r.get("대표PC만") is True                                               # 값(비밀번호·열쇠) 넣기는 대표 PC 에서만
            cards["k9"] = {"id": "k9", "곳": "새 기기 붙이기:zz", "끝남": False}
            st, r = await req("POST", "/api/kbs/card/act", {"id": "k9", "동작": "답", "허락": True}, headers=me)
            assert st == 403 and r.get("대표PC만") is True                                               # 새 기기 붙이기는 붙은 기기에서 못 누름
            st, r = await req("POST", "/api/kbs/card/act", {"id": "k9", "동작": "그만"}, headers=me)
            assert st == 403 and r.get("대표PC만") is True                                               # 닫지도 못함(남이 붙는 것을 폰에서 막아 버리지 못하게)
            assert len(app.seen) == n, app.seen[n:]
            cards["k2"] = {"id": "k2", "곳": "메일 보내기:ab", "끝남": False}
            st, r = await req("POST", "/api/kbs/card/act", {"id": "k2", "동작": "답", "허락": True}, headers=me)
            assert st == 200 and json.loads(app.seen[-1]["몸글"]) == {"id": "k2", "동작": "답", "허락": True}
            st, r = await req("POST", "/api/textchat/send", {"text": "안녕", "시험키": "몰래"}, headers=me)
            assert st == 200 and json.loads(app.seen[-1]["몸글"]) == {"text": "안녕"} and app.seen[-1]["머리"]["content-type"] == "application/json"
            n = len(app.seen)
            st, r = await req("POST", "/api/textchat/send", {"text": "안녕"}, headers={**me, "Origin": "https://nappeun.example"})
            assert st == 403 and len(app.seen) == n                                                     # 다른 사이트가 시킨 요청
            st, r = await req("POST", "/api/textchat/send", {"text": "안녕"}, headers={**me, "Origin": "https://" + host})
            assert st == 200
            # 권한
            g.장부.권한바꾸기(got["기기"], "보기")
            n = len(app.seen)
            st, r = await req("POST", "/api/textchat/send", {"text": "안녕"}, headers=me)
            assert st == 403 and r["까닭"] == "권한" and len(app.seen) == n
            st, r = await req("GET", "/api/sync/history", headers=me)
            assert st == 200
            g.장부.권한바꾸기(got["기기"], "대화")
            st, r = await req("POST", "/api/kbs/card/act", {"id": "k2", "동작": "답", "허락": True}, headers=me)
            assert st == 403 and r["까닭"] == "권한"
            # 끊기
            assert g.장부.지우기(got["기기"])
            st, r = await req("GET", "/api/status", headers=me)
            assert st == 401 and r["까닭"] == "안붙음"
            # 대표 PC 에서 [거절]
            code = g.장부.새코드()
            st, r = await req("POST", "/gate/pair", {"code": code, "name": "남의 폰"})
            asked[-1]["카드"]["끝남"] = True
            st, w = await req("POST", "/gate/pair/wait", {"대기": r["대기"]})
            assert w["상태"] == "거절" and g.장부.목록() == [] and "열쇠" not in w
            # 틀린 열쇠를 여러 번 → 그 주소 잠금
            for _ in range(5):
                await req("GET", "/api/status", headers={"X-Gureum-Device": "d000000000000", "X-Gureum-Token": "y" * 40})
            st, r = await req("GET", "/api/status", headers=me)
            assert st == 429 and r["까닭"] == "잠김"
        finally:
            await g.끄기()
        s = socket.socket()
        s.settimeout(2)
        assert s.connect_ex((LO, g.port)) != 0                                                          # 끄면 듣지 않음
        s.close()
    asyncio.run(run())


def test_news_only_count_and_short_titles_for_paired_devices():
    """폰의 '새 소식 알림'이 묻는 길: 붙은 기기만 · 건수와 짧은 제목만 · 본 것 뒤만 · 본체로 넘기지 않음 · 찾다가 탈이 나도 0건으로"""
    async def run():
        news = [{"번호": 1000, "제목": "확인을 기다려요 · 메일 보내기"}, {"번호": 3000, "제목": "시킨 일의 답이 왔어요"}, {"번호": 2000, "제목": "가" * 90}]
        asked_for = []

        def 찾기(dev, after):
            asked_for.append((dev["이름"], after))
            if after == 77:
                raise RuntimeError("탈")
            return list(news)                    # 걸러 주지 않는 찾기여도 관문이 '뒤'만 남긴다

        g, app, cards, asked = 세우기(_임시("gureum_gate_n_"), 소식찾기=찾기, now=lambda: 5.0)
        assert (await g.켜기())["ok"]
        try:
            fp, host = g.cert["지문"], f"{LO}:{g.port}"
            req = lambda *a, **k: asyncio.to_thread(요청, g.port, *a, **{"fp": fp, "host": host, **k})   # noqa: E731
            st, r = await req("GET", "/gate/news?after=0")
            assert st == 401 and not asked_for, (st, r)                                              # 안 붙은 기기는 못 물음
            got, me = await 붙이고(g, asked)
            n_seen = len(app.seen)
            st, r = await req("GET", "/gate/news?after=0", headers=me)
            assert st == 200 and r["개수"] == 3 and r["끝"] == 3000 and r["때"] == 5000, r
            assert r["제목"] == ["확인을 기다려요 · 메일 보내기", "가" * 40, "시킨 일의 답이 왔어요"] and set(r) == {"ok", "때", "끝", "개수", "제목"}, r
            st, r = await req("GET", "/gate/news?after=2000", headers=me)
            assert r["개수"] == 1 and r["끝"] == 3000 and r["제목"] == ["시킨 일의 답이 왔어요"], r
            st, r = await req("GET", "/gate/news?after=3000", headers=me)
            assert st == 200 and r["개수"] == 0 and r["끝"] == 3000 and r["제목"] == [], r               # 같은 소식을 두 번 주지 않음
            st, r = await req("GET", "/gate/news?after=77", headers=me)
            assert st == 200 and r["개수"] == 0 and r["끝"] == 77, r                                    # 찾다가 탈이 나도 조용히 0건
            st, r = await req("GET", "/gate/news?after=abc", headers=me)
            assert st == 200 and r["개수"] == 3, r
            assert asked_for[0] == ("가상 폰", 0) and len(app.seen) == n_seen                           # 본체로 넘어간 요청 0
            st, r = await req("POST", "/gate/news", {}, headers=me)
            assert st == 403, (st, r)
            st, r = await req("GET", "/gate/hello", headers=me)
            assert r["때"] == 5000
            g.장부.지우기(got["기기"])
            st, r = await req("GET", "/gate/news?after=0", headers=me)
            assert st == 401, (st, r)                                                                # 끊은 기기는 못 물음
        finally:
            await g.끄기()
    asyncio.run(run())


def test_refuses_peers_outside_home():
    async def run():
        g, app, cards, asked = 세우기(_임시("gureum_gate_p_"), 상대허용=lambda a: False)
        await g.켜기()
        try:
            code = g.장부.새코드()
            st, r = await asyncio.to_thread(요청, g.port, "POST", "/gate/pair", {"code": code, "name": "x"}, None, g.cert["지문"], f"{LO}:{g.port}")
            assert st == 403 and asked == [] and app.seen == [] and g.장부.코드맞나(code)                    # 집 밖 주소에서 온 것은 코드를 보지도 않음
        finally:
            await g.끄기()
        g2 = 기기관문.관문(가짜본체(), 29100, _임시("gureum_gate_q_"), 포트(), 잠금=가짜잠금, 테일=lambda: {"깔림": True, "주소": ip(100, 101, 1, 2)})
        assert g2._상대괜찮나(ip(192, 168, 1, 20)) and not g2._상대괜찮나(ip(100, 101, 1, 3)) and not g2._상대괜찮나(ip(8, 8, 8, 8)) and not g2._상대괜찮나(LO)
        g2.tail = g2.테일()
        assert ip(100, 101, 1, 2) not in g2.원하는주소()                                                  # '밖에서 쓰기'를 켜기 전에는 테일스케일 주소로 듣지 않음
        g2.장부.d["밖에서"] = True
        assert g2._상대괜찮나(ip(100, 101, 1, 3)) and not g2._상대괜찮나(ip(8, 8, 8, 8)) and g2.원하는주소()[-1] == ip(100, 101, 1, 2)
    asyncio.run(run())


def test_address_change_reopens_but_no_flapping():
    async def run():
        addrs = {"v": [LO, ip(203, 0, 113, 7)]}                                    # 둘째는 이 PC 에 없는 주소 → 열지 못함
        g, app, cards, asked = 세우기(_임시("gureum_gate_a_"), 주소들=lambda: list(addrs["v"]))
        await g.켜기()
        try:
            assert g.listening == [LO] and g.오류 == ""                              # 열 수 있는 주소만 엶
            srv = g.server
            await g._열기()
            assert g.server is srv                                                   # 못 연 주소가 있어도 되풀이해 닫았다 열지 않음(붙어 있는 기기가 끊기지 않게)
            got, me = await 붙이고(g, asked)
            addrs["v"] = [LO]
            await g._열기()                                                          # 주소 목록이 바뀌면 다시 엶 — 붙은 기기는 그대로
            assert g.server is not srv and g.listening == [LO]
            st, h = await asyncio.to_thread(요청, g.port, "GET", "/gate/hello", None, me, g.cert["지문"], f"{LO}:{g.port}")
            assert st == 200 and h["주소들"] == [LO]
            addrs["v"] = []
            await g._열기()
            assert g.listening == [] and "공유기" in g.오류                            # 집 안 망에 이어져 있지 않으면 그렇다고 알림
        finally:
            await g.끄기()
    asyncio.run(run())


def test_cannot_lock_means_off():
    async def run():
        d = _임시("gureum_gate_n_")
        g, app, cards, asked = 세우기(d, 잠금=못잠금)
        r = await g.켜기()
        assert not r["ok"] and "잠글 수 없" in r["오류"] and g.listening == [] and g.server is None
        assert not any(n.endswith((".key", ".crt")) for n in os.listdir(d))
    asyncio.run(run())


def test_restart_keeps_devices_and_new_cert_drops_them():
    async def run():
        d = _임시("gureum_gate_r_")
        g, app, cards, asked = 세우기(d)
        await g.켜기()
        got, me = await 붙이고(g, asked)
        fp, port = g.cert["지문"], g.port
        await g.끄기(기억=False)
        g2, app2, _c, _a = 세우기(d)
        await g2.시작()                                                                                 # 켜 둔 채 본체를 껐다 켜면 다시 열림 · 같은 포트 · 같은 지문
        try:
            assert g2.listening == [LO] and g2.port == port and g2.cert["지문"] == fp
            st, r = await asyncio.to_thread(요청, port, "GET", "/api/status", None, me, fp, f"{LO}:{port}")
            assert st == 200
        finally:
            await g2.끄기(기억=False)
        g3, _app, _c, _a = 세우기(d, 잠금=다른PC잠금)       # 자료 폴더를 다른 PC 로 옮긴 경우
        await g3.시작()
        try:
            assert g3.cert["새로"] and g3.cert["지문"] != fp and g3.장부.목록() == []                       # 옛 기기는 다시 붙여야 함
        finally:
            await g3.끄기()
    asyncio.run(run())


if __name__ == "__main__":
    bad = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("통과", name)
            except Exception as e:  # noqa: BLE001
                bad += 1
                import traceback
                traceback.print_exc()
                print("실패", name, type(e).__name__, str(e)[:300])
    print("실패", bad)
    sys.exit(1 if bad else 0)
