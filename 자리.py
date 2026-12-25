"""파일 두는 곳 — 프로그램(소스)과 사용자 자료(설정·열쇠·기억·대화)를 나눈다.
사용자 자료는 저장소 밖(윈도우 %LOCALAPPDATA%\\Gureum · 맥 ~/Library/Application Support/Gureum)에 두고, 환경변수 GUREUM_DATA 로 바꿀 수 있다(시험용)."""
import os
import sys

_DIR = {"값": None}


def 소스():
    return os.path.dirname(os.path.abspath(__file__))


def 기본경로(platform=None):
    plat = platform or sys.platform
    if plat == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Gureum")
    if plat.startswith("win"):
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Gureum")
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(xdg, "Gureum")


def 데이터():
    if _DIR["값"] is None:
        d = os.environ.get("GUREUM_DATA") or 기본경로()
        os.makedirs(d, exist_ok=True)
        _DIR["값"] = os.path.abspath(d)
    return _DIR["값"]


def 안(*parts):
    p = os.path.join(데이터(), *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p
