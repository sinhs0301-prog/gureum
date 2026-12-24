"""붙는 다리(붙는다리.py) 시험 — 대표 PC 의 문(기기 관문)과 다른 PC 의 다리를 한 프로그램 안에서 실제 TLS 로 잇는다(전부 127.0.0.1, 바깥 접속 0)."""
import asyncio
import http.client
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_기기관문 as G  # noqa: E402  (가짜 본체·가짜 잠금·임시 폴더를 같이 씀)
import 기기관문  # noqa: E402
import 붙는다리  # noqa: E402

LO, ip, _임시 = G.LO, G.ip, G._임시
BP = {"n": 29170}


def 브(port, method, path, body=None, headers=None, cookie=None, host=None):
    """가짜 브라우저 — 다리(127.0.0.1)에 말을 건다 → (상태, 머리, 글)"""
    c = http.client.HTTPConnection(LO, port, timeout=20)
    try:
        h = {"Host": host or f"127.0.0.1:{port}", **(headers or {})}
        if cookie:
            h["Cookie"] = cookie
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read().decode("utf-8", "replace")
    finally:
        c.close()


def 다리세우기(folder=None, **kw):
    opened = []
    BP["n"] += 10
    kw.setdefault("잠금", G.가짜잠금)
    b = 붙는다리.다리(folder or _임시("gureum_bridge_"), BP["n"], 이PC이름="가상 노트북", 열기=opened.append, 주소허용=lambda a: a == LO, **kw)
    return b, opened


async def 붙이고(g, asked, b, 누르기=True):
    r = await b.짝짓기(g.짝링크(g.장부.새코드()))
    assert r["ok"] and r["상태"] == "기다림", r
    if 누르기:
        await asked[-1]["run"]()
    asked[-1]["카드"]["끝남"] = True
    for _ in range(100):
        if b.짝["상태"] != "기다림":
            break
        await asyncio.sleep(0.1)
    return b.짝


async def 창열기(b, opened):
    """구름이 브라우저에 넘긴 '한 번 쓰는 표' 주소를 가짜 브라우저가 연다 → 쿠키"""
    r = await b.화면열기()
    assert r == {"ok": True}, r                                                    # 표는 답으로 돌려주지 않음
    url = opened[-1]
    st, h, _t = await asyncio.to_thread(브, b.port, "GET", url.split(str(b.port), 1)[1])
    assert st == 303 and h["location"] == "/" and "HttpOnly" in h["set-cookie"] and "SameSite=Strict" in h["set-cookie"], (st, h)
    return h["set-cookie"].split(";")[0], url


def test_link_must_be_home_address():
    fp, ok = "a" * 64, lambda a: a == LO      # noqa: E731
    good = f"gureum://pair?v=2&h={LO}&p=29190&c=12345678&f={fp}&n=PC"
    p = 붙는다리.링크풀기(good, ok)
    assert p["주소들"] == [LO] and p["포트"] == 29190 and p["코드"] == "12345678" and p["지문"] == fp
    home = 붙는다리.링크풀기(good.replace(LO, ip(192, 168, 1, 20) + "," + ip(100, 100, 1, 2)))     # 기본: 집 안 주소·테일스케일 주소만
    assert len(home["주소들"]) == 2
    bad = [good.replace("gureum://", "https://"), good.replace("v=2", "v=1"), good.replace(LO, ip(8, 8, 8, 8)), good.replace(LO, "nappeun.example"),
           good.replace(LO, LO + "," + ip(8, 8, 8, 8)), good.replace("p=29190", "p=80"), good.replace("c=12345678", "c=1234"), good.replace(fp, "z" * 64), good.replace(fp, "a" * 10), "", "아무 글"]
    for x in bad:
        try:
            붙는다리.링크풀기(x, ok if LO in x and ip(8, 8, 8, 8) not in x else None)
            raise AssertionError("받으면 안 되는 연결 글: " + x[:60])
        except ValueError:
            pass
    try:
        붙는다리.링크풀기(good)                                                     # 기본 규칙으로는 127.0.0.1 도 집 안 주소가 아님
        raise AssertionError("기본 규칙이 느슨함")
    except ValueError:
        pass


def test_pair_bridge_and_local_guards():
    async def run():
        g, app, cards, asked = G.세우기(_임시("gureum_gate_b1_"))
        await g.켜기()
        b, opened = 다리세우기()
        try:
            # 지문이 다른 연결 글 → 아무것도 보내지 않음
            link = g.짝링크(g.장부.새코드())
            r = await b.짝짓기(link.replace(g.cert["지문"], "0" * 64))
            assert not r["ok"] and r["까닭"] == "지문다름" and asked == [] and b.연결 is None and b.server is None, r
            assert g.장부.code is not None                                           # 코드도 쓰이지 않았음
            # 대표 PC 에서 [거절]
            짝 = await 붙이고(g, asked, b, 누르기=False)
            assert 짝["상태"] == "거절" and b.연결 is None and not os.path.exists(b.keypath)
            # 붙이기
            짝 = await 붙이고(g, asked, b)
            assert 짝["상태"] == "붙음" and asked[-1]["이름"] == "가상 노트북" and asked[-1]["종류"] == "PC" and b.server is not None
            assert [(d["이름"], d["종류"]) for d in g.장부.목록()] == [("가상 노트북", "PC")]
            saved = open(b.path, encoding="utf-8").read() + open(b.keypath, "rb").read().decode("latin-1")
            assert b.token and b.token not in saved and "BEGIN CERTIFICATE" in saved                  # 열쇠는 잠근 꼴로만
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/")
            assert st == 403                                                                          # 듣기는 127.0.0.1 하나
            for a in 기기관문.집안주소들()[:1]:
                k = __import__("socket").socket()
                k.settimeout(2)
                assert k.connect_ex((a, b.port)) != 0, "다리가 집 안 주소에서도 열려 있음"
                k.close()
            # 표 없이는 아무것도 안 됨(이 PC 의 다른 프로그램·다른 웹 페이지)
            n = len(app.seen)
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/", None, {"Accept": "text/html"})
            assert st == 403 and "대표 PC 화면 열기" in t
            st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/textchat/send", {"text": "몰래"})
            assert st == 403 and json.loads(t)["까닭"] == "표없음"
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/api/status", None, None, f"{붙는다리.쿠키이름}=" + "x" * 43)
            assert st == 403
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/_open?t=" + "y" * 32)
            assert st == 403 and "set-cookie" not in h
            assert len(app.seen) == n
            # 구름이 연 창만 됨 · 표는 한 번만
            ck, url = await 창열기(b, opened)
            st, h, t = await asyncio.to_thread(브, b.port, "GET", url.split(str(b.port), 1)[1])
            assert st == 403 and "set-cookie" not in h                                               # 같은 표를 다시 쓰지 못함
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/api/status?x=1", None, {"X-Gureum-Token": "가로채기".encode().hex(), "Cookie2": "a"}, ck)
            s = app.seen[-1]
            assert st == 200 and json.loads(t)["본체"] and s["기기"]["이름"] == "가상 노트북" and s["기기"]["종류"] == "PC" and s["길"] == "/api/status"
            assert b.token not in t and b.token not in json.dumps(h) and "set-cookie" not in h          # 열쇠는 브라우저 쪽으로 나가지 않음
            st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/textchat/send", {"text": "안녕"}, None, ck)
            assert st == 200 and json.loads(app.seen[-1]["몸글"]) == {"text": "안녕"}
            n = len(app.seen)
            st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/textchat/send", {"text": "안녕"}, {"Origin": "https://nappeun.example"}, ck)
            assert st == 403
            st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/textchat/send", {"text": "안녕"}, {"Origin": f"http://127.0.0.1:{b.port + 1}"}, ck)
            assert st == 403                                                                          # 이 PC 의 다른 포트에서 띄운 페이지
            st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/textchat/send", {"text": "안녕"}, {"Sec-Fetch-Site": "cross-site"}, ck)
            assert st == 403
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/api/status", None, None, ck, "nappeun.example")
            assert st == 403                                                                          # 이름 바꿔치기(DNS)
            assert len(app.seen) == n
            st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/brains/save", {"종류": "로컬"}, None, ck)
            assert st == 403 and json.loads(t).get("대표PC만") is True                                  # 대표 PC 에서만 되는 일은 다리로도 못 함
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/gate/hello", None, None, ck)
            assert st == 200 and json.loads(t)["PC"] and b.token not in t
            # 대표 PC 에서 끊으면
            g.장부.지우기(b.연결["기기"])
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/", None, {"Accept": "text/html"}, ck)
            assert st == 401 and "끊었어요" in t
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/gate/hello", None, None, ck)
            assert st == 502 and json.loads(t)["까닭"] == "끊김"
            # 이 PC 에서 연결 지우기
            assert (await b.잊기()) == {"ok": True} and b.server is None and not os.path.exists(b.path) and not os.path.exists(b.keypath)
        finally:
            await b.끄기()
            await g.끄기()
    asyncio.run(run())


def test_main_pc_off_then_back_and_wrong_cert():
    async def run():
        d = _임시("gureum_gate_b2_")
        g, app, cards, asked = G.세우기(d)
        await g.켜기()
        b, opened = 다리세우기()
        try:
            assert (await 붙이고(g, asked, b))["상태"] == "붙음"
            ck, _u = await 창열기(b, opened)
            port, fp = g.port, g.cert["지문"]
            await g.끄기(기억=False)                                                                   # 대표 PC 가 꺼짐
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/", None, {"Accept": "text/html"}, ck)
            assert st == 503 and "닿지 못했어요" in t and "setInterval" in t and "가상" not in t           # 까닭과 '다시 이어 보는 중'
            st, h, t = await asyncio.to_thread(브, b.port, "GET", "/api/textchat/events?after=0", None, None, ck)
            j = json.loads(t)
            assert st == 502 and j["대표PC꺼짐"] is True and j["까닭"] == "꺼짐"
            g2, app2, _c, _a = G.세우기(d)
            await g2.시작()                                                                           # 다시 켜짐(같은 인증서·같은 포트)
            try:
                assert g2.port == port and g2.cert["지문"] == fp
                b.down = (0.0, "")
                st, h, t = await asyncio.to_thread(브, b.port, "GET", "/api/status", None, None, ck)
                assert st == 200 and app2.seen[-1]["기기"]["이름"] == "가상 노트북"                      # 다시 붙이지 않아도 저절로 이어짐
            finally:
                await g2.끄기(기억=False)
            # 같은 주소·같은 포트에 다른 인증서를 가진 것이 앉음(대표 PC 인 척)
            fake_app, seen_pair = G.가짜본체(), []
            imp = 기기관문.관문(fake_app, 29100, _임시("gureum_gate_b3_"), port, 확인띄우기=lambda *a: seen_pair.append(a) or {"id": "x"}, 카드찾기=lambda c: None,
                              주소들=lambda: [LO], 상대허용=lambda a: True, 잠금=G.가짜잠금, 테일=lambda: {"깔림": False, "주소": ""})
            imp._호스트맞나 = lambda scope: True
            imp._누구 = lambda scope: ("d1", {"이름": "x", "권한": "확인", "종류": "PC"})                  # 무엇이 오든 받아 적는 가짜
            await imp.켜기()
            try:
                assert imp.port == port and imp.cert["지문"] != fp
                b.down = (0.0, "")
                st, h, t = await asyncio.to_thread(브, b.port, "GET", "/", None, {"Accept": "text/html"}, ck)
                assert st == 503 and "인증서가 처음 붙였을 때와 달라서" in t and "setInterval" not in t      # 화면을 열지 않고 까닭을 보여 줌
                b.down = (0.0, "")
                st, h, t = await asyncio.to_thread(브, b.port, "POST", "/api/textchat/send", {"text": "비밀"}, None, ck)
                assert st == 502 and json.loads(t)["까닭"] == "지문다름"
                assert fake_app.seen == [] and seen_pair == []                                         # 가짜에게는 요청도 열쇠도 가지 않음
                r = await b.짝짓기(f"gureum://pair?v=2&h={LO}&p={port}&c=12345678&f={fp}&n=x")
                assert not r["ok"] and r["까닭"] == "지문다름" and seen_pair == []
            finally:
                await imp.끄기(기억=False)
        finally:
            await b.끄기()
    asyncio.run(run())


def test_restart_keeps_link_and_cannot_lock_means_no_link():
    async def run():
        g, app, cards, asked = G.세우기(_임시("gureum_gate_b4_"))
        await g.켜기()
        folder = _임시("gureum_bridge_keep_")
        b, opened = 다리세우기(folder)
        b3 = None
        try:
            assert (await 붙이고(g, asked, b))["상태"] == "붙음"
            await b.끄기()
            b2, opened2 = 다리세우기(folder)                                                           # 이 PC 의 구름을 껐다 켬
            assert b2.연결 and b2.연결["PC"] and b2.token == b.token
            ck, _u = await 창열기(b2, opened2)
            st, h, t = await asyncio.to_thread(브, b2.port, "GET", "/api/status", None, None, ck)
            assert st == 200
            hello = await b2.인사()
            assert hello["ok"] and b2.연결["주소들"] == [LO]
            b2.주소허용 = lambda a: False                                                               # 대표 PC 가 집 밖 주소를 알려 줘도 배우지 않음
            b2.연결["주소들"] = [LO]
            await b2.인사()
            assert b2.연결["주소들"] == [LO]
            await b2.끄기()
            other, _o = 다리세우기(folder, 잠금=G.다른PC잠금)                                             # 자료 폴더를 다른 PC 로 옮김 → 열쇠를 못 풂 → 붙어 있지 않음
            assert other.연결 is None and other.token == ""
            b3, _o3 = 다리세우기(잠금=G.못잠금)
            짝 = await 붙이고(g, asked, b3)
            assert 짝["상태"] == "실패" and "잠글 수 없" in 짝["말"] and b3.연결 is None and not os.path.exists(b3.keypath) and not os.path.exists(b3.path)
        finally:
            await b.끄기()
            if b3 is not None:
                await b3.끄기()
            await g.끄기()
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
