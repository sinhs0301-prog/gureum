"""크롬 조작 통로와 로그인 창 — 가짜 크롬(표준 입출력)으로 본다. 네트워크·진짜 크롬·진짜 사이트를 쓰지 않는다.
  python -X utf8 시험/test_크롬통로.py
보는 것: 포트를 여는 옵션이 없는지 · 한 줄 꼴(JSON+\\0) · 이 PC·집 안 주소 막기(바로·넘김·딸린 요청·다른 틀·웹소켓·붙은 곳) ·
        새 창·죽음·관 닫힘 · 크롬 자리의 검색·읽기 결과 꼴 · 준비됨이 사실만 말하는지 · 로그인 창(한 번 쓰는 열쇠·입력이 남지 않음·스스로 닫힘)"""
import asyncio
import ipaddress
import os
import re
import sys
import atexit
import shutil
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

def _임시(prefix):
    """시험이 쓰는 임시 폴더 — 시험이 끝나면 지운다(임시 폴더에 쌓이지 않게)."""
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


os.environ.setdefault("GUREUM_DATA", _임시(prefix="gureum_cr_"))

import 로그인창  # noqa: E402
import 웹도구  # noqa: E402
import 웹자리  # noqa: E402
import 크롬통로  # noqa: E402

가짜 = os.path.join(HERE, "가짜크롬.py")
바깥값 = "93.184.215.14"
풀이표 = {"router.example": ["192.168.1.20"], "hidden.example": ["192.168.1.20"], "none.example": [], "localhost": ["127.0.0.1"]}
안쪽 = 크롬통로.안쪽말


async def 풀이(host, _port):
    if host in 풀이표:
        return 풀이표[host]
    try:
        return [str(ipaddress.ip_address(int(host) if host.isdigit() else host))]      # 숫자 하나로 쓴 주소도 진짜처럼 풀어 줌
    except ValueError:
        pass
    if host.endswith(".example") or host == "search.naver.com":
        return [바깥값]
    raise OSError("모르는 이름")


def 새크롬(옵션=True, log=None, 쉬면끔=0):
    기록 = os.path.join(_임시(prefix="gureum_cr_"), "나간것.txt")
    args = 크롬통로.크롬인자("/가짜/프로필") if 옵션 else []
    c = 크롬통로.크롬(lambda: 크롬통로.띄우기_표준입출력([sys.executable, "-X", "utf8", 가짜, 기록, *args]),
                    이름="가짜", 주소풀이=풀이, log=log or (lambda *_: None), 쉬면끔=쉬면끔)
    return c, 기록


def 나간것(기록):
    return open(기록, encoding="utf-8").read().split("\n")[:-1] if os.path.isfile(기록) else []


def 돌림(coro):
    return asyncio.run(coro)


def test_no_port_is_opened_by_design():
    args = 크롬통로.크롬인자("/x")
    cmd = 크롬통로.우분투_명령("GureumWork", "gureum")
    for line in (args, cmd):
        text = " ".join(line)
        assert "--remote-debugging-pipe" in text
        assert not re.search(r"--remote-debugging-(port|address)|--remote-allow-origins", text), "조작 포트를 여는 옵션이 있으면 안 됨"
        assert not re.search(r"--no-sandbox|AutomationControlled|--user-agent=|--disable-web-security|--ignore-certificate-errors", text), \
            "보호를 끄거나 자동 프로그램임을 숨기는 옵션은 쓰지 않음"
        assert "--host-resolver-rules=" in text and "MAP 127.* ~NOTFOUND" in text and "MAP 192.168.* ~NOTFOUND" in text and "MAP localhost ~NOTFOUND" in text
    assert cmd[:6] == ["wsl.exe", "--distribution", "GureumWork", "--user", "gureum", "--exec"] and cmd[-1].endswith("3<&0 4>&1 </dev/null >/dev/null 2>&1")
    assert "--shutdown" not in cmd and "--set-default" not in cmd
    for name in ("크롬통로.py", "로그인창.py"):
        src = open(os.path.join(ROOT, name), encoding="utf-8").read()
        assert not re.search(r"\.bind\(|\.listen\(|start_server|create_server", src), name + ": 듣는 소켓을 만들면 안 됨"


def test_line_framing():
    """한 줄 꼴: 조각나서 와도, 둘이 붙어 와도, 한글이어도, 커도 하나씩 풀린다. 모르는 번호·깨진 줄은 버린다."""
    async def go():
        a_r, a_w = os.pipe()
        b_r, b_w = os.pipe()

        class P:
            def wait(self, timeout=None):
                return 0

            def terminate(self):
                pass

        t = 크롬통로.통로(P(), os.fdopen(a_w, "wb", buffering=0), os.fdopen(b_r, "rb", buffering=0), asyncio.get_running_loop(), lambda *_: None)
        got = []
        t.듣기("", lambda m, p, s: got.append((m, p)))
        t.듣기("S1", lambda m, p, s: got.append((s, m)))
        fut = asyncio.ensure_future(t.부름("가.나", {"값": "한글 값"}))
        await asyncio.sleep(0.2)
        sent = os.read(a_r, 65536)
        assert sent.endswith(b"\0") and sent.count(b"\0") == 1
        import json
        m = json.loads(sent[:-1])
        assert m["method"] == "가.나" and m["params"] == {"값": "한글 값"} and "sessionId" not in m
        big = "가" * 300000
        out = (json.dumps({"method": "알림.하나", "params": {"글": "첫째"}}, ensure_ascii=False).encode() + b"\0"
               + b"{not json\0" + json.dumps({"id": 99999, "result": {}}).encode() + b"\0"
               + json.dumps({"method": "알림.둘", "params": {}, "sessionId": "S1"}).encode() + b"\0"
               + json.dumps({"id": m["id"], "result": {"글": big}}, ensure_ascii=False).encode() + b"\0")
        for i in range(0, len(out), 70001):          # 조각내서(한글 글자 중간에서도 끊김)
            os.write(b_w, out[i:i + 70001])
            await asyncio.sleep(0.01)
        r = await asyncio.wait_for(fut, 10)
        assert r["글"] == big and got == [("알림.하나", {"글": "첫째"}), ("S1", "알림.둘")]
        fut2 = asyncio.ensure_future(t.부름("다.라"))
        await asyncio.sleep(0.1)
        os.close(b_w)                                 # 저쪽이 끊으면 기다리던 부름은 '끊김'
        try:
            await asyncio.wait_for(fut2, 5)
            raise AssertionError("끊겼는데 답이 옴")
        except 크롬통로.끊김:
            pass
        assert t.살아있음 is False
        os.close(a_r)
    돌림(go())


def test_reads_public_page_and_blocks_inside_requests():
    async def go(옵션):
        c, 기록 = 새크롬(옵션)
        try:
            r = await c.받기("https://pub.example/")
            assert r.get("상태") == 200 and "4321" in r["원문"] and r["주소"] == "https://pub.example/" and r["형식"] == "text/html", r
            out = 나간것(기록)
            assert "보냄 https://pub.example/" in out and "보냄 https://cdn.example/a.js" in out
            assert not any(k in line for line in out if line.startswith("보냄") for k in ("127.0.0.1", "router.example", "192.168.")), ("안쪽으로 요청이 나감", out)
            return out
        finally:
            await c.끄기()
    out = 돌림(go(True))
    assert not any(line.startswith("소켓") for line in out), out
    out2 = 돌림(go(False))          # 크롬 옵션(①) 없이 문지기(②)만: 요청은 다 막히지만, 글자 주소로 가는 웹소켓은 ①이 있어야 막힌다
    assert [line for line in out2 if line.startswith("소켓")] == ["소켓 ws://127.0.0.1:29100/ws"], "웹소켓은 멈춰 세울 수 없음 → 옵션 ①이 꼭 있어야 하는 까닭"


def test_every_way_inside_is_blocked():
    async def go():
        c, 기록 = 새크롬()
        try:
            for url in ("http://192.168.1.20/", "http://127.0.0.1:29100/api/state", "http://localhost/", "http://[::1]/", "http://router.example/admin",
                        "http://2130706433/", "http://0.0.0.0/"):
                r = await c.받기(url)
                assert r == {"오류": 안쪽}, (url, r)
            assert (await c.받기("file:///C:/Windows/win.ini")) == {"오류": "http 나 https 주소만 열 수 있어요."}
            assert (await c.받기("chrome://settings/"))["오류"].startswith("http 나 https")
            assert "아이디·비밀번호" in (await c.받기("https://a:b@pub.example/"))["오류"]
            assert (await c.받기("https://none.example/")) == {"오류": "그 주소를 찾지 못했어요."}
            assert 나간것(기록) == [], "막은 주소로는 아무것도 나가지 않음"
            r = await c.받기("https://redir.example/")                       # 바깥 페이지가 집 안으로 넘김
            assert r == {"오류": 안쪽} and 나간것(기록) == ["보냄 https://redir.example/"], (r, 나간것(기록))
            r = await c.받기("https://rebind.example/")                      # 풀 때는 바깥, 붙은 곳은 집 안 → 내용을 돌려주지 않음
            assert r == {"오류": 안쪽}, r
            r = await c.받기("https://wsrebind.example/")                    # 이름은 바깥인데 집 안으로 가는 웹소켓 → 탭을 멈춤
            assert r == {"오류": 안쪽} and not any("hidden.example" in line for line in 나간것(기록)), (r, 나간것(기록))
            r = await c.받기("https://frame.example/")                       # 다른 사이트 틀(따로 붙는 것)도 문지기를 거침
            out = 나간것(기록)
            assert r.get("상태") == 200 and "보냄 https://cdn.example/inner.js" in out and not any(k in line for line in out for k in ("192.168.1.20", "router.example")), (r, out)
            r = await c.받기("https://popup.example/")                       # 새 창은 받지 않음
            assert r.get("상태") == 200 and "새창닫힘" in 나간것(기록)
            assert (await c.받기("https://e404.example/")) == {"오류": "응답 404", "상태": 404}
            r = await c.받기("https://deny.example/")                        # 사이트가 자동 프로그램을 거절 → 그대로 알리고 멈춤(다시 다른 꼴로 시도하지 않음)
            assert r == {"오류": "이 사이트가 자동 크롬을 막았어요(응답 403).", "상태": 403, "막힘": True}, r
            assert 나간것(기록).count("보냄 https://deny.example/") == 1
            t0 = time.time()
            r = await c.받기("https://slow.example/", 제한=0.6)              # 끝까지 안 실려도 그때까지 그려진 것으로
            assert "앞부분만 실린 글" in r["원문"] and time.time() - t0 < 8
            assert not c.탭들, "쓴 탭은 다 닫음"
        finally:
            await c.끄기()
    돌림(go())


def test_chrome_death_and_pipe_close():
    async def go():
        logs = []
        c, 기록 = 새크롬(log=logs.append)
        r = await c.받기("https://die.example/")
        assert "오류" in r and "끊김" in r["오류"] and c.살아있음 is False, r
        r = await c.받기("https://pub.example/")                              # 죽었으면 다음에 다시 띄움
        assert r.get("상태") == 200 and c.살아있음
        proc = c.t.proc
        c.t.닫기()                                                            # 조작 관만 닫아도 크롬은 스스로 꺼진다
        assert await asyncio.to_thread(proc.wait, 10) is not None and proc.poll() is not None
        c2, _ = 새크롬(쉬면끔=0.3)                                              # 한동안 안 쓰면 스스로 끔
        await c2.켜기()
        p2 = c2.t.proc
        await asyncio.sleep(1.2)
        assert c2.살아있음 is False and await asyncio.to_thread(p2.wait, 10) is not None
        assert not any(k in " ".join(map(str, logs)) for k in ("example", "4321")), "기록에 주소·내용을 남기지 않음"
    돌림(go())


def _자리에_가짜(c):
    """웹자리의 '우분투크롬' 자리에 가짜 크롬을 물리고, 주소 풀이도 가짜로(시험이 바깥에 묻지 않게) → 되돌리는 함수"""
    old = (크롬통로._크롬들.get("우분투크롬"), 크롬통로._확인.pop("우분투크롬", None), 웹자리.우분투크롬.환경, 웹도구.check_public_url, 웹자리.깔린크롬)

    async def check(url):
        import urllib.parse
        p = urllib.parse.urlsplit(str(url or ""))
        if p.scheme not in ("http", "https") or not p.hostname:
            return None, "http 나 https 주소만 열 수 있어요."
        try:
            ips = await 풀이(p.hostname, 0)
        except OSError:
            ips = []
        if not ips or any(웹도구._bad_ip(i) for i in ips):
            return None, 안쪽
        return url, None

    크롬통로._크롬들["우분투크롬"] = c
    웹자리.우분투크롬.환경 = lambda self: (True, "")
    웹도구.check_public_url = check
    웹자리.깔린크롬 = lambda: None

    def back():
        if old[0] is None:
            크롬통로._크롬들.pop("우분투크롬", None)
        else:
            크롬통로._크롬들["우분투크롬"] = old[0]
        크롬통로._확인.pop("우분투크롬", None)
        if old[1]:
            크롬통로._확인["우분투크롬"] = old[1]
        웹자리.우분투크롬.환경, 웹도구.check_public_url, 웹자리.깔린크롬 = old[2], old[3], old[4]
    return back


def test_chrome_place_reads_and_searches_in_the_same_shape():
    async def go():
        c, 기록 = 새크롬()
        back = _자리에_가짜(c)
        try:
            cfg = {"자리": "우분투크롬", "최신_뉴스": False}
            place = 웹자리.자리(cfg)
            ok, why = place.준비됨()
            assert ok is False and "켜 보는 중" in why, "켜서 답을 받아 보기 전에는 준비됐다고 하지 않음"
            await 크롬통로._살피는중["우분투크롬"]
            assert place.준비됨() == (True, "") and type(웹자리.자리({"자리": "자동"})).__name__ == "우분투크롬"
            r = await place.읽기("https://pub.example/")
            assert set(r) == {"주소", "전체_글자수", "제목", "본문", "주의"} and "4321" in r["본문"] and r["제목"] == "가상 글", r
            assert "보냄 https://pub.example/" in 나간것(기록)
            r = await place.읽기("https://redir.example/")
            assert r == {"오류": 안쪽}, r
            r = await place.읽기("http://192.168.1.20/")
            assert r == {"오류": 안쪽}
            r = await place.읽기("https://pdf.example/")
            assert r == {"오류": "글로 된 페이지가 아니에요(application/pdf)."}, r
            r = await place.읽기("https://deny.example/")
            assert r == {"오류": "이 사이트가 자동 크롬을 막았어요(응답 403)."}, r
            r = await place.읽기("https://e404.example/")
            assert r == {"오류": "페이지를 열지 못했어요(응답 404)."}, r
            s = await place.검색("겨울 귤")
            assert s["출처"] == "네이버 검색" and len(s["결과"]) >= 3 and "가상검색낱말" in s["결과"][0]["제목"], s
            assert any(line.startswith("보냄 https://search.naver.com/search.naver?query=") for line in 나간것(기록)), "검색 페이지도 크롬이 받음"
            assert 웹도구.받는길.get() is None, "받는 길은 그 일 동안만 걸림"
        finally:
            back()
            await c.끄기()
    돌림(go())


def test_place_says_ready_only_after_a_real_answer():
    async def go():
        bad = 크롬통로.크롬(lambda: 크롬통로.띄우기_표준입출력([sys.executable, "-c", "raise SystemExit(1)"]), 이름="안켜짐", log=lambda *_: None, 쉬면끔=0)
        back = _자리에_가짜(bad)
        try:
            place = 웹자리.자리({"자리": "우분투크롬"})
            assert place.준비됨()[0] is False
            await 크롬통로._살피는중["우분투크롬"]
            ok, why = place.준비됨()
            assert ok is False and "크롬을 켜지 못했어요" in why, (ok, why)
            assert type(웹자리.자리({"자리": "자동"})).__name__ == "이PC", "크롬이 안 켜지면 '자동'은 이 PC 가 대신"
            c = 크롬통로._확인["우분투크롬"]
            크롬통로._확인["우분투크롬"] = (c[0], c[1], c[2] - 120)            # 1분 지나면 다시 켜 봄
            assert 크롬통로.확인("우분투크롬")[0] is None
        finally:
            back()
            await bad.끄기()
    돌림(go())


def _로그인(c, logs, **kw):
    async def pick():
        return c, ""
    return 로그인창.관리(크롬고르기=pick, log=logs.append, **kw)


def test_login_window_one_time_key_and_nothing_kept():
    비밀 = "비밀값-가나다-7788"

    async def go():
        logs = []
        c, 기록 = 새크롬(log=logs.append)
        로그인창.로그인자리["시험"] = ("지어낸 로그인", "https://login.example/")
        로그인창.로그인자리["넘김"] = ("안쪽으로 넘기는 곳", "https://redir.example/")
        try:
            m = _로그인(c, logs)
            assert (await m.열기("없는곳"))["ok"] is False and (await m.열기("https://login.example/"))["ok"] is False, "표에 없는 곳·주소로는 못 엶"
            assert (await m.열기("넘김")) == {"ok": False, "오류": 안쪽} and m.창 is None
            o = await m.열기("시험", 480, 640)
            assert o["ok"] and o["이름"] == "지어낸 로그인" and "저장하지도" in o["안내"], o
            wid, key = o["id"], o["열쇠"]
            assert (await m.그림(wid, key)) == ("거절",) and (await m.그림(wid, "")) == ("거절",), "열쇠를 표로 바꾸기 전에는 못 봄"
            assert (await m.넣기(wid, key, {"종류": "글", "글": "x"}))["ok"] is False
            assert m.붙기(wid, "틀린열쇠")["ok"] is False and m.붙기("다른창", key)["ok"] is False
            a = m.붙기(wid, key)
            assert a["ok"] and a["표"] != key
            assert m.붙기(wid, key)["ok"] is False, "열쇠는 한 번만"
            표 = a["표"]
            g = await m.그림(wid, 표, 0, 5)
            assert g[0] == "그림" and g[2].startswith(b"\xff\xd8") and g[3] == {"사이트": "login.example", "잠김": True, "막음": 0, "새창": 0}, g
            g2 = await m.그림(wid, 표, g[1], 5)
            assert g2[0] == "그림" and g2[1] > g[1], "다음 장"
            for 일 in ({"종류": "마우스", "일": "누름", "x": 120, "y": 44}, {"종류": "마우스", "일": "뗌", "x": 120, "y": 44},
                      {"종류": "글", "글": 비밀}, {"종류": "글쇠", "글쇠": "Tab"}, {"종류": "글쇠", "글쇠": "Enter", "보조": 8},
                      {"종류": "휠", "x": 10, "y": 10, "dy": 300}):
                assert (await m.넣기(wid, 표, 일)) == {"ok": True}, 일
            assert (await m.넣기(wid, 표, {"종류": "글쇠", "글쇠": "F12"}))["ok"] is False and (await m.넣기(wid, 표, {"종류": "없는것"}))["ok"] is False
            assert (await m.넣기(wid, "틀린표", {"종류": "글", "글": "못들어감"}))["ok"] is False
            got = await m.창.탭.값("가짜:입력")
            assert got == [["마우스", "mousePressed", 120, 44], ["글", 비밀], ["글쇠", "Tab", 0], ["글쇠", "Enter", 8], ["마우스", "mouseWheel", 10, 10]], got
            w = m.창
            kept = repr({k: v for k, v in vars(w).items() if k not in ("탭", "그림")}) + repr(vars(m)) + " ".join(map(str, logs)) + "\n".join(나간것(기록))
            assert 비밀 not in kept and "못들어감" not in kept and "login.example" not in " ".join(map(str, logs)), "입력·주소가 기록이나 상태에 남으면 안 됨"
            opened = []                                                # 사이트가 막았다고 알리면: 창을 닫고, 표에 있는 그 주소만 내 브라우저로(구름은 돌아가지 않음)
            assert (await m.막혔음(wid, "틀린표", opened.append))["ok"] is False and not opened
            b = await m.막혔음(wid, 표, lambda u: opened.append(u) or True)
            assert b["ok"] and b["열었음"] and "자동 크롬을 막았어요" in b["말"] and opened == ["https://login.example/"] and m.창 is None and w.탭.닫힘
            wid, 표, w = None, None, None
            o1 = await m.열기("시험")
            wid = o1["id"]
            표 = m.붙기(wid, o1["열쇠"])["표"]
            w = m.창
            o2 = await m.열기("시험")                                   # 새로 열면 앞의 창은 닫히고, 앞 창의 표는 못 씀
            assert o2["ok"] and o2["id"] != wid and (await m.그림(wid, 표)) == ("거절",) and w.탭.닫힘
            m.창.열쇠때 -= 100
            assert "시간이 지나" in m.붙기(o2["id"], o2["열쇠"])["오류"] and m.창.열쇠 is None, "1분 지난 열쇠는 못 씀"
            assert (await m.닫기(o2["id"], "틀린표"))["ok"] is False
            m2 = _로그인(c, logs, 쉬면닫음=0.3)
            o3 = await m2.열기("시험")
            표3 = m2.붙기(o3["id"], o3["열쇠"])["표"]
            await asyncio.sleep(1.0)
            assert m2.창 is None and (await m2.그림(o3["id"], 표3)) == ("거절",), "한동안 안 쓰면 스스로 닫힘"

            async def none():
                return None, "로그인 창을 띄울 크롬이 없어요."
            assert (await 로그인창.관리(크롬고르기=none).열기("시험")) == {"ok": False, "오류": "로그인 창을 띄울 크롬이 없어요."}
        finally:
            로그인창.로그인자리.pop("시험", None)
            로그인창.로그인자리.pop("넘김", None)
            await c.끄기()
    돌림(go())


def test_login_window_http_paths():
    """웹 길: 표(X-Gureum-Win) 없이는 그림·입력이 안 됨. 그림은 저장 안 함(no-store)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    logs = []
    c, _기록 = 새크롬(log=logs.append)

    async def pick():
        return c, ""
    old = 로그인창._하나["값"]
    로그인창._하나["값"] = 로그인창.관리(크롬고르기=pick, log=logs.append)
    로그인창.로그인자리["시험"] = ("지어낸 로그인", "https://login.example/")
    app = FastAPI()
    로그인창.붙이기(app, log=logs.append)
    try:
        with TestClient(app) as cl:
            s = cl.get("/api/loginwin/sites").json()
            assert s["쓸수있음"] is True and {"열쇠": "시험", "이름": "지어낸 로그인"} in s["목록"]
            assert not any("주소" in x or "http" in str(x) for x in s["목록"]), "목록에 여는 주소는 싣지 않음"
            o = cl.post("/api/loginwin/open", json={"사이트": "시험"}).json()
            assert o["ok"]
            assert cl.get("/api/loginwin/frame", params={"id": o["id"], "wait": 0.2}).status_code == 403
            assert cl.get("/api/loginwin/frame", params={"id": o["id"], "wait": 0.2}, headers={"X-Gureum-Win": o["열쇠"]}).status_code == 403
            표 = cl.post("/api/loginwin/attach", json={"id": o["id"], "열쇠": o["열쇠"]}).json()["표"]
            h = {"X-Gureum-Win": 표}
            f = cl.get("/api/loginwin/frame", params={"id": o["id"], "after": 0, "wait": 5}, headers=h)
            assert f.status_code == 200 and f.headers["content-type"] == "image/jpeg" and f.headers["cache-control"] == "no-store" and int(f.headers["x-n"]) >= 1
            assert '"login.example"' in f.headers["x-info"]
            assert cl.post("/api/loginwin/input", json={"id": o["id"], "일": {"종류": "글", "글": "가"}}).json()["ok"] is False
            assert cl.post("/api/loginwin/input", json={"id": o["id"], "일": {"종류": "글", "글": "가"}}, headers=h).json() == {"ok": True}
            assert cl.post("/api/loginwin/close", json={"id": o["id"]}, headers=h).json() == {"ok": True}
            assert cl.get("/api/loginwin/frame", params={"id": o["id"], "wait": 0.2}, headers=h).status_code == 403
            cl.portal.call(c.끄기)
    finally:
        로그인창._하나["값"] = old
        로그인창.로그인자리.pop("시험", None)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fails = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            try:
                v()
                print("통과", k)
            except AssertionError as ex:
                fails += 1
                print("실패", k, str(ex)[:900])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
