"""웹 일을 '어디서' 하는가 — 갈아끼우는 자리. 검색·페이지 읽기·영상 검색은 이 자리를 거쳐서만 한다.
지금은 하나: '이PC' = 이 PC 가 공개 웹페이지를 직접 읽음(웹도구.py).
나중에 브라우저가 도는 곳이 바뀌면(예: 안 보이는 전용 브라우저, PC 안 우분투의 브라우저) 같은 세 함수(검색·읽기·영상검색)를 가진 자리를
하나 더 만들어 등록부에 넣고 설정 웹.자리 만 바꾸면 된다. 도구 이름·인자·결과 꼴, 진행 표시, 주소 줄이기, 막기(이 PC·집 안 주소 안 열기)는 그대로다.
날씨·대기질·환율은 브라우저가 아니라 공개 자료를 받는 일이라 이 자리와 상관없다."""
import 웹도구


class 이PC:
    이름 = "이 PC 에서 직접"

    def __init__(self, cfg):
        self.cfg = cfg or {}

    def 준비됨(self):
        """→ (쓸 수 있는가, 못 쓰면 사용자에게 보여 줄 까닭)"""
        return True, ""

    async def 검색(self, query, n=None, recent=None, user_text=""):
        return await 웹도구.web_search(self.cfg, query, n, recent, user_text=user_text)

    async def 읽기(self, url, focus=None):
        return await 웹도구.read_page(self.cfg, url, focus=focus)

    async def 영상검색(self, query):
        return await 웹도구.youtube_search(self.cfg, query)


등록부 = {"이PC": 이PC}


def 자리(cfg=None):
    """설정의 '웹' 칸 → 그 자리. 모르는 이름이면 '이PC'."""
    cfg = cfg or {}
    return 등록부.get(str(cfg.get("자리") or "이PC"), 이PC)(cfg)
