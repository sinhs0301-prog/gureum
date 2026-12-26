"""생활 비서(생활비서.py) · AI 단톡방(단톡방.py · 화면/room.html) 단위 시험 — 바깥 접속 0."""
import asyncio
import atexit
import datetime
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="gureum_life_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["GUREUM_DATA"] = _TMP

import 단톡방  # noqa: E402
import 생활비서  # noqa: E402


def test_life_routine_and_delay():
    base = datetime.date(2026, 12, 1)
    r1 = 생활비서.주기_추가("미용실 커트", 최근날짜="2026-10-20", 미리일=5, 지금=base)
    assert r1["ok"] and r1["항목"]["주기일"] == 42 and r1["다음예정"] == "2026-12-01"
    due = 생활비서.주기_목록(임박만=True, 지금=base)
    assert due["개수"] == 1 and due["목록"][0]["임박"] is True
    # 3회 이력이 쌓이면 실제 간격으로 주기가 자동 보정된다
    생활비서.주기_완료("미용실", 날짜="2026-11-19", 지금=base)
    r3 = 생활비서.주기_완료("미용실", 날짜="2026-12-19", 지금=base)
    assert r3["ok"] and r3["항목"]["주기일"] == 36   # round(42*0.5 + 30*0.5)
    # 항공편 지연 출발 역산
    d = 생활비서.지연_출발계산("OZ102", "14:30", 90, 공항전분=120, 이동분=60)
    assert d["ok"] and d["새출발"] == "16:00" and d["공항도착권장"] == "14:00" and d["집출발권장"] == "13:00"
    bad = 생활비서.지연_출발계산("OZ102", "25:99", 30)
    assert not bad["ok"]


def test_long_plan_and_taste_course():
    today = datetime.date(2026, 12, 20)
    p = 생활비서.계획_만들기("도쿄 가족여행", 종류="여행", 목표일="2026-12-26", 지금=today)
    assert p["ok"] and p["계획"]["전체수"] == 5 and p["계획"]["목표남은일"] == 6 and p["계획"]["진행률"] == 0
    u = 생활비서.계획_단계갱신("도쿄", 1, "완료", 지금=today)
    assert u["ok"] and u["계획"]["완료수"] == 1 and u["계획"]["진행률"] == 20
    lst = 생활비서.계획_목록(진행중만=True, 지금=today)
    assert lst["개수"] == 1
    # 취향 장소 저장 + 시간대 동선 정렬(브런치 -> 식당 -> 카페 -> 관광 -> 술집)
    생활비서.장소_저장("온천 공원", 지역="제주", 메모="산책 코스")
    생활비서.장소_저장("바다 뷰 카페", 지역="제주", 메모="드립 커피")
    생활비서.장소_저장("흑돼지 식당", 지역="제주", 메모="점심 맛집")
    생활비서.장소_저장("아침 베이글", 지역="제주", 메모="브런치")
    c = 생활비서.코스_짜기("제주", 최대개수=5)
    assert c["ok"] and c["후보수"] == 4
    kinds = [x["종류"] for x in c["코스"]]
    assert kinds == ["브런치", "식당", "카페", "관광"], kinds


def test_subscriptions_parcels_and_briefing():
    today = datetime.date(2026, 12, 20)
    assert 생활비서.구독_관리("추가", "스트리밍A", 13500, "KRW", 23, 지금=today)["ok"]
    assert 생활비서.구독_관리("추가", "클라우드B", 20, "USD", 5, 지금=today)["ok"]
    sub = 생활비서.구독_관리("목록", 지금=today)
    assert sub["ok"] and sub["월합계"] == {"KRW": 13500, "USD": 20}
    assert any(x["이름"] == "스트리밍A" and x["임박"] for x in sub["목록"])
    assert 생활비서.택배_관리("추가", "겨울 외투", "우체국", "1234-5678", 지금=today)["ok"]
    assert 생활비서.택배_관리("추가", "충전기", "CJ", "9999", 지금=today)["ok"]
    assert 생활비서.택배_관리("완료", "충전기", 지금=today)["ok"]
    pk = 생활비서.택배_관리("목록", 지금=today)
    assert pk["진행중수"] == 1 and pk["목록"][0]["물품명"] == "겨울 외투"
    # 원거리 일정 제안 + 오늘 브리핑
    br = 생활비서.브리핑_모으기(
        일정목록=[{"제목": "서울 강남 출장 미팅", "장소": "강남역"}, {"제목": "동네 산책", "장소": "부산 해운대"}],
        거주지역="부산", 지금=today,
    )
    assert br["ok"] and len(br["원거리제안"]) == 1 and "출장" in br["원거리제안"][0]
    assert len(br["구독갱신임박"]) == 1 and len(br["배송중택배"]) == 1 and len(br["장기계획_임박"]) == 1


def test_mail_important_filter():
    mails = [
        {"id": "m1", "보낸이": "notifications@instagram.example", "제목": "친구가 스토리를 추가했습니다", "날짜": "2026-12-25"},
        {"id": "m2", "보낸이": "promo@shop.example", "제목": "연말 특가 할인 쿠폰 (수신거부)", "날짜": "2026-12-25"},
        {"id": "m3", "보낸이": "booking@agoda.example", "제목": "호텔 예약 확정 및 결제 영수증", "날짜": "2026-12-25"},
        {"id": "m4", "보낸이": "delivery@courier.example", "제목": "주문하신 상품이 출고·배송 시작되었습니다", "날짜": "2026-12-25"},
        {"id": "m5", "보낸이": "billing@service.example", "제목": "구독 자동 결제 갱신 마감 안내", "날짜": "2026-12-25"},
    ]
    r = 생활비서.메일_중요분류(mails)
    assert r["ok"] and r["챙길메일수"] == 3 and r["건너뛴광고알림수"] == 2, r
    ids = [m["id"] for m in r["챙길메일"]]
    assert ids == ["m3", "m4", "m5"], ids
    assert "예약·여행" in r["챙길메일"][0]["갈래"] and "결제·영수증" in r["챙길메일"][0]["갈래"]


def test_multi_ai_room():
    brains = {
        "로컬AI": {"모델": "qwen3-local"},
        "보조AI": {"모델": "claude-demo"},
        "고장AI": {"모델": "broken-demo"},
    }

    async def fake_ask(name, cfg, msgs, max_tok):
        if name == "고장AI":
            raise RuntimeError("boom")
        if name == "로컬AI":
            return "<think>속생각</think>핵심 요약입니다."
        return "두 번째 AI 의견입니다."

    r = asyncio.run(단톡방.함께묻기("오늘 일정 정리해 줘", brains, fake_ask, lang="ko"))
    assert r["ok"] and r["참여수"] == 3 and r["성공수"] == 2 and r["안내"] == "", r
    by_name = {x["이름"]: x for x in r["응답"]}
    assert by_name["로컬AI"]["ok"] and by_name["로컬AI"]["답"] == "핵심 요약입니다."
    assert by_name["보조AI"]["ok"] and "두 번째" in by_name["보조AI"]["답"]
    assert not by_name["고장AI"]["ok"] and by_name["고장AI"]["오류"] == "RuntimeError"

    # AI 가 1개뿐이면 친절한 추가 안내를 함께 돌려준다
    r1 = asyncio.run(단톡방.함께묻기("안녕", {"로컬AI": {"모델": "qwen3-local"}}, fake_ask, lang="en"))
    assert r1["ok"] and r1["참여수"] == 1 and "Only 1 AI" in r1["안내"], r1

    # 화면/room.html 존재 및 4개 국어 키 확인
    room_html = open(os.path.join(ROOT, "화면", "room.html"), encoding="utf-8").read()
    for token in ("/api/room/state", "/api/room/ask", "gureum-handoff", "Multi-AI Room", "多 AI 群聊室", "マルチ AI ルーム"):
        assert token in room_html, token


def test_recent_alerts_and_fallback():
    t0 = datetime.datetime(2026, 12, 26, 13, 28, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
    fake_tok = "s" + "k-" + "test00000000000000000000"
    r1 = 생활비서.알림_기록(
        "중요 메일 알림",
        f'support@vendor.example "Your ticket has a new reply: GENERAL_Missing item" — {fake_tok}',
        종류="메일", 출처="지메일",
        원문={"보낸이": "support@vendor.example", "제목": "Your ticket has a new reply: GENERAL_Missing item"},
        지금=t0,
    )
    assert r1["ok"] and r1["새항목"] is True and fake_tok not in r1["항목"]["내용"], r1
    # 60초 안 같은 알림은 중복 기록하지 않는다
    r2 = 생활비서.알림_기록(
        "중요 메일 알림",
        f'support@vendor.example "Your ticket has a new reply: GENERAL_Missing item" — {fake_tok}',
        종류="메일", 출처="지메일",
        지금=t0 + datetime.timedelta(seconds=20),
    )
    assert r2["ok"] and r2["새항목"] is False and r2["항목"]["번호"] == r1["항목"]["번호"], r2
    # 검색어가 일치하면 해당 알림을 돌려준다
    q1 = 생활비서.알림_최근(개수=5, 검색어="missing item")
    assert q1["ok"] and q1["개수"] == 1 and q1["일치없음_전체반환"] is False
    assert q1["알림"][0]["원문"]["보낸이"] == "support@vendor.example"
    # 영문 제목을 한글 낱말('분실')로 물어도 빈 목록 대신 최신 알림을 돌려줘 문맥을 이어갈 수 있다
    q2 = 생활비서.알림_최근(개수=5, 검색어="분실")
    assert q2["ok"] and q2["일치없음_전체반환"] is True and q2["개수"] >= 1 and "Missing item" in q2["알림"][0]["내용"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fails = 0
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            try:
                v()
                print("통과", k)
            except Exception as ex:  # noqa: BLE001
                fails += 1
                print("실패", k, type(ex).__name__, str(ex)[:500])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
