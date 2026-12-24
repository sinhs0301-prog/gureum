"""시험용 켜기 — 본체를 그대로 켜되, 작업 PC 준비(작업PC.py)의 바깥일만 가짜(가짜작업PC.py)로 바꾼다. 화면에서 눌러 보는 시험·그림 찍기용.
  python 본체_가짜작업PC.py <경우>     경우 = 없음(리눅스 기능 꺼짐) · 있음(이미 우분투가 있는 PC) · 거절(관리자 허용 거절) · 모자람(디스크 부족) · 끊김(받다 끊김)
실제 wsl.exe·관리자 권한·다시 시작·받기는 쓰지 않는다. 출고하는 본체 코드에는 시험용 갈고리가 없다 — 여기서 이 프로세스의 준비 객체만 바꿔 끼운다.
시험에서만 쓰는 길: POST /api/_시험/다시켜기 = 윈도우를 다시 시작한 것처럼."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
sys.path.insert(0, SRC)
sys.path.insert(0, HERE)
CASE = sys.argv[1] if len(sys.argv) > 1 else "없음"
sys.argv = [os.path.join(SRC, "구름_본체.py")]

import 작업PC  # noqa: E402
from 가짜작업PC import 가짜바깥  # noqa: E402

KW = {"없음": dict(wsl=False), "있음": dict(wsl=True, 배포판={"Ubuntu": r"C:\남의것\Ubuntu", "Debian": r"C:\남의것\Debian"}), "거절": dict(wsl=False, 관리자="거절"),
      "모자람": dict(wsl=False, 여유GB=3), "끊김": dict(wsl=True, 받기끊김=1)}[CASE]


class 느린바깥(가짜바깥):
    """눈으로 볼 수 있게 조금 느리게"""
    def wsl(self, args, timeout=60, 넣을글=None):
        if list(args)[:1] in (["--import"], ["--distribution"]) and "true" not in args:
            time.sleep(float(os.environ.get("GAJJA_SLOW", "1.2")))
        return super().wsl(args, timeout, 넣을글)

    def 받기(self, url, path, 알림=None):
        for i in range(1, 6):
            time.sleep(float(os.environ.get("GAJJA_SLOW", "1.2")) / 2)
            if 알림:
                알림(i * 74 * 1024 * 1024, 371 * 1024 * 1024)
        return super().받기(url, path, None)


B = 느린바깥(**KW)
P = 작업PC.준비(바깥=B)
P.기다림 = 0
작업PC._하나["값"] = P

import 구름_본체  # noqa: E402


async def _reboot():
    B.다시켜기()
    return {"ok": True}


async def _fix():
    B.관리자 = "허용"
    return {"ok": True}


구름_본체.app.add_api_route("/api/_시험/다시켜기", _reboot, methods=["POST"])
구름_본체.app.add_api_route("/api/_시험/고치기", _fix, methods=["POST"])
_r = 구름_본체.app.router.routes
_r[0:0] = [_r.pop(), _r.pop()]          # 본체의 '아직 없는 기능' 받이보다 앞에 둠


구름_본체.main()
