"""웹 일을 하는 자리가 갈아끼워지는지 — 검색·읽기·영상 검색 도구가 웹자리.자리(설정 웹.자리)만 거치는지 본다(바깥으로 나가지 않음).
  python -X utf8 시험/test_웹자리.py"""
import asyncio
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("GUREUM_DATA", tempfile.mkdtemp(prefix="gureum_web_"))

import 기본도구  # noqa: E402
import 웹자리  # noqa: E402


class 가짜자리:
    이름 = "가짜"
    불린것 = []
    쓸수있음 = True

    def __init__(self, cfg):
        self.cfg = cfg

    def 준비됨(self):
        return (True, "") if 가짜자리.쓸수있음 else (False, "가짜 자리가 아직 준비되지 않았어요.")

    async def 검색(self, query, n=None, recent=None, user_text=""):
        가짜자리.불린것.append(("검색", query))
        return {"검색어": query, "결과": [{"제목": "가짜 자리 결과"}]}

    async def 읽기(self, url, focus=None):
        가짜자리.불린것.append(("읽기", url))
        return {"주소": url, "본문": "가짜 자리 본문"}

    async def 영상검색(self, query):
        가짜자리.불린것.append(("영상검색", query))
        return {"영상": []}


class _상태:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))


class _부름:
    def __init__(self, args):
        self.arguments, self.result = args, None

    async def result_callback(self, r):
        self.result = r


def _도구들(cfg):
    got, st = {}, _상태()
    기본도구.붙이기(lambda name, desc, props, req, fn, **kw: got.__setitem__(name, fn), st, cfg=cfg, jobs=None, out_dir="")
    return got, st


def _부르기(fn, **args):
    p = _부름(args)
    asyncio.run(fn(p))
    return p.result


def test_place_is_swappable():
    웹자리.등록부["가짜"] = 가짜자리
    try:
        tools, st = _도구들({"자리": "가짜"})
        가짜자리.불린것.clear()
        assert _부르기(tools["web_search"], query="가")["결과"][0]["제목"] == "가짜 자리 결과"
        assert _부르기(tools["read_page"], url="https://example.kr/a")["본문"] == "가짜 자리 본문"
        assert "영상" in _부르기(tools["youtube_search"], query="나")
        assert 가짜자리.불린것 == [("검색", "가"), ("읽기", "https://example.kr/a"), ("영상검색", "나")]
        assert [k["state"] for _e, k in st.events] == ["start", "done"] * 3, "진행 표시는 자리가 바뀌어도 그대로"
        가짜자리.쓸수있음 = False
        r = _부르기(tools["web_search"], query="다")
        assert r == {"오류": "가짜 자리가 아직 준비되지 않았어요."} and len(가짜자리.불린것) == 3, "준비 안 된 자리는 부르지 않고 까닭을 돌려줌"
    finally:
        가짜자리.쓸수있음 = True
        웹자리.등록부.pop("가짜", None)


def test_default_place_and_unknown_name():
    assert type(웹자리.자리({})).__name__ == "이PC" and type(웹자리.자리({"자리": "없는이름"})).__name__ == "이PC"
    assert 웹자리.자리({}).준비됨() == (True, "")


def test_tools_do_not_bypass_the_place():
    src = open(os.path.join(ROOT, "기본도구.py"), encoding="utf-8").read()
    assert not re.search(r"웹도구\.(web_search|read_page|youtube_search|_pc_|naver_|danawa_)", src), "검색·읽기·영상 검색은 웹자리를 거쳐야 함"
    body = open(os.path.join(ROOT, "구름_본체.py"), encoding="utf-8").read()
    assert "웹도구" not in body, "본체는 웹도구를 직접 부르지 않음"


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
                print("실패", k, str(ex)[:600])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
