"""사이트 연결 — 로그인 창에서 본인이 로그인한 사이트를 '코드가 아는 사실'로만 연결됐다고 하는지, 읽기가 정해 둔 곳만 여는지 본다.
  python -X utf8 시험/test_사이트연결.py     (가짜 크롬 — 네트워크·진짜 사이트를 쓰지 않는다)
보는 것: 로그인 전에는 연결 안 됨 · 카드의 [로그인 창 열기] · 창을 닫으면 쿠키 이름으로 확인해 카드·대화에 사실대로 · 로그인 안 하고 닫으면 안 됐다고 ·
        쿠키 값·넣은 글자가 파일·기록·말에 없음 · 읽기는 표에 적은 곳만·로그인 풀리면 사실을 고침·막으면 알림 · 끊기는 확인 카드 뒤에만 · 크롬을 못 켜면 '확인 못 함'"""
import asyncio
import json
import os
import sys
import atexit
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

def _임시(prefix):
    """시험이 쓰는 임시 폴더 — 시험이 끝나면 지운다(임시 폴더에 쌓이지 않게)."""
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


os.environ.setdefault("GUREUM_DATA", _임시(prefix="gureum_site_"))

import test_크롬통로 as T  # noqa: E402
import 로그인창  # noqa: E402
import 사이트연결  # noqa: E402
import 연결카드  # noqa: E402
import 자리  # noqa: E402
import 크롬통로  # noqa: E402

비밀 = "비밀값-라마바-5566"
시험곳 = {"이름": "가상상점", "분류": "시험", "부르는말": ["가상상점"], "쿠키주소": ["https://login.example/"], "쿠키": ["SID"],
       "읽는도메인": ["login.example"], "읽을곳": {"메일": "https://mail.login.example/", "막힌곳": "https://deny.login.example/", "딴곳": "https://pub.example/"},
       "유지안내": "가상 유지 안내."}


class 틀:
    """가짜 크롬 하나 + 로그인 창 관리 + 사이트 표의 시험 줄"""

    def __init__(self):
        self.logs, self.said = [], []

    async def __aenter__(self):
        self.c, self.기록 = T.새크롬(log=self.logs.append)
        self.m = T._로그인(self.c, self.logs)
        self.m.닫을때 = 연결카드.창닫힘
        self.old = 로그인창._하나["값"]
        로그인창._하나["값"] = self.m
        로그인창.로그인자리["시험"] = ("가상상점", "https://login.example/")
        사이트연결.사이트표["시험"] = dict(시험곳)
        연결카드.카드들.clear()
        연결카드._확인.clear()
        연결카드.말하기["fn"] = self.said.append
        if os.path.isfile(자리.안("연결사실.json")):
            os.remove(자리.안("연결사실.json"))
        return self

    async def __aexit__(self, *_a):
        await self.m._닫기("시험 끝")
        await self.c.끄기()
        로그인창._하나["값"] = self.old
        로그인창.로그인자리.pop("시험", None)
        for k in ("시험", "시험2"):
            사이트연결.사이트표.pop(k, None)

    async def 로그인(self, 넣기=True):
        o = await self.m.열기("시험", 480, 640)
        assert o["ok"], o
        표 = self.m.붙기(o["id"], o["열쇠"])["표"]
        if 넣기:
            for 일 in ({"종류": "글", "글": 비밀}, {"종류": "글쇠", "글쇠": "Enter"}):
                assert (await self.m.넣기(o["id"], 표, 일)) == {"ok": True}
        return o["id"], 표


def 돌림(coro):
    return asyncio.run(coro)


def 사실파일():
    p = 자리.안("연결사실.json")
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""


def test_not_connected_until_the_cookie_is_really_there():
    async def go():
        async with 틀() as t:
            assert (await 사이트연결.확인("시험")) == (False, "가상상점 로그인 정보가 구름 전용 크롬에 없어요.")
            assert 연결카드.알아듣기("가상상점 로그인해 줘") == {"동작": "연결", "곳": "시험"}
            assert 연결카드.알아듣기("가상상점 로그인 됐어?") == {"동작": "상태", "곳": "시험"}
            assert 연결카드.알아듣기("가상상점 로그아웃해 줘") == {"동작": "끊기", "곳": "시험"}
            assert 연결카드.알아듣기("가상상점 로그인은 어떻게 해?") is None and 연결카드.알아듣기("구글 말고 가상상점 연결해 줘") is None
            assert 연결카드.알아듣기("가상상점에서 그래픽카드 검색해 줘") is None
            said, c = await 연결카드.부탁말({"동작": "상태", "곳": "시험"})
            assert said.startswith("아니요,") and c is None
            said, c = await 연결카드.부탁말({"동작": "연결", "곳": "시험"})
            assert c["로그인창"] == "시험" and c["상태글"] == "로그인 전" and "아직 연결된 것은 아니에요" in said and "저장하지도" in c["진행"][0]["글"]
            assert (await 연결카드.부탁말({"동작": "연결", "곳": "시험"}))[1]["id"] == c["id"], "카드는 하나만"
            r = await 연결카드.동작(c["id"], "로그인창")
            assert r["ok"] and r["로그인창"] == "시험", "화면이 이 값으로 앱 안 로그인 창을 연다"
            xs = {x["id"]: x for x in await 연결카드.사이트목록()}
            assert xs["시험"]["연결됨"] is False and xs["시험"]["연결중"] is True and xs["구글캘린더"]["연결됨"] is False

            wid, 표 = await t.로그인(넣기=False)                     # 창만 열었다 닫음 → 연결됐다고 하지 않음
            assert (await t.m.닫기(wid, 표)) == {"ok": True}
            assert t.said[-1] == "가상상점 로그인 창을 닫았어요. 로그인은 확인되지 않았어요." and 연결카드.카드들[c["id"]]["상태글"] == "로그인 안 됨"
            assert not 연결카드.카드들[c["id"]].get("끝남") and '"연결": false' in 사실파일()

            wid, 표 = await t.로그인()                              # 직접 넣고 로그인 → 닫을 때 쿠키 이름으로 확인
            assert '"연결": false' in 사실파일(), "창이 열려 있는 동안에는 아직 확인 전"
            assert (await t.m.닫기(wid, 표)) == {"ok": True}
            card = 연결카드.카드들[c["id"]]
            assert card["끝남"] and card["상태글"] == "연결됨" and "로그인창" not in card and t.said[-1].startswith("가상상점 로그인이 확인됐어요.")
            assert json.loads(사실파일())["시험"]["연결"] is True and json.loads(사실파일())["시험"]["유지"] is True
            everything = 사실파일() + "\n".join(map(str, t.logs)) + "\n".join(t.said) + json.dumps(연결카드.목록(), ensure_ascii=False) + "\n".join(T.나간것(t.기록))
            assert 비밀 not in everything and "gasang-" not in everything, "넣은 글자·쿠키 값은 어디에도 남지 않음"
            assert (await 연결카드.부탁말({"동작": "상태", "곳": "시험"}))[0].startswith("네, 가상상점 로그인 정보가")
            assert "이미 로그인돼 있어요" in (await 연결카드.부탁말({"동작": "연결", "곳": "시험"}))[0]
            assert {x["id"]: x for x in await 연결카드.사이트목록()}["시험"]["연결됨"] is True
    돌림(go())


def test_read_only_listed_places_and_tell_the_truth():
    async def go():
        async with 틀() as t:
            r = await 사이트연결.읽기("시험", "메일")
            assert r.get("로그인필요") and "보냄 https://mail.login.example/" not in T.나간것(t.기록), "로그인 전에는 열어 보지도 않음"
            wid, 표 = await t.로그인()
            await t.m.닫기(wid, 표)
            r = await 사이트연결.읽기("시험", "메일", log=t.logs.append)
            assert r["사이트"] == "가상상점" and r["제목"] == "가상 메일함" and "가상 메일 제목 하나" in r["글"] and r["알림"] == 사이트연결.자료말 and r["잘림"] is False, r
            assert "가상 메일 제목" not in "\n".join(map(str, t.logs)), "읽은 글은 기록에 적지 않음(글자 수만)"
            for bad in ("https://mail.login.example/", "없는곳", "", None, "../메일"):
                assert "읽을 수 있는 곳은" in (await 사이트연결.읽기("시험", bad))["오류"], bad
            assert "연결할 수 있는 사이트가 아니에요" in (await 사이트연결.읽기("없는사이트", "메일"))["오류"]
            r = await 사이트연결.읽기("시험", "막힌곳", log=t.logs.append)
            assert r["막힘"] is True and "이 사이트가 자동 크롬을 막았어요(응답 403)" in r["오류"]
            assert T.나간것(t.기록).count("보냄 https://deny.login.example/") == 1, "막히면 다시 다른 꼴로 시도하지 않음"
            assert (await 사이트연결.읽기("시험", "딴곳")) == {"오류": "다른 사이트로 넘어가서 읽지 않았어요."}

            tab = await t.c.새탭(따로=False)                          # 사이트 쪽에서 로그인이 풀린 꼴: 쿠키가 사라짐
            await tab.쿠키지우기(["https://login.example/"])
            await tab.닫기()
            assert json.loads(사실파일())["시험"]["연결"] is True, "적어 둔 사실은 아직 옛것"
            xs = {x["id"]: x for x in await 연결카드.사이트목록()}
            assert xs["시험"]["연결됨"] is False, "목록은 적어 둔 옛 사실이 아니라 다시 물어본 사실을 보여 줌"
            assert json.loads(사실파일())["시험"]["연결"] is False
            assert (await 사이트연결.읽기("시험", "메일")).get("로그인필요") is True
    돌림(go())


def test_page_that_sends_to_login_means_logged_out():
    async def go():
        async with 틀() as t:
            사이트연결.사이트표["시험"]["쿠키"] = ["SSES"]              # 쿠키는 남아 있는데 사이트가 로그인 화면으로 넘기는 꼴을 만든다
            wid, 표 = await t.로그인()
            await t.m.닫기(wid, 표)
            assert json.loads(사실파일())["시험"]["연결"] is True and "유지" in json.loads(사실파일())["시험"] and json.loads(사실파일())["시험"]["유지"] is False
            assert "크롬이 쉬면 사라지는 로그인" in t.said[-1] and "가상 유지 안내." in t.said[-1]
            tab = await t.c.새탭(따로=False)
            await tab.부름("Network.deleteCookies", {"name": "SID", "domain": "login.example", "path": "/"})
            await tab.닫기()
            r = await 사이트연결.읽기("시험", "메일")
            assert r.get("로그인필요") is True and json.loads(사실파일())["시험"]["연결"] is False, r
    돌림(go())


def test_disconnect_only_after_yes():
    async def go():
        async with 틀() as t:
            assert (await 연결카드.부탁말({"동작": "끊기", "곳": "시험"})) == ("가상상점 로그인 정보는 구름 전용 크롬에 없어요.", None)
            wid, 표 = await t.로그인()
            await t.m.닫기(wid, 표)
            said, c = await 연결카드.부탁말({"동작": "끊기", "곳": "시험"})
            assert c["허락"]["문구"] == "구름 전용 크롬에 있는 가상상점 로그인 정보를 지울까요?" and "아직 지우지 않았어요" in said
            assert (await 사이트연결.확인("시험"))[0] is True and "쿠키지움 SID" not in T.나간것(t.기록)
            r = await 연결카드.동작(c["id"], "답", {"허락": False})
            assert r["카드"]["상태글"] == "안 함" and (await 사이트연결.확인("시험"))[0] is True and t.said[-1] == "알겠어요. 지우지 않았어요."
            said, c = await 연결카드.부탁말({"동작": "끊기", "곳": "시험"})
            r = await 연결카드.동작(c["id"], "답", {"허락": True})
            assert r["카드"]["상태글"] == "했어요" and "가상상점 로그인 정보를 지웠어요" in t.said[-1] and "쿠키지움 SID" in T.나간것(t.기록)
            assert (await 사이트연결.확인("시험"))[0] is False and json.loads(사실파일())["시험"]["연결"] is False
    돌림(go())


def test_blocked_site_and_no_chrome():
    async def go():
        async with 틀() as t:
            _said, c = await 연결카드.부탁말({"동작": "연결", "곳": "시험"})
            wid, 표 = await t.로그인(넣기=False)
            opened = []
            b = await t.m.막혔음(wid, 표, lambda u: opened.append(u) or True)
            assert b["ok"] and opened == ["https://login.example/"]
            card = 연결카드.카드들[c["id"]]
            assert card["상태"] == "멈춤" and card["상태글"] == "사이트가 막음" and "이 사이트가 자동 크롬을 막았어요" in card["진행"][-1]["글"]
            assert not any("확인됐어요" in x for x in t.said) and (await 사이트연결.확인("시험"))[0] is False

            wid, 표 = await t.로그인()
            await t.m.닫기(wid, 표)

            async def 없음():
                return None, "로그인 창을 띄울 크롬이 없어요."
            t.m.크롬고르기 = 없음
            assert (await 사이트연결.확인("시험")) == (None, "로그인 창을 띄울 크롬이 없어요.")
            assert json.loads(사실파일())["시험"]["연결"] is True, "확인하지 못했을 때는 사실을 바꾸지 않음"
            x = {x["id"]: x for x in await 연결카드.사이트목록()}["시험"]
            assert x["연결됨"] is False and "지금은 확인 못 함" in x["분류"], "확인하지 못했으면 연결됐다고 보여 주지 않음"
            said, _c = await 연결카드.부탁말({"동작": "상태", "곳": "시험"})
            assert "지금은 확인하지 못했어요" in said and not said.startswith("네")
            assert (await 사이트연결.읽기("시험", "메일")) == {"오류": "로그인 창을 띄울 크롬이 없어요."}
    돌림(go())


def test_real_table_is_safe():
    for k, s in 사이트연결.사이트표.items():
        assert k in 로그인창.로그인자리, k + ": 로그인 창 표에도 있어야 함"
        for u in list(s["읽을곳"].values()) + s["쿠키주소"] + [로그인창.로그인자리[k][1]]:
            assert u.startswith("https://") and "@" not in u and "?" not in u, u
        for u in s["읽을곳"].values():
            host = u.split("/")[2]
            assert any(host == d or host.endswith("." + d) for d in s["읽는도메인"]), u
    src = open(os.path.join(ROOT, "사이트연결.py"), encoding="utf-8").read()
    assert '"value"' not in src and ".get(\"value\")" not in src, "쿠키 값은 이 파일에서 읽지 않는다"
    assert 크롬통로.막힘말 == "이 사이트가 자동 크롬을 막았어요"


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
