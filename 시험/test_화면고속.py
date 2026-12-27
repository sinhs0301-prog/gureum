#!/usr/bin/env python3
"""고속 화면 제어(화면고속.py) 단위 시험 — 4단 역할 배분 · 단축 실행 · OS 변화 판정 · 묶음 안전 문지기 · 안내 모드."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import 화면고속  # noqa: E402


def test_role_routing():
    r1 = 화면고속.역할_선택(단계=1, 실패수=0)
    assert r1["역할"] == "motor" and r1["추론강도"] == "low", r1
    r2 = 화면고속.역할_선택(단계=2, 실패수=1)
    assert r2["역할"] == "decide" and r2["추론강도"] == "high", r2
    r3 = 화면고속.역할_선택(단계=3, 실패수=2)
    assert r3["역할"] == "brain" and r3["추론강도"] == "high", r3


def test_fast_shortcuts_and_compound_guard():
    apps = ["계산기", "설정", "Chrome", "메모장"]
    s1 = 화면고속.단축_찾기("계산기 열어줘", 플랫폼="android", 앱목록=apps)
    assert s1 and s1["단축"] is True and s1["동작"]["act"] == "open" and s1["동작"]["app"] == "계산기", s1
    s2 = 화면고속.단축_찾기("홈으로 가줘", 플랫폼="android", 앱목록=apps)
    assert s2 and s2["동작"]["act"] == "key" and s2["동작"]["key"] == "home", s2
    s3 = 화면고속.단축_찾기("뒤로 가줘", 플랫폼="android", 앱목록=apps)
    assert s3 and s3["동작"]["key"] == "back", s3
    # 복합·위험 지시는 단축 금지(일반 판단 루프로 넘김)
    assert 화면고속.단축_찾기("계산기 열고 7 눌러줘", 플랫폼="android", 앱목록=apps) is None
    assert 화면고속.단축_찾기("설정에서 결제해줘", 플랫폼="android", 앱목록=apps) is None


def test_os_diff_verify():
    v0 = 화면고속.변화_판정(None, {"창제목": "메모장", "초점": "편집", "요소": ["저장"]})
    assert v0["바뀜"] is True and v0["종류"] == "첫관찰"
    same = {"창제목": "메모장", "초점": "편집", "요소": ["저장"], "화면해시": "aaa"}
    v1 = 화면고속.변화_판정(same, dict(same))
    assert v1["바뀜"] is False and v1["종류"] == "변화없음"
    v2 = 화면고속.변화_판정(same, {"창제목": "다른 이름으로 저장", "초점": "파일이름", "요소": ["저장", "취소"], "화면해시": "bbb"})
    assert v2["바뀜"] is True and "창전환" in v2["목록"] and "요소변화" in v2["목록"]


def test_batch_safety_guide_and_human_yield():
    # 1) 물리적 사람 입력 → 즉시 양보
    hy = 화면고속.묶음_검사([{"act": "click", "label": "검색"}], 사람입력=True)
    assert hy["상태"] == "사람양보" and hy["실행"] == [] and hy["클릭없음"] is True

    # 2) 연속 묶음 중 위험 동작(결제) 직전에서 멈추고 확인 요청
    b1 = 화면고속.묶음_검사([
        {"act": "click", "label": "검색창", "x": 100, "y": 50},
        {"act": "type", "label": "검색창", "text": "키보드"},
        {"act": "click", "label": "바로 결제"},
        {"act": "key", "key": "enter"},
    ], 목표="키보드 검색")
    assert b1["상태"] == "확인대기" and len(b1["실행"]) == 2 and b1["확인필요"] is not None, b1

    # 3) 비밀번호 칸 즉시 차단
    b2 = 화면고속.묶음_검사([{"act": "type", "label": "비밀번호 입력", "text": "1234"}])
    assert b2["상태"] == "차단됨" and b2["실행"] == [] and len(b2["차단"]) == 1, b2

    # 4) 안내 모드(Guide Mode) → 실제 클릭 없이 highlight 변환
    g1 = 화면고속.묶음_검사([{"act": "click", "label": "프록시 설정", "x": 320, "y": 240}], 안내모드=True)
    assert g1["상태"] == "안내표시" and g1["클릭없음"] is True and g1["실행"][0]["act"] == "highlight", g1


def test_combined_fast_plan():
    p = 화면고속.빠른계획("크롬 열어줘", 플랫폼="desktop", 앱목록=["Chrome", "메모장"])
    assert p["ok"] and p["단축"] is not None and p["역할"]["추론강도"] == "low" and p["실행"][0]["app"] == "Chrome", p


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tests = [
        test_role_routing,
        test_fast_shortcuts_and_compound_guard,
        test_os_diff_verify,
        test_batch_safety_guide_and_human_yield,
        test_combined_fast_plan,
    ]
    for fn in tests:
        fn()
        print("  통과:", fn.__name__)
    print(f"고속 화면 제어 시험 {len(tests)}/{len(tests)} 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
