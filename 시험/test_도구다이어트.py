#!/usr/bin/env python3
"""시험 ⑰ 도구 다이어트(tool_search 지연 로딩 · 환각 모델코드 차단 · 알림 마크다운 정리 · 수정취소 판정)."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import 도구다이어트  # noqa: E402


class _FakeTool:
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    pool = [
        _FakeTool("get_time", "현재 시각과 날짜를 알려 준다"),
        _FakeTool("remember", "기억 저장"),
        _FakeTool("recall", "기억 조회"),
        _FakeTool("web_search", "웹 검색"),
        _FakeTool("tool_search", "전문 도구 검색"),
        _FakeTool("mail_list", "메일 목록 읽기"),
        _FakeTool("mail_send", "메일 보내기"),
        _FakeTool("parcel_tracker", "택배 배송 추적"),
        _FakeTool("subscription_tracker", "구독 갱신 관리"),
        _FakeTool("long_plan", "여행·프로젝트 장기 계획 관리"),
    ]

    # 1) 핵심/지연 분리 및 절감률 계산
    st_off = 도구다이어트.요약(pool, 지연켬=False)
    st_on = 도구다이어트.요약(pool, 지연켬=True)
    assert st_off["전체도구수"] == 10 and st_off["현재활성수"] == 10, st_off
    assert st_on["현재활성수"] == 5 and st_on["예상프롬프트절감률"] == 50.0, st_on

    # 2) 다국어 별칭 기반 도구 검색 (이미 활성인 핵심 도구는 제외)
    hits_ko = [f.name for f in 도구다이어트.도구_찾기(pool, "택배 배송 어디쯤 왔어?", 도구다이어트.핵심도구)]
    assert "parcel_tracker" in hits_ko, hits_ko
    hits_sub = [f.name for f in 도구다이어트.도구_찾기(pool, "구독 갱신 확인", 도구다이어트.핵심도구)]
    assert "subscription_tracker" in hits_sub, hits_sub
    hits_en = [f.name for f in 도구다이어트.도구_찾기(pool, "check my email inbox", 도구다이어트.핵심도구)]
    assert "mail_list" in hits_en and "mail_send" in hits_en, hits_en
    hits_ja = [f.name for f in 도구다이어트.도구_찾기(pool, "宅配状況を確認", 도구다이어트.핵심도구)]
    assert "parcel_tracker" in hits_ja, hits_ja

    # 3) 환각 모델코드 차단 (원문에 없는 S55C 차단, 단위 4K·원문 코드 S90C 허용)
    g1 = 도구다이어트.모델코드_환각검사("삼성 55인치 올레드 TV", "삼성 올레드 S55C")
    assert g1["차단됨"] is True and g1["안전검색어"] == "삼성 55인치 올레드 TV" and g1["지어낸코드"] == ["s55c"], g1
    g2 = 도구다이어트.모델코드_환각검사("삼성 55인치 올레드 TV", "삼성 55인치 4K OLED TV")
    assert g2["차단됨"] is False and g2["안전검색어"] == "삼성 55인치 4K OLED TV", g2
    g3 = 도구다이어트.모델코드_환각검사("삼성 올레드 S90C", "삼성 OLED S90C 55인치")
    assert g3["차단됨"] is False, g3

    # 4) 알림 마크다운 정리
    cleaned = 도구다이어트.알림글_정리("### **중요 알림** — `배송 완료` [보기](https://example.com)")
    assert cleaned == "중요 알림 — 배송 완료 보기", cleaned

    # 5) 수정·취소 발화 판정 (한/영/중/일)
    for ok_txt in ("내가 잘못 찾았어 수정해야 해", "기존 찾던 거 닫아줘", "cancel search", "搜错了", "検索キャンセル"):
        assert 도구다이어트.수정취소_판정(ok_txt) is True, ok_txt
    for no_txt in ("오늘 날씨 어때?", "치과 일정 추가해 줘"):
        assert 도구다이어트.수정취소_판정(no_txt) is False, no_txt

    print("도구다이어트 시험 통과 (5/5)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
