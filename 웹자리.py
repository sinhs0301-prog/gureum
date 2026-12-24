"""웹 일을 '어디서' 하는가 — 갈아끼우는 자리. 검색·페이지 읽기·영상 검색은 이 자리를 거쳐서만 한다.
자리 셋:
  · '이PC'      = 이 PC 가 공개 웹페이지를 직접 읽음(웹도구.py). 기본.
  · '우분투크롬' = 이 PC 안 구름 전용 우분투(작업PC.py 가 만든 배포판)의 크롬.
  · '전용크롬'   = 우분투를 못 쓰는 PC 에서, 이 PC 에 깔린 크롬·엣지를 구름 전용 프로필로 안 보이게 따로 띄운 것.
  크롬 자리는 크롬통로.py 로 크롬을 부린다(조작은 표준 입출력 관으로만 — 여는 포트 없음). 검색·읽기의 차례와 결과 꼴은 웹도구.py 그대로이고,
  '페이지를 받아 오는 일'만 크롬이 한다(웹도구.받는길). 크롬이 받는 페이지는 요청마다 문지기를 거친다(이 PC·집 안 주소 안 열기).
  준비됨() 은 '실제로 켜서 답을 받아 본' 크롬만 준비됐다고 한다 — 환경만 보고 됐다고 하지 않는다.
설정 웹.자리: 자리 이름 하나, 또는 "자동"(우분투크롬 → 전용크롬 → 이PC 순서로 쓸 수 있는 첫 자리).
도구 이름·인자·결과 꼴, 진행 표시, 주소 줄이기, 막기(이 PC·집 안 주소 안 열기)는 어느 자리든 그대로다.
날씨·대기질·환율, 사용자가 둔 내 검색 서버는 브라우저가 아니라 자료를 받는 일이라 이 자리와 상관없다."""
import 웹도구
import 크롬통로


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


class _크롬자리(이PC):
    """크롬이 도는 자리의 공통 — 환경이 갖춰졌는지(환경())와, 그 크롬이 실제로 켜져 답했는지(크롬통로.확인)를 따로 본다."""
    열쇠 = ""
    켜보는중 = "크롬을 켜 보는 중이에요. 잠시 뒤에 다시 해 주세요."

    def 환경(self):
        return False, ""

    def 준비됨(self):
        ok, why = self.환경()
        if not ok:
            return False, why
        됨, 글 = 크롬통로.확인(self.열쇠)
        if 됨:
            return True, ""
        if 됨 is None:
            크롬통로.살피기_시작(self.열쇠)          # 뒤에서 한 번 켜 봄. 그 결과가 나올 때까지는 준비됐다고 하지 않음
            return False, self.켜보는중
        return False, 글

    async def _크롬으로(self, 일):
        tok = 웹도구.받는길.set(크롬통로.받는이(크롬통로.하나(self.열쇠)))
        try:
            return await 일()
        finally:
            웹도구.받는길.reset(tok)

    async def 검색(self, query, n=None, recent=None, user_text=""):
        return await self._크롬으로(lambda: 웹도구.web_search(self.cfg, query, n, recent, user_text=user_text))

    async def 읽기(self, url, focus=None):
        return await self._크롬으로(lambda: 웹도구.read_page(self.cfg, url, focus=focus))

    async def 영상검색(self, query):
        return await self._크롬으로(lambda: 웹도구.youtube_search(self.cfg, query))


class 우분투크롬(_크롬자리):
    이름 = "구름 전용 우분투의 크롬"
    열쇠 = "우분투크롬"

    def 환경(self):
        import 작업PC
        st = 작업PC.하나().상태()
        if st["단계"] == "끝" and not st["멈춤"]:
            return True, ""
        return False, "작업 PC 준비가 아직 안 끝났어요. 설정의 [작업 PC 준비]에서 할 수 있어요."


def 깔린크롬():
    return 크롬통로.깔린크롬()


class 전용크롬(_크롬자리):
    이름 = "안 보이는 전용 크롬"
    열쇠 = "전용크롬"

    def 환경(self):
        return (True, "") if 깔린크롬() else (False, "이 PC 에서 크롬이나 엣지를 찾지 못했어요.")


등록부 = {"이PC": 이PC, "우분투크롬": 우분투크롬, "전용크롬": 전용크롬}
자동순서 = ("우분투크롬", "전용크롬", "이PC")


def 자리(cfg=None):
    """설정의 '웹' 칸 → 그 자리. "자동" = 쓸 수 있는 첫 자리. 모르는 이름이면 '이PC'."""
    cfg = cfg or {}
    name = str(cfg.get("자리") or "이PC")
    if name == "자동":
        for k in 자동순서:
            j = 등록부[k](cfg)
            if j.준비됨()[0]:
                return j
    return 등록부.get(name, 이PC)(cfg)
