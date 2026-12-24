"""웹 일을 '어디서' 하는가 — 갈아끼우는 자리. 검색·페이지 읽기·영상 검색은 이 자리를 거쳐서만 한다.
자리 셋:
  · '이PC'      = 이 PC 가 공개 웹페이지를 직접 읽음(웹도구.py). 지금 실제로 일하는 자리.
  · '우분투크롬' = 이 PC 안 구름 전용 우분투(작업PC.py 가 만든 배포판)의 크롬.
  · '전용크롬'   = 우분투를 못 쓰는 PC 에서, 이 PC 에 깔린 크롬·엣지를 안 보이게 따로 띄운 것.
  크롬 자리 둘은 '쓸 수 있는가'를 사실대로 알려 주는 데까지만 붙었다. 크롬을 실제로 부려 검색·읽기를 하는 길은 아직 안 붙였으므로
  준비됨() 이 늘 '아직'이라고 답하고, '자동'으로 두면 이PC 가 대신한다(아직_안_붙인_것.md).
설정 웹.자리: 자리 이름 하나, 또는 "자동"(우분투크롬 → 전용크롬 → 이PC 순서로 쓸 수 있는 첫 자리).
도구 이름·인자·결과 꼴, 진행 표시, 주소 줄이기, 막기(이 PC·집 안 주소 안 열기)는 어느 자리든 그대로다.
날씨·대기질·환율은 브라우저가 아니라 공개 자료를 받는 일이라 이 자리와 상관없다."""
import os

import 웹도구

크롬길_붙음 = False        # 크롬을 부려 검색·읽기를 하는 길(조작 통로는 네트워크 포트가 아니라 표준 입출력)이 붙으면 True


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
    """크롬이 도는 자리의 공통 — 환경이 갖춰졌는지(환경())와 크롬을 부리는 길이 붙었는지를 따로 본다."""
    아직 = "크롬으로 웹을 보는 길은 아직 붙이는 중이에요."

    def 환경(self):
        return False, ""

    def 준비됨(self):
        ok, why = self.환경()
        if not ok:
            return False, why
        return (True, "") if 크롬길_붙음 else (False, self.아직)


class 우분투크롬(_크롬자리):
    이름 = "구름 전용 우분투의 크롬"

    def 환경(self):
        import 작업PC
        st = 작업PC.하나().상태()
        if st["단계"] == "끝" and not st["멈춤"]:
            return True, ""
        return False, "작업 PC 준비가 아직 안 끝났어요. 설정의 [작업 PC 준비]에서 할 수 있어요."


def 깔린크롬():
    """이 PC 에 깔린 크롬 또는 엣지의 실행 파일(없으면 None) — 새로 받지 않고 있는 것만 씀"""
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
        for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
            p = os.path.join(base or "", rel)
            if base and os.path.isfile(p):
                return p
    return None


class 전용크롬(_크롬자리):
    이름 = "안 보이는 전용 크롬"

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
