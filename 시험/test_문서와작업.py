"""문서 만들기(엑셀 숫자·파워포인트·한글 내용)·아이폰 사진 안내·작업 취소 — 바깥으로 나가지 않고 이 PC 안에서만 본다.
  python -X utf8 시험/test_문서와작업.py"""
import asyncio
import os
import re
import sys
import atexit
import shutil
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

def _임시(prefix):
    """시험이 쓰는 임시 폴더 — 시험이 끝나면 지운다(임시 폴더에 쌓이지 않게)."""
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


TMP = _임시(prefix="gureum_doc_")
os.environ.setdefault("GUREUM_DATA", TMP)

import 기본도구  # noqa: E402
import 문서만들기  # noqa: E402
import 작업센터  # noqa: E402
import 첨부파일  # noqa: E402

글 = """# 가상 과일 가게 정리
## 이번 주 요점
- 가상 사과가 가장 많이 팔렸어요
- 가상 배는 값이 조금 올랐어요
## 가격표
| 품목 | 수량 | 값 | 비율 | 연락처 |
|---|---|---|---|---|
| 가상 사과 | 12 | 1,200원 | 40% | 001-002-003 |
| 가상 배 | 5 | 3,400원 | 35.5% | 0507 |
"""


def test_number_cells():
    f = 문서만들기.숫자로
    assert f("30000") == (30000, None) and f("30,000") == (30000, "#,##0") and f("1,200원") == (1200, '#,##0"원"')
    assert f("12.5%") == (0.125, "0.0%") and f("-1,200원")[0] == -1200 and f("3.14") == (3.14, "0.00")
    for keep in ("001-0002-0003", "0507", "007", "2026-12-24", "1234567890123456", "+82", "3개", "약 3만원", "1,23", "", "1.2.3"):
        assert f(keep) == (None, None), f"글자로 남아야 함: {keep!r} → {f(keep)}"


def test_xlsx_numbers_are_numbers():
    from openpyxl import load_workbook
    path, _doc = 문서만들기.make("xlsx", "가상 과일 가게", 글, TMP)
    ws = load_workbook(path)["표1"]
    rows = [[c.value for c in r] for r in ws.iter_rows(min_row=3)]
    assert rows[0] == ["품목", "수량", "값", "비율", "연락처"], rows[0]
    assert rows[1] == ["가상 사과", 12, 1200, 0.4, "001-002-003"] and rows[2] == ["가상 배", 5, 3400, 0.355, "0507"], rows[1:]
    assert ws["C4"].number_format == '#,##0"원"' and ws["D5"].number_format == "0.0%", "보이는 모양(원·%)은 칸 서식으로 남김"
    assert sum(r[2] for r in rows[1:]) == 4600, "엑셀에서 합계를 낼 수 있어야 함"


def test_pptx_and_hwpx_hold_the_content():
    from pptx import Presentation
    path, _doc = 문서만들기.make("pptx", "가상 과일 가게", 글, TMP)
    slides = []
    for s in Presentation(path).slides:
        t = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        t += [c.text for sh in s.shapes if getattr(sh, "has_table", False) and sh.has_table for r in sh.table.rows for c in r.cells]
        slides.append(" ".join(t))
    assert "가상 과일 가게" in slides[0] and any("가상 사과가 가장 많이 팔렸어요" in x for x in slides) and any("3,400원" in x and "가상 배" in x for x in slides), slides
    assert all(x.strip() != "가상 과일 가게 정리" for x in slides), "제목이 겹쳐 내용 없는 쪽이 생기면 안 됨"
    path, _doc = 문서만들기.make("hwpx", "가상 과일 가게", 글, TMP)
    z = zipfile.ZipFile(path)
    assert z.read("mimetype").startswith(b"application/hwp+zip")
    body = " ".join(re.findall(r"<hp:t[^>]*>([^<]+)</hp:t>", z.read("Contents/section0.xml").decode("utf-8")))
    for must in ("가상 과일 가게", "가상 배는 값이 조금 올랐어요", "가격표", "1,200원", "35.5%"):
        assert must in body, f"한글 파일에 없음: {must}"
    parts = 첨부파일.뽑기_hwpx(path)                                   # 만든 한글 파일을 첨부 읽기로 다시 읽어도 같은 내용
    assert "가상 사과가 가장 많이 팔렸어요" in "\n".join(p["글"] for p in parts)


def test_heic_without_optional_package_says_send_jpg():
    p = os.path.join(TMP, "사진.heic")
    with open(p, "wb") as f:
        f.write(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64)
    had = sys.modules.get("pillow_heif", "없었음")
    sys.modules["pillow_heif"] = None                               # 꾸러미가 없는 PC 흉내(import 가 실패함)
    try:
        try:
            첨부파일.그림_준비(p, os.path.join(TMP, "out.jpg"))
            raise AssertionError("오류가 나야 함")
        except ValueError as ex:
            assert "JPG 로 바꿔서 올려 주세요" in str(ex), str(ex)
        store = 첨부파일.첨부보관(root=os.path.join(TMP, "첨부"), log=lambda *_: None)
        meta, why = store.받기(open(p, "rb").read(), "사진.heic")
        assert meta and not why, why

        async def no_ai(*_a, **_k):
            raise AssertionError("못 연 사진으로 AI 를 부르면 안 됨")
        asyncio.run(store.준비(meta["id"], no_ai, no_ai))
        meta = store.정보(meta["id"])
        assert meta["상태"] == "실패" and "JPG 로 바꿔서 올려 주세요" in meta["오류"], meta
        assert "JPG 로 바꿔서 올려 주세요" in store.블록(meta), "AI 에게 가는 자료 줄에도 같은 안내"
    finally:
        if had == "없었음":
            sys.modules.pop("pillow_heif", None)
        else:
            sys.modules["pillow_heif"] = had


class _상태:
    def event(self, *_a, **_k):
        pass


class _부름:
    def __init__(self, args):
        self.arguments, self.result = args, None

    async def result_callback(self, r):
        self.result = r


def test_job_cancel():
    async def run():
        jobs = 작업센터.작업센터(os.path.join(TMP, "작업", "작업.json"))
        tools = {}
        기본도구.붙이기(lambda name, desc, props, req, fn, **kw: tools.__setitem__(name, fn), _상태(), cfg={}, jobs=jobs, out_dir=TMP)

        async def call(name, **a):
            p = _부름(a)
            await tools[name](p)
            return p.result

        r = await call("job_cancel")
        assert r["취소"] is False and "찾지 못했어요" in r["말"], r                 # 진행 중인 것이 없을 때
        done = jobs.new("문서", "끝난 일")
        jobs.finish(done["id"], "완료", result="x")
        assert (await call("job_cancel", id=done["id"]))["취소"] is False, "끝난 일은 취소되지 않음"
        assert jobs.get(done["id"])["상태"] == "완료"

        stopped = []

        async def long_work():
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                stopped.append(True)
                raise
        a = jobs.new("조사", "오래 걸리는 일 하나")
        jobs.tasks[a["id"]] = asyncio.ensure_future(long_work())
        await asyncio.sleep(0)
        r = await call("job_cancel")                                            # 하나뿐이면 id 없이도
        await asyncio.sleep(0.05)
        assert r == {"취소": True, "id": a["id"]} and stopped == [True] and jobs.get(a["id"])["상태"] == "취소", (r, stopped, jobs.get(a["id"]))

        b, c = jobs.new("조사", "둘 가운데 첫째"), jobs.new("조사", "둘 가운데 둘째")
        r = await call("job_cancel")
        assert r["취소"] is False and "어느 작업인지" in r["말"] and len(r["진행중"]) == 2, r   # 둘이면 고르게 되물음(아무거나 끄지 않음)
        assert jobs.get(b["id"])["상태"] == "진행중" and jobs.get(c["id"])["상태"] == "진행중"
        assert (await call("job_cancel", id=c["id"]))["취소"] is True and jobs.get(c["id"])["상태"] == "취소" and jobs.get(b["id"])["상태"] == "진행중"
        assert (await call("job_cancel", id="j999"))["취소"] is False

        soft = jobs.new("조사", "지금 하던 것만 마치고 멈추는 일", 부드러운취소=True)
        jobs.tasks[soft["id"]] = asyncio.ensure_future(asyncio.sleep(0.2))
        assert (await call("job_cancel", id=soft["id"]))["취소"] is True
        assert jobs.cancel_requested(soft["id"]) and jobs.get(soft["id"])["상태"] == "진행중", "부드러운 취소는 요청만 적고 일이 스스로 멈춤"
        st = await call("job_status")
        assert any(x["id"] == a["id"] and "취소" in str(x) for x in st["작업"]), st
        for t in list(jobs.tasks.values()):
            t.cancel()
    asyncio.run(run())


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
                print("실패", k, str(ex)[:700])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
