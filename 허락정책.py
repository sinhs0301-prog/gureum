"""허락 정책 — 일의 종류마다 위험 등급(0 확인만 · 1 되돌릴 수 있음 · 2 바깥에 영향·되돌리기 힘듦 · 3 돈·계정·사람 · 9 결제)과 확인 문구.
결제는 언제나 묻는다. 모르는 종류도 묻는다. 단추 글로 종류를 짐작할 때 틀리면 '묻는' 쪽으로 틀린다."""
import re
기본단계 = 2
종류표 = {
    "조회": (0, "조회·확인"),
    "메일읽기": (0, "메일 읽기"),
    "일정확인": (0, "일정 확인"),
    "입력": (1, "칸 채우기"),
    "장바구니": (1, "장바구니 담기"),
    "출석체크": (1, "출석체크"),
    "응모": (1, "이벤트·퀴즈 응모"),
    "알림등록": (1, "마감 알림 걸기"),
    "예약확정": (2, "예약 확정"),
    "외부발송": (2, "메일·문의·문자 보내기"),
    "개인정보제공": (2, "개인정보 제공 동의"),
    "구독해지": (2, "구독·뉴스레터 해지"),
    "제출": (2, "신청서·민원 제출"),
    "게시": (2, "SNS 글·댓글·답글 올리기"),
    "DM보내기": (2, "DM(메시지) 보내기"),
    "팔로우": (2, "팔로우·팔로우 취소"),
    "좋아요": (2, "좋아요·공감 누르기"),
    "공유": (2, "공유·리포스트"),
    "이름없는단추": (2, "이름 없는 단추 누르기(무슨 단추인지 몰라 여쭘)"),
    "탈퇴": (3, "회원 탈퇴"),
    "전화": (3, "전화 걸기"),
    "결제": (9, "결제"),
}
밖으로종류 = {"외부발송", "게시", "DM보내기", "팔로우", "좋아요", "공유", "제출", "예약확정", "개인정보제공", "이름없는단추"}


def 물어야하나(종류, 단계=None, 항상밖으로=False):
    단계 = 단계 or 기본단계
    if 종류 == "결제":
        return True
    if 종류 not in 종류표:
        return True
    if 항상밖으로 and 종류 in 밖으로종류:
        return True
    위험 = 종류표[종류][0]
    if 단계 == 1:
        return True
    if 단계 == 2:
        return 위험 >= 2
    return 위험 >= 3

_KIND_RX = [
    ("결제", re.compile(r"(결제|구매|구입|주문하기|주문\s*완료|바로\s*구매|pay|checkout|place\s*order|purchase)", re.I)),
    ("탈퇴", re.compile(r"(탈퇴|계정\s*삭제|회원\s*해지|delete\s*account|close\s*account)", re.I)),
    ("구독해지", re.compile(r"(구독\s*해지|수신\s*거부|unsubscribe)", re.I)),
    ("예약확정", re.compile(r"(예약\s*(확정|하기|완료|신청)|예매\s*(하기|완료)|reserve|book\s*now)", re.I)),
    ("제출", re.compile(r"(제출|신청\s*하기|민원\s*신청|submit)", re.I)),
    ("공유", re.compile(r"(공유|리포스트|재게시|리트윗|인용|\b(share|repost|retweet|quote)\b)", re.I)),
    ("DM보내기", re.compile(r"(메시지|쪽지|\bdm\b|direct\s*message|\bmessages?\b)", re.I)),
    ("게시", re.compile(r"(게시|올리기|업로드|글\s*쓰기|새\s*(글|게시물|스레드)|답글|댓글|답장|\b(post|tweet|reply|comment|publish|upload|thread)\b)", re.I)),
    ("외부발송", re.compile(r"(보내기|전송|문의\s*(등록|하기)|send|post)", re.I)),
    ("개인정보제공", re.compile(r"(개인정보.{0,10}(제공|동의)|제3자)", re.I)),
    ("장바구니", re.compile(r"(장바구니|cart)", re.I)),
    ("출석체크", re.compile(r"(출석)", re.I)),
    ("응모", re.compile(r"(응모|참여하기)", re.I)),
    ("팔로우", re.compile(r"(팔로우|팔로잉|맞팔|\b(follow|following|unfollow)\b)", re.I)),
    ("좋아요", re.compile(r"(좋아요|공감|하트|추천\s*하기|\b(like|unlike|heart|favorite)\b)", re.I)),
]


def 버튼종류(글):
    t = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(글 or ""))
    for k, rx in _KIND_RX:
        if rx.search(t):
            return k
    return "조회"


def 위험(종류):
    return 종류표.get(종류, (2, 종류))[0]


def 허락문구(종류, 상세=None):
    d = dict(상세 or {})
    어디, 무엇, 얼마 = d.get("어디") or "", d.get("무엇") or "", d.get("얼마") or ""
    if 종류 == "결제":
        수단 = f" ({d['수단']})" if d.get("수단") else ""
        return f"{어디 or '(사이트 모름)'}에서 {무엇 or '(상품 모름)'}, {얼마 or '(금액 모름)'}{수단} — 결제할까요?" + (f" ({d['메모']})" if d.get("메모") else "")
    if 종류 in ("구독해지", "탈퇴") and 얼마:
        return f"{어디 or '(사이트 모름)'}에서 {무엇 or '(무엇 모름)'}({얼마}) — {'해지' if 종류 == '구독해지' else '탈퇴'}할까요?" + (f" ({d['메모']})" if d.get("메모") else "")
    이름 = 종류표.get(종류, (0, 종류))[1]
    뒤 = " ".join(x for x in (어디, 무엇) if x)
    return f"{뒤 + ' — ' if 뒤 else ''}{이름} 할까요?" + (f" ({d['메모']})" if d.get("메모") else "")
