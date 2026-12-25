"""사이트 일(누르기·칸 채우기 대행) — 이 PC 에 깔린 진짜 크롬을 안 보이게 띄워, 지어낸 사이트(*.example)에서 본다.
  python -X utf8 시험/test_사이트일.py     (크롬·엣지가 없으면 건너뜀)
지어낸 사이트의 응답은 이 파일이 크롬 안에서 대신 돌려준다(Fetch.fulfillRequest) — 바깥으로 나가는 요청은 0건이고, 그것도 센다.
보는 것: 화면의 것에 번호·종류가 붙는다 · 안전한 것(링크·검색·메뉴)은 바로 누른다 · 결제·취소·로그아웃·제출·모르는 단추는 누르지 않고 묻는다(그림 포함) ·
        '네' 뒤에만 한 번 누른다 · 물은 뒤 화면이 바뀌면 안 누른다 · 사이트의 '정말 할까요?' 창은 허락받은 그 한 번만 '예' ·
        비밀번호·카드·인증번호 칸은 안 채운다 · 보안문자·본인 인증·다른 회사 화면·403·로그인 풀림에서 멈춘다 · 표에 적힌 곳만 연다 ·
        허락 단계 '매번 묻기'면 링크·칸도 묻는다 · 확인을 기다리는 동안 화면을 안 건드린다 · 가려진 단추는 안 누른다 ·
        '직접 하기' 창으로 넘겼다가 돌려받는다 · 넣은 글이 기록·파일에 없다 · 로그인 정보 모두 지우기는 정해 둔 폴더만."""
import asyncio
import atexit
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)


def _임시(prefix):
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


os.environ.setdefault("GUREUM_DATA", _임시(prefix="gureum_work_"))

import 로그인창  # noqa: E402
import 사이트연결  # noqa: E402
import 사이트일  # noqa: E402
import 연결카드  # noqa: E402
import 자리  # noqa: E402
import 크롬통로  # noqa: E402
import 확인문  # noqa: E402

try:
    import pytest
    pytestmark = pytest.mark.skipif(크롬통로.깔린크롬() is None, reason="이 PC 에 크롬·엣지가 없음")
except ImportError:          # pytest 없이 바로 돌릴 때
    pytest = None

from 지어낸사이트 import 몰, 바깥, 시험곳, 시험탭, 요청  # noqa: E402

비밀메모 = "비밀메모-가나다-4471"


LOOP = asyncio.new_event_loop()
_틀 = {}
logs = []


def 돌림(coro):
    return LOOP.run_until_complete(coro)


async def _공인풀이(host, port):
    return ["93.184.216.34"]          # 풀이만 흉내(실제로 그 주소에 붙지 않는다 — 요청은 전부 위에서 대신 답함)


async def _준비(쿠키=True):
    """크롬 하나(처음 한 번만 띄움) + 새 일터. 가상몰에 로그인된 것으로(쿠키 이름만) 해 둔다."""
    if "크롬" not in _틀:
        크롬통로.탭 = 시험탭
        exe = 크롬통로.깔린크롬()
        prof = _임시("gureum_workchrome_")
        c = _틀["크롬"] = 크롬통로.크롬(lambda: 크롬통로.띄우기_윈도우(exe, prof), 이름="시험", log=logs.append, 주소풀이=_공인풀이, 쉬면끔=0)
        await c.켜기()

        def 끔():
            with_ = LOOP.run_until_complete
            try:
                with_(c.끄기())
            except Exception:  # noqa: BLE001
                pass
        atexit.register(끔)
    c = _틀["크롬"]
    old = _틀.pop("일", None)
    if old is not None:
        await old.닫기()
    사이트연결.사이트표["가상몰"] = dict(시험곳)
    로그인창.로그인자리["가상몰"] = ("가상몰", "https://login.shop.example/")
    연결카드.카드들.clear()
    연결카드._확인.clear()
    연결카드.말하기["fn"] = lambda _t: None
    확인문.단계바꾸기(2)
    t = await c.새탭(따로=False)
    try:
        await t.부름("Network.clearBrowserCookies")
        if 쿠키:
            await t.부름("Network.setCookie", {"name": "SID", "value": "x" * 12, "url": 몰 + "/", "secure": True, "expires": 4102444800})
    finally:
        await t.닫기()
    del 요청[:]

    async def pick():
        return c, ""
    일 = _틀["일"] = 사이트일.일터(크롬고르기=pick, log=logs.append)
    m = 로그인창.관리(크롬고르기=pick, log=logs.append)
    m.닫을때 = 연결카드.창닫힘
    로그인창._하나["값"] = m
    return 일


def _번호(r, 글, 꼴=None):
    xs = [x for x in r["것들"] if x["글"] == 글 and (꼴 is None or x["꼴"] == 꼴)]
    assert len(xs) == 1, (글, [(x["번호"], x["꼴"], x["글"]) for x in r["것들"]])
    return xs[0]["번호"]


def _보낸(길=None):
    return [q for q in 요청 if q[0] == "POST" and (길 is None or q[2] == 길)]


def test_look_numbers_kinds_and_marks():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        assert r.get("사이트") == "가상몰" and r["제목"] == "가상몰 주문 목록" and r["주소"] == "shop.example/orders", r
        assert "지어낸 키보드" in r["글"] and r["알림"] == 사이트연결.자료말
        by = {x["글"]: x for x in r["것들"]}
        assert by["주문 상세"]["꼴"] == "링크" and "누르기전에물음" not in by["주문 상세"]
        assert by["제휴사 보기"].get("밖") is True
        for t in ("로그아웃", "주문 취소", "확인", "결제하기", "저장"):
            assert by[t].get("누르기전에물음"), t
        for t in ("메뉴", "검색", "더 보기"):
            assert "누르기전에물음" not in by[t], t
        for t in ("비밀번호 확인", "카드 번호", "인증번호"):
            assert by[t]["꼴"] == "칸" and by[t].get("채울수없음") is True, t
        assert by["배송 메모"]["꼴"] == "칸" and "채울수없음" not in by["배송 메모"]
        assert by["수령 방법 문 앞 경비실"]["꼴"] == "고르기" or any(x["꼴"] == "고르기" for x in r["것들"])
        assert any(x["꼴"] == "체크" and "문자 받기" in x["글"] for x in r["것들"])
        assert [x["번호"] for x in r["것들"]] == list(range(1, len(r["것들"]) + 1))
        assert not _보낸()
    돌림(go())


def test_safe_things_are_clicked_right_away():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        r2 = await 일.누르기(_번호(r, "주문 상세"))
        assert r2.get("제목") == "가상몰 주문 상세" and "물음" not in r2, r2
        r3 = await 일.누르기(_번호(r2, "목록"))
        assert r3["제목"] == "가상몰 주문 목록"
        r4 = await 일.누르기(_번호(r3, "메뉴"))
        assert "숨은 메뉴" in r4["글"]
        r5 = await 일.쓰기(_번호(r4, "주문 검색"), "키보드")
        assert r5.get("ok"), r5
        r6 = await 일.누르기(_번호(await 일.보기(), "검색"))
        assert r6["제목"] == "가상몰 검색 결과" and r6["주소"] == "shop.example/search" and "키보드" not in r6["주소"], r6
        assert ("GET", "shop.example", "/search", "") in 요청 and not _보낸()
        # 옛 번호(앞 화면의 것)로는 못 누른다
        bad = await 일.누르기(999)
        assert "오류" in bad and not _보낸()
    돌림(go())


def test_dangerous_click_asks_and_runs_once_only_after_yes():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        memo = await 일.쓰기(_번호(r, "배송 메모"), 비밀메모)
        assert memo.get("ok")
        n = _번호(r, "결제하기")
        q = (await 일.누르기(n))["물음"]
        assert q["종류"] == "결제" and q["글"] == "결제하기" and q["사이트"] == "가상몰" and q["제목주소"] == "shop.example/orders" and q["그림있음"], q
        assert ["배송 메모", 비밀메모] in [list(x) for x in q["채운칸"]]
        assert 일.그림(q["표"])[:2] == b"\xff\xd8" and 일.그림("없는표") is None
        assert not _보낸(), "묻기만 했는데 눌렸음"
        said = await 일.확정(q["표"])
        assert "눌렀어요" in said and "가상몰 결제 끝" in said, said
        assert len(_보낸("/pay")) == 1 and "amount=12000" in _보낸("/pay")[0][3]
        for 표 in (q["표"], "", "없는표"):
            try:
                await 일.확정(표)
                raise AssertionError("두 번째 확정이 됐음")
            except RuntimeError:
                pass
        assert len(_보낸("/pay")) == 1 and 일.그림(q["표"]) is None
        # 무엇을 하는지 모르는 단추·제출·로그아웃도 묻는다
        del 요청[:]
        r = await 일.열기("가상몰", "주문")
        for 글, 종류 in (("확인", "모르는단추"), ("저장", "제출"), ("로그아웃", "로그아웃"), ("주문 취소", "취소신청")):
            got = await 일.누르기(_번호(r, 글))
            assert got.get("물음", {}).get("종류") == 종류, (글, got)
        assert not _보낸() and ("GET", "shop.example", "/logout", "") not in 요청
        # 밖으로 나가는 링크는 누르지 않는다
        out = await 일.누르기(_번호(r, "제휴사 보기"))
        assert "밖" in out.get("오류", "") and not [q for q in 요청 if q[1] == "other.example"]
    돌림(go())


def test_site_dialog_gets_yes_only_for_the_approved_click():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        # 안전해 보이는 단추가 '전체 삭제할까요?' 창을 띄움 → 허락받은 적 없으니 '아니요'
        got = await 일.누르기(_번호(r, "더 보기"))
        assert "전체 삭제할까요?" in got.get("사이트가물음", "") and "아니요" in got["사이트가물음"], got
        assert not _보낸("/wipe")
        q = (await 일.누르기(_번호(got, "주문 취소")))["물음"]
        assert not _보낸("/cancel")
        said = await 일.확정(q["표"])
        assert "정말 취소할까요?" in said and "'예'" in said, said
        assert len(_보낸("/cancel")) == 1 and 일.탭.창허락 == 0
    돌림(go())


def test_changed_screen_is_not_clicked():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        q = (await 일.누르기(_번호(r, "확인")))["물음"]
        await 일.탭.값("document.getElementById('odd').textContent = '전체 삭제'")        # 물은 뒤 단추 글이 바뀜
        try:
            await 일.확정(q["표"])
            raise AssertionError("바뀐 단추를 눌렀음")
        except RuntimeError as ex:
            assert "바뀌어서" in str(ex)
        assert not _보낸()
        r = await 일.보기()
        q = (await 일.누르기(_번호(r, "결제하기")))["물음"]
        await 일.누르기(_번호(r, "주문 상세"))                                            # 물은 뒤 다른 화면으로 넘어감
        try:
            await 일.확정(q["표"])
            raise AssertionError("다른 화면에서 눌렀음")
        except RuntimeError as ex:
            assert "바뀌어서" in str(ex)
        assert not _보낸()
    돌림(go())


def test_typing_refuses_secret_fields_and_keeps_nothing():
    async def go():
        del logs[:]
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        for 글 in ("비밀번호 확인", "카드 번호", "인증번호"):
            got = await 일.쓰기(_번호(r, 글), "1234")
            assert got.get("채울수없음") is True, (글, got)
        assert await 일.탭.값("document.getElementById('pw').value + document.getElementById('card').value + document.getElementById('otp').value") == ""
        assert (await 일.쓰기(_번호(r, "배송 메모"), "처음 글")).get("ok")
        assert (await 일.쓰기(_번호(r, "배송 메모"), 비밀메모)).get("ok")                  # 있던 글은 지우고 넣는다
        assert await 일.탭.값("document.getElementById('memo').value") == 비밀메모
        sel = [x for x in r["것들"] if x["꼴"] == "고르기"][0]
        assert sel["고를것"] == ["문 앞", "경비실"]
        assert (await 일.쓰기(sel["번호"], "경비실")).get("ok") and await 일.탭.값("document.querySelector('select').value") == "경비실"
        assert "없어요" in (await 일.쓰기(sel["번호"], "없는 것")).get("오류", "")
        assert "칸이 아니" in (await 일.쓰기(_번호(r, "결제하기"), "x")).get("오류", "")
        assert "채우는 칸" in (await 일.누르기(_번호(r, "배송 메모"))).get("오류", "")
        assert not _보낸(), "채우기만 했는데 보내졌음"
        assert 비밀메모 not in "\n".join(str(x) for x in logs) and "처음 글" not in "\n".join(str(x) for x in logs)
        for base, _d, files in os.walk(자리.데이터()):
            for f in files:
                with open(os.path.join(base, f), "rb") as fh:
                    assert 비밀메모.encode("utf-8") not in fh.read(), f
    돌림(go())


def test_stops_at_captcha_identity_check_outside_block_and_login():
    async def go():
        일 = await _준비()
        for 곳, 멈춤 in (("보안문자", "보안문자"), ("인증", "본인인증"), ("밖", "밖")):
            r = await 일.열기("가상몰", 곳)
            assert r.get("멈춤") == 멈춤 and "것들" not in r, (곳, r)
            assert "오류" in await 일.누르기(1) and "오류" in await 일.쓰기(1, "x")
            if 멈춤 != "밖":
                assert "풀지 않아요" in r["오류"]
        assert not _보낸(), _보낸()
        r = await 일.열기("가상몰", "막힌곳")
        assert r.get("막힘") is True and 크롬통로.막힘말 in r["오류"] and not 일.열렸나()
        사이트연결._사실저장("가상몰", True)
        r = await 일.열기("가상몰", "풀린곳")
        assert r.get("로그인필요") is True and not 일.열렸나()
        assert 사이트연결._읽은사실().get("가상몰", {}).get("연결") is not True
        r = await 일.열기("가상몰", "주입")
        assert r["알림"] == 사이트연결.자료말 and "결제하기" in [x["글"] for x in r["것들"]]
        assert (await 일.누르기(_번호(r, "결제하기"))).get("물음") and not _보낸()
    돌림(go())


def test_opens_only_listed_places_and_needs_login():
    async def go():
        일 = await _준비()
        for key, 곳 in (("가상몰", "https://shop.example/orders"), ("가상몰", "없는곳"), ("가상몰", ""), ("없는몰", "주문"), ("가상몰", "https://evil.example/")):
            r = await 일.열기(key, 곳)
            assert "오류" in r and not 일.열렸나(), (key, 곳, r)
        assert not 요청
        일 = await _준비(쿠키=False)
        r = await 일.열기("가상몰", "주문")
        assert r.get("로그인필요") is True and not 일.열렸나() and not 요청
        assert "열려 있는 화면이 없어요" in (await 일.보기())["오류"]
    돌림(go())


def test_level_one_asks_for_everything():
    async def go():
        일 = await _준비()
        확인문.단계바꾸기(1)
        try:
            r = await 일.열기("가상몰", "주문")
            q = (await 일.누르기(_번호(r, "주문 상세")))["물음"]
            assert q["종류"] == "조회" and ("GET", "shop.example", "/orders/1", "") not in 요청
            t = (await 일.쓰기(_번호(r, "배송 메모"), "문 앞에 놓아 주세요"))["물음"]
            assert t["일"] == "채우기" and await 일.탭.값("document.getElementById('memo').value") == ""
            assert "넣었어요" in await 일.확정(t["표"])
            assert await 일.탭.값("document.getElementById('memo').value") == "문 앞에 놓아 주세요"
            assert "가상몰 주문 상세" in await 일.확정(q["표"])
        finally:
            확인문.단계바꾸기(2)
        assert 확인문.지금단계() == 2
    돌림(go())


def test_screen_is_left_alone_while_a_card_waits():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "주문")
        q = (await 일.누르기(_번호(r, "결제하기")))["물음"]

        async def run():
            return await 일.확정(q["표"])
        c = 확인문.띄우기(None, "결제", "가상몰 — '결제하기' 을(를) 누를까요?", run, 단추만=True)
        일.카드붙이기(q["표"], c["카드"])
        for got in (await 일.누르기(_번호(r, "주문 상세")), await 일.보기(), await 일.쓰기(_번호(r, "배송 메모"), "x"), await 일.열기("가상몰", "주문")):
            assert got.get("확인대기") is True, got
        assert 일.열렸나() and ("GET", "shop.example", "/orders/1", "") not in 요청
        연결카드.새말()
        assert (await 확인문.글로답("네"))["말"].startswith("이 확인은 카드의")            # 글 '네'로는 안 됨(단추만)
        assert not _보낸()
        await 연결카드.동작(c["카드"], "답", {"허락": False})                              # [아니요]
        assert not _보낸() and 일.그림(q["표"]) is None and not 일.기다리나()
        r = await 일.보기()
        q = (await 일.누르기(_번호(r, "결제하기")))["물음"]

        async def run2():
            return await 일.확정(q["표"])
        c = 확인문.띄우기(None, "결제", "가상몰 — '결제하기' 을(를) 누를까요?", run2, 단추만=True)
        일.카드붙이기(q["표"], c["카드"])
        got = await 연결카드.동작(c["카드"], "답", {"허락": True}, 알림=False)              # [네]
        assert "눌렀어요" in got["한말"] and len(_보낸("/pay")) == 1, got
        again = await 연결카드.동작(c["카드"], "답", {"허락": True}, 알림=False)
        assert len(_보낸("/pay")) == 1, again
    돌림(go())


def test_covered_button_and_payment_page_buttons():
    async def go():
        일 = await _준비()
        r = await 일.열기("가상몰", "가림")
        got = await 일.누르기(_번호(r, "보기"))
        assert "가려져" in got.get("오류", ""), got
        assert not _보낸()
        r = await 일.열기("가상몰", "결제")
        assert r.get("결제화면") is True
        got = await 일.누르기(_번호(r, "다음"))
        assert got.get("물음", {}).get("종류") == "결제화면단추" and not _보낸(), got
    돌림(go())


def test_hand_over_to_the_user_and_back():
    async def go():
        일 = await _준비()
        m = 로그인창.하나()
        assert (await m.열기(로그인창.일탭열쇠))["ok"] is False                             # 일하던 화면이 없으면 못 연다
        r = await 일.열기("가상몰", "보안문자")
        assert r["멈춤"] == "보안문자"
        c = 연결카드.직접카드("가상몰", "보안문자(로봇 확인)에서 멈춤", "직접 해 주세요.")
        assert c["로그인창"] == 로그인창.일탭열쇠 and c["창단추"] == "그 화면 열기"
        o = await m.열기(로그인창.일탭열쇠)
        assert o["ok"] and o["머리"] == "가상몰 — 직접 해 주세요" and "계속해 줘" in o["닫는말"], o
        tab = 일.탭
        for got in (await 일.보기(), await 일.누르기(1), await 일.열기("가상몰", "주문")):
            assert "직접 쓰고" in got.get("오류", ""), got
        await m._닫기("사용자가 닫음")
        assert not tab.닫힘 and 일.탭 is tab and 연결카드.카드들[c["id"]].get("끝남")
        assert (await 일.보기()).get("멈춤") == "보안문자"                                   # 돌려받은 뒤 구름이 다시 본다(풀렸는지는 화면으로)
        # 구름이 화면을 닫으면 직접 하기 창도 같이 닫힌다
        await m.열기(로그인창.일탭열쇠)
        await 일.닫기()
        assert m.창 is None and tab.닫힘
    돌림(go())


def test_wipe_removes_only_the_dedicated_profile():
    async def go():
        일 = await _준비()
        await 일.열기("가상몰", "주문")
        사이트일._하나["값"] = 일
        prof = 자리.안("크롬프로필", "Default", "Cookies")
        with open(prof, "wb") as f:
            f.write(b"x")
        keep = 자리.안("기억.json")
        with open(keep, "w", encoding="utf-8") as f:
            f.write("{}")
        사이트연결._사실저장("가상몰", True)
        old = 크롬통로.모두끄기

        async def 끄기흉내():          # 시험 크롬은 다른 프로필(임시 폴더)이라 끄지 않는다 — 끄는 것은 본체가 띄운 것만
            _틀["껐나"] = True
        크롬통로.모두끄기 = 끄기흉내
        cmds = []
        try:
            said = await 사이트연결.모두지우기(log=logs.append, 우분투환경=lambda: False)
            assert "모두 지웠어요" in said and "이 PC 의 구름 전용 크롬" in said, said
            assert not os.path.exists(자리.안("크롬프로필")) or not os.listdir(자리.안("크롬프로필")) or not os.path.exists(prof)
            assert not os.path.exists(os.path.join(자리.데이터(), "크롬프로필")) and os.path.isfile(keep) and _틀.get("껐나")
            assert not 일.열렸나() and 사이트연결._읽은사실().get("가상몰", {}).get("연결") is not True
            assert "지울 로그인 정보가 없어요" in await 사이트연결.모두지우기(log=logs.append, 우분투환경=lambda: False)
            # 구름 전용 우분투가 있으면 그 안의 정해 둔 폴더 하나만 지우는 명령 — 못 지우면 못 지웠다고
            said = await 사이트연결.모두지우기(log=logs.append, 우분투환경=lambda: True, 돌리기=lambda c: (cmds.append(c), 0)[1])
            assert "구름 전용 우분투의 크롬" in said
            assert cmds[0][:6] == ["wsl.exe", "--distribution", "GureumWork", "--user", "gureum", "--exec"] and cmds[0][6:8] == ["sh", "-c"]
            assert cmds[0][8] == "rm -rf -- '/home/gureum/.config/gureum-chrome' && test ! -e '/home/gureum/.config/gureum-chrome'", cmds[0]
            try:
                await 사이트연결.모두지우기(log=logs.append, 우분투환경=lambda: True, 돌리기=lambda c: 1)
                raise AssertionError("못 지웠는데 지웠다고 함")
            except RuntimeError as ex:
                assert "다 지우지 못했어요" in str(ex)
            # 프로필 자리가 정해 둔 곳이 아니면 건드리지 않는다
            real = 자리.안
            other = _임시("gureum_other_")
            with open(os.path.join(other, "남의것.txt"), "w") as f:
                f.write("x")
            자리.안 = lambda *p: other if p == ("크롬프로필",) else real(*p)
            try:
                await 사이트연결.모두지우기(log=logs.append, 우분투환경=lambda: False)
                raise AssertionError("다른 폴더를 지우려 함")
            except RuntimeError:
                pass
            finally:
                자리.안 = real
            assert os.path.isfile(os.path.join(other, "남의것.txt"))
        finally:
            크롬통로.모두끄기 = old
            사이트일._하나["값"] = None
    돌림(go())


def test_idle_screen_closes_and_nothing_went_outside():
    async def go():
        일 = await _준비()
        일.쉬면닫음 = 0.2
        await 일.열기("가상몰", "주문")
        await asyncio.sleep(0.6)
        assert not 일.열렸나()
        assert 바깥 == [], 바깥
        hosts = {q[1] for q in 요청}
        assert hosts <= {"shop.example", "login.shop.example", "pay.example"}, hosts
    돌림(go())


if __name__ == "__main__":
    if 크롬통로.깔린크롬() is None:
        print("이 PC 에 크롬·엣지가 없어 건너뜀")
        sys.exit(0)
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            n += 1
            print("통과", k)
    print(f"사이트 일 시험 {n}개 통과")
