"""작업 PC 준비 — 이 윈도우 PC 안에 구름 전용 우분투(WSL 배포판)를 따로 만들어, 크롬·검색 같은 웹 일을 그 안에서 하게 한다.
지키는 것
  · 구름이 만들고·끄고·지우는 배포판은 이름 하나(GureumWork)뿐이다. 사용자가 이미 쓰는 배포판, 기본 배포판 설정, 전역 설정(.wslconfig)은 건드리지 않는다.
    그래서 `wsl --shutdown`(모든 배포판을 끔)·`--set-default`·`--update` 는 쓰지 않고, 끌 때는 `wsl --terminate GureumWork` 만 쓴다.
  · 우분투·크롬·글꼴은 구름이 묶어 나눠 주지 않는다. 사용자의 PC 가 각 공식 자리에서 직접 받는다(무엇을 얼마나 받는지 먼저 보여 주고 동의를 받음).
  · 관리자 허용(UAC)과 다시 시작은 사용자가 직접 누른다. 구름은 창을 띄우거나 단추를 보여 줄 뿐이다.
  · 배포판 안에서는 윈도우 드라이브 자동 연결과 윈도우 프로그램 실행을 끈다(/etc/wsl.conf). 그래도 완전한 격리는 아니다(아래 '격리의_한계').
  · 단계마다 상태를 저장해 꺼졌다 켜져도 이어 한다. 지울 때는 이름을 정확히 적게 하고 한 번 더 묻는다. WSL 자체는 지우지 않는다.
바깥일(명령 실행·받기·관리자 창)은 '바깥' 한 곳에 모았다 — 시험은 이것을 가짜로 바꿔 실제 설치 없이 돌린다."""
import ctypes
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time

import 자리

이름 = "GureumWork"          # 구름 전용 배포판 이름(이것 하나만 다룸)
사용자 = "gureum"
이미지_목록 = "https://releases.ubuntu.com/noble/SHA256SUMS"      # 우분투 24.04 LTS 공식 배포 자리(이름·sha256 이 적힌 목록)
이미지_자리 = "https://releases.ubuntu.com/noble/"
크롬_주소 = "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb"
클로드_설치 = "curl -fsSL https://claude.ai/install.sh | bash"       # 앤트로픽 공식 설치 방법(code.claude.com/docs/en/setup)
코덱스_설치 = "curl -fsSL https://chatgpt.com/codex/install.sh | sh"  # 오픈AI 공식 설치 방법(github.com/openai/codex 의 README)
최소_빌드, 최소_메모리GB, 최소_디스크GB = 19041, 8, 12          # 빌드 = 마이크로소프트 문서의 조건 · 메모리·디스크 = 구름이 정한 여유
다시켬_상한, 다시켬_동안 = 3, 3600                             # 멈춤을 알아채 다시 켜는 것은 한 시간에 세 번까지
MB = 1024 * 1024

안쪽설정 = f"""[automount]
enabled=false
mountFsTab=false

[interop]
enabled=false
appendWindowsPath=false

[user]
default={사용자}

[network]
hostname=gureum-work
"""

격리의_한계 = [
    "윈도우 드라이브 자동 연결과 윈도우 프로그램 실행은 꺼 두지만, 배포판 안에서 관리자(root)가 되면 드라이브를 손으로 다시 연결할 수 있어요.",
    "네트워크는 막지 않아요. 배포판 안의 프로그램은 인터넷과, 이 PC 에서 열려 있는 서비스(다른 프로그램이 연 포트)에 닿을 수 있어요.",
    "WSL 은 가벼운 가상 컴퓨터 하나를 모든 배포판이 같이 써요. 메모리 상한은 배포판별로 둘 수 없고 전역 설정(.wslconfig)뿐이라 구름은 바꾸지 않아요.",
    "윈도우에서는 탐색기(\\\\wsl.localhost)로 배포판 안 파일을 볼 수 있어요. 배포판 안의 것을 윈도우 쪽에서 숨겨 주지는 않아요.",
]

단계표 = [("WSL켜기", "윈도우에 리눅스 기능 켜기"), ("이미지받기", "우분투 받기"), ("배포판만들기", "구름 전용 우분투 만들기"),
          ("안쪽설정", "윈도우와 떼어 놓기"), ("꾸러미", "크롬·한글 글꼴·기본 도구 깔기"), ("선택도구", "고른 도구 깔기"), ("확인", "잘 됐는지 확인")]
말 = {
    "빌드": "윈도우가 너무 옛 판이에요. 윈도우 업데이트를 한 뒤 다시 눌러 주세요(윈도우 10 은 2004 판, 빌드 19041 부터 돼요).",
    "ARM": "이 PC 의 처리 장치(ARM)에서는 리눅스용 크롬을 받을 수 없어요. 전용 크롬으로 대신할게요.",
    "가상화": "이 PC 는 가상화가 꺼져 있어요. PC 를 켤 때 들어가는 설정(BIOS)에서 가상화(VT-x·AMD-V·SVM)를 켠 뒤 다시 눌러 주세요.",
    "메모리": "메모리가 모자라요(8GB 이상 권해요). 전용 크롬으로 대신할게요.",
    "디스크": "디스크 여유가 모자라요. {필요}GB 쯤 비운 뒤 다시 눌러 주세요(지금 {여유}GB).",
    "관리자거절": "관리자 허용 창에서 '아니요'를 눌러 멈췄어요. 윈도우에 리눅스 기능을 켜려면 한 번은 허용이 필요해요. [이어 하기]를 누르면 다시 물어요.",
    "관리자실패": "윈도우에 리눅스 기능을 켜지 못했어요(코드 {코드}). 윈도우 업데이트를 마친 뒤 [이어 하기]를 눌러 주세요.",
    "재부팅": "윈도우를 다시 시작해야 이어서 할 수 있어요. 하던 일을 저장한 뒤 [지금 다시 시작]을 누르거나, 시작 메뉴에서 '다시 시작'을 눌러 주세요('종료'가 아니라 '다시 시작'이어야 해요).",
    "재부팅뒤실패": "다시 시작했는데도 리눅스 기능이 아직 안 켜졌어요. 윈도우 업데이트가 남아 있는지 확인한 뒤 [이어 하기]를 눌러 주세요.",
    "받기실패": "{무엇}을(를) 받다가 끊겼어요. 인터넷을 확인한 뒤 [이어 하기]를 누르면 받던 곳부터 이어서 받아요.",
    "받은것다름": "받은 우분투 파일이 공식 목록의 값과 달라요. 지우고 다시 받을게요 — [이어 하기]를 눌러 주세요.",
    "같은이름": f"이 PC 에 이미 '{이름}'이라는 배포판이 있는데 구름이 만든 것이 아니에요. 건드리지 않고 멈췄어요.",
    "만들기실패": "구름 전용 우분투를 만들지 못했어요({글}). [이어 하기]로 다시 해 보세요.",
    "설정실패": "배포판 안 설정을 마치지 못했어요({글}). [이어 하기]로 다시 해 보세요.",
    "깔기실패": "{무엇}을(를) 깔다가 멈췄어요({글}). 인터넷을 확인한 뒤 [이어 하기]를 눌러 주세요.",
    "자꾸멈춤": "구름 전용 우분투가 자꾸 멈춰요(한 시간에 세 번 다시 켰어요). [다시 깔기]를 눌러 새로 만들 수 있어요.",
}


class 멈춤(Exception):
    def __init__(self, 까닭, **kw):
        super().__init__(까닭)
        self.까닭, self.값 = 까닭, kw


# ------------------------------------------------------------------ 바깥일(실제 PC 를 건드리는 곳은 여기뿐)
class 진짜바깥:
    wsl_exe = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "wsl.exe")

    @staticmethod
    def _글(b):
        if not b:
            return ""
        return (b.decode("utf-16-le", "replace") if b[1:2] == b"\x00" or b.count(b"\x00") > len(b) // 4 else b.decode("utf-8", "replace")).replace("\x00", "").replace("\r", "")

    def wsl(self, args, timeout=60, 넣을글=None):
        """wsl.exe 를 돌림 → (끝 코드, 나온 글). 시간이 넘으면 (-9, …)."""
        try:
            r = subprocess.run([self.wsl_exe, *args], input=None if 넣을글 is None else 넣을글.encode("utf-8"), capture_output=True, timeout=timeout,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode, self._글(r.stdout) + self._글(r.stderr)
        except subprocess.TimeoutExpired:
            return -9, "시간이 넘도록 답이 없어요"
        except OSError as ex:
            return -1, type(ex).__name__

    def 관리자로(self, args):
        """wsl.exe 를 관리자 권한으로 돌림 — 윈도우가 허용 창(UAC)을 띄우고 사용자가 누른다. → 끝 코드(1223 = 사용자가 '아니요')"""
        class SEI(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p), ("lpVerb", ctypes.c_wchar_p), ("lpFile", ctypes.c_wchar_p),
                        ("lpParameters", ctypes.c_wchar_p), ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p),
                        ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p), ("dwHotKey", ctypes.c_ulong),
                        ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        s32 = ctypes.WinDLL("shell32", use_last_error=True)
        k32.WaitForSingleObject.argtypes, k32.GetExitCodeProcess.argtypes, k32.CloseHandle.argtypes = [ctypes.c_void_p, ctypes.c_ulong], [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)], [ctypes.c_void_p]
        e = SEI(cbSize=ctypes.sizeof(SEI), fMask=0x40, lpVerb="runas", lpFile=self.wsl_exe, lpParameters=subprocess.list2cmdline(args), nShow=1)
        if not s32.ShellExecuteExW(ctypes.byref(e)):
            return ctypes.get_last_error() or 1
        k32.WaitForSingleObject(e.hProcess, 0xFFFFFFFF)
        code = ctypes.c_ulong(1)
        k32.GetExitCodeProcess(e.hProcess, ctypes.byref(code))
        k32.CloseHandle(e.hProcess)
        return int(code.value)

    def 검사값(self):
        import platform
        import sys

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "avail", "a", "b", "c", "d", "e")]
        m = MS(dwLength=ctypes.sizeof(MS))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        virt = None
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystem).HypervisorPresent; (Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled"],
                               capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            got = r.stdout.decode("utf-8", "replace").split()
            virt = True if "True" in got else False if got else None
        except (OSError, subprocess.TimeoutExpired):
            pass
        return {"빌드": sys.getwindowsversion().build, "장치": platform.machine().upper(), "메모리GB": round(m.total / 1024 ** 3, 1), "가상화": virt}

    def 디스크여유(self, folder):
        os.makedirs(folder, exist_ok=True)
        return shutil.disk_usage(folder).free

    def 켜진때(self):
        ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
        return time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000

    def 다시시작(self):
        subprocess.run(["shutdown", "/r", "/t", "30", "/c", "구름: 작업 PC 준비를 이어서 하려고 30초 뒤 다시 시작해요."], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def 글받기(self, url):
        import httpx
        r = httpx.get(url, timeout=30, follow_redirects=True)
        r.raise_for_status()
        return r.text

    def 크기묻기(self, url):
        import httpx
        try:
            return int(httpx.head(url, timeout=20, follow_redirects=True).headers.get("content-length") or 0) or None
        except Exception:  # noqa: BLE001
            return None

    def 받기(self, url, path, 알림=None):
        """받던 곳부터 이어서 받음(path + '.받는중'). 다 받으면 path 로 이름을 바꿈."""
        import httpx
        part = path + ".받는중"
        have = os.path.getsize(part) if os.path.exists(part) else 0
        with httpx.stream("GET", url, headers={"Range": f"bytes={have}-"} if have else {}, timeout=60, follow_redirects=True) as r:
            if have and r.status_code != 206:
                have = 0
            r.raise_for_status()
            total = have + int(r.headers.get("content-length") or 0)
            with open(part, "ab" if have else "wb") as f:
                for chunk in r.iter_bytes(1024 * 256):
                    f.write(chunk)
                    have += len(chunk)
                    if 알림:
                        알림(have, total)
        os.replace(part, path)

    def 배포판폴더(self, name):
        """윈도우가 적어 둔 그 배포판의 폴더(없으면 None) — 지우기 전에 구름 폴더인지 확인하는 데 씀."""
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Lxss") as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as d:
                        try:
                            if winreg.QueryValueEx(d, "DistributionName")[0] == name:
                                return str(winreg.QueryValueEx(d, "BasePath")[0]).replace("\\\\?\\", "")
                        except OSError:
                            continue
        except OSError:
            pass
        return None

    def 폴더지우기(self, folder):
        shutil.rmtree(folder, ignore_errors=True)


# ------------------------------------------------------------------ 준비(상태 기계)
class 준비:
    def __init__(self, 바깥=None, 폴더=None, log=print):
        self.b = 바깥 or 진짜바깥()
        self.폴더 = 폴더 or os.path.dirname(자리.안("작업PC", "상태.json"))
        self.log = log
        self._lock = threading.RLock()
        self._thread = None
        self._토큰 = {}
        self.기다림 = 8                 # 설정을 바꾼 뒤 배포판이 완전히 꺼지기를 기다리는 초(마이크로소프트 문서의 '8초 규칙')
        self.s = self._읽기()

    # -- 상태 저장
    def _읽기(self):
        try:
            with open(os.path.join(self.폴더, "상태.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"단계": "없음", "진행": [], "다시켬": []}

    def _저장(self, **kw):
        with self._lock:
            self.s.update(kw)
            os.makedirs(self.폴더, exist_ok=True)
            tmp = os.path.join(self.폴더, "상태.json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.s, f, ensure_ascii=False, indent=1)
            os.replace(tmp, os.path.join(self.폴더, "상태.json"))

    def _적기(self, 글):
        self.log("작업 PC: " + 글)
        self._저장(진행=(self.s.get("진행") or [])[-40:] + [{"때": time.strftime("%H:%M:%S"), "글": 글}])

    @property
    def 디스크(self):
        return os.path.join(self.폴더, "디스크")

    # -- 지금 PC 살피기
    def 배포판들(self):
        """→ (WSL 이 켜져 있는가, 배포판 이름들)"""
        code, out = self.b.wsl(["--list", "--quiet"], timeout=30)
        if code != 0:
            return (self.b.wsl(["--status"], timeout=30)[0] == 0), []
        return True, [x.strip() for x in out.splitlines() if x.strip()]

    def 검사(self):
        v = self.b.검사값()
        wsl, names = self.배포판들()
        free = self.b.디스크여유(self.폴더) / 1024 ** 3
        need = 최소_디스크GB
        rows = [{"이름": "윈도우 판", "값": f"빌드 {v['빌드']}", "ok": v["빌드"] >= 최소_빌드, "말": "" if v["빌드"] >= 최소_빌드 else 말["빌드"]},
                {"이름": "처리 장치", "값": v["장치"], "ok": v["장치"] in ("AMD64", "X86_64"), "말": "" if v["장치"] in ("AMD64", "X86_64") else 말["ARM"]},
                {"이름": "가상화", "값": "켜짐" if v["가상화"] else "모름" if v["가상화"] is None else "꺼짐", "ok": v["가상화"] is not False,
                 "말": "" if v["가상화"] else "확인하지 못했어요. 꺼져 있으면 설치 중에 알려 드려요." if v["가상화"] is None else 말["가상화"]},
                {"이름": "메모리", "값": f"{v['메모리GB']:.0f}GB", "ok": v["메모리GB"] >= 최소_메모리GB - 0.5, "말": "" if v["메모리GB"] >= 최소_메모리GB - 0.5 else 말["메모리"]},
                {"이름": "디스크 여유", "값": f"{free:.0f}GB", "ok": free >= need, "말": "" if free >= need else 말["디스크"].format(필요=need, 여유=f"{free:.0f}")},
                {"이름": "리눅스 기능(WSL)", "값": "켜져 있음" if wsl else "꺼져 있음", "ok": True,
                 "말": "" if wsl else "켜려면 관리자 허용 한 번과 윈도우 다시 시작이 필요해요."}]
        mine = 이름 in names and bool(self.s.get("만든배포판"))
        out = {"ok": all(r["ok"] for r in rows), "항목": rows, "WSL": wsl, "배포판": names, "다른배포판": [n for n in names if n != 이름], "우리것": mine,
               "재부팅필요": not wsl, "대신": None}
        if not out["ok"]:
            bad = next(r for r in rows if not r["ok"])
            out["막힘"] = bad["말"]
            out["대신"] = "전용크롬" if bad["이름"] in ("처리 장치", "메모리", "가상화", "윈도우 판") else None
        self._저장(검사=out, 검사때=time.time())
        return out

    def 받을것(self, 선택=(), 실제크기=True):
        """무엇을 어디서 얼마나 받는지 — 동의 화면에 그대로 보여 줌. 크기 = 공식 자리의 머리글로 지금 확인(안 되면 2026-12-24 에 확인한 값)."""
        wsl = (self.s.get("검사") or {}).get("WSL")
        ask = (lambda u, d: (self.b.크기묻기(u) or d)) if 실제크기 else (lambda u, d: d)
        rows = []
        if not wsl:
            rows.append({"이름": "윈도우 리눅스 기능(WSL)", "자리": "마이크로소프트(윈도우가 직접 받음)", "크기MB": 351, "확인": "깃허브 microsoft/WSL 3.0.5 설치 파일 크기", "필수": True})
        rows += [{"이름": "우분투 24.04 LTS(WSL 용)", "자리": "releases.ubuntu.com", "크기MB": round(ask(이미지_자리 + "ubuntu-24.04.5-wsl-amd64.wsl", 388975696) / MB), "확인": "공식 자리의 파일 크기", "필수": True},
                 {"이름": "구글 크롬(리눅스용)", "자리": "dl.google.com", "크기MB": round(ask(크롬_주소, 151773312) / MB), "확인": "공식 자리의 파일 크기 · 크롬이 함께 필요로 하는 꾸러미 크기는 깔 때 알 수 있음(모름)", "필수": True},
                 {"이름": "한글 글꼴(Noto CJK)·그림 글자", "자리": "archive.ubuntu.com", "크기MB": 68, "확인": "우분투 꾸러미 목록의 크기", "필수": True},
                 {"이름": "기본 도구(인증서·curl)와 우분투 보안 업데이트", "자리": "archive.ubuntu.com · security.ubuntu.com", "크기MB": None, "확인": "그날의 업데이트 양에 따라 달라짐(모름)", "필수": True}]
        if "클로드" in 선택:
            rows.append({"이름": "Claude Code(클로드 CLI)", "자리": "claude.ai(앤트로픽 공식 설치)", "크기MB": None, "확인": "모름", "필수": False})
        if "코덱스" in 선택:
            rows.append({"이름": "Codex CLI(코덱스)", "자리": "chatgpt.com(오픈AI 공식 설치)", "크기MB": None, "확인": "모름", "필수": False})
        known = sum(r["크기MB"] or 0 for r in rows)
        return {"목록": rows, "아는합MB": known, "깔린뒤GB": "4~6(어림)", "재부팅": not wsl,
                "말": f"받는 양은 적어도 {known:,}MB 이고, 다 깔면 디스크를 4~6GB 쯤 써요(어림)."}

    # -- 흐름
    def 상태(self):
        with self._lock:
            s = dict(self.s)
        steps, cur = [], s.get("단계")
        order = [k for k, _ in 단계표]
        for k, label in 단계표:
            st = "끝" if cur == "끝" or (cur in order and order.index(k) < order.index(cur)) else "지금" if cur == k else "남음"
            steps.append({"키": k, "글": label, "상태": st})
        return {"이름": 이름, "단계": cur, "단계들": steps, "하는중": bool(self._thread and self._thread.is_alive()), "멈춤": s.get("멈춤"), "검사": s.get("검사"),
                "받는중": s.get("받는중"), "진행": (s.get("진행") or [])[-8:], "크롬판": s.get("크롬판"), "선택": s.get("선택") or [], "폴더": self.폴더, "한계": 격리의_한계,
                "원래WSL": s.get("원래WSL"), "만든배포판": bool(s.get("만든배포판"))}

    def 시작(self, 동의, 선택=()):
        if 동의 is not True:
            return {"ok": False, "말": "동의해야 시작해요."}
        c = self.검사()
        if not c["ok"]:
            return {"ok": False, "말": c.get("막힘"), "대신": c.get("대신")}
        with self._lock:
            if self.s.get("단계") in ("없음", None):
                self._저장(단계="WSL켜기", 원래WSL=bool(c["WSL"]), 원래배포판=c["배포판"], 선택=[x for x in 선택 if x in ("클로드", "코덱스")], 동의때=time.time(), 멈춤=None, 진행=[])
        return self.이어가기()

    def 이어가기(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return {"ok": True, "말": "이미 하고 있어요."}
            if self.s.get("단계") in ("없음", None, "끝"):
                return {"ok": False, "말": "이어 할 것이 없어요."}
            self._저장(멈춤=None)
            self._thread = threading.Thread(target=self._돌기, daemon=True)
            self._thread.start()
        return {"ok": True}

    def 기다리기(self, timeout=120):
        t = self._thread
        if t:
            t.join(timeout)

    def _돌기(self):
        order = [k for k, _ in 단계표]
        try:
            while self.s.get("단계") in order:
                k = self.s["단계"]
                getattr(self, "_" + k)()
                nxt = order[order.index(k) + 1] if order.index(k) + 1 < len(order) else "끝"
                self._저장(단계=nxt, 받는중=None)
            self._적기("작업 PC 준비가 끝났어요.")
        except 멈춤 as m:
            글 = 말.get(m.까닭, m.까닭).format(**{"글": "", "무엇": "", "코드": "", "필요": "", "여유": "", **m.값})
            self._적기("멈춤: " + 글)
            self._저장(멈춤={"까닭": m.까닭, "말": 글, "때": time.time()}, 받는중=None)
        except Exception as ex:  # noqa: BLE001
            self._적기(f"멈춤: 뜻밖의 오류({type(ex).__name__})")
            self._저장(멈춤={"까닭": "오류", "말": f"뜻밖의 오류로 멈췄어요({type(ex).__name__}). [이어 하기]를 눌러 주세요.", "때": time.time()}, 받는중=None)

    def _WSL켜기(self):
        wsl, _names = self.배포판들()
        if wsl:
            self._저장(재부팅기다림=None)
            return
        if self.s.get("재부팅기다림"):
            if abs(self.b.켜진때() - self.s["재부팅기다림"]) < 120:
                raise 멈춤("재부팅")
            self._저장(재부팅기다림=None)
            raise 멈춤("재부팅뒤실패")
        self._적기("윈도우에 리눅스 기능을 켜요. 관리자 허용 창이 뜨면 '예'를 눌러 주세요(PC 설정에 따라 창 없이 넘어가기도 해요).")
        code = self.b.관리자로(["--install", "--no-distribution"])
        if code == 1223:
            raise 멈춤("관리자거절")
        if code != 0:
            raise 멈춤("관리자실패", 코드=code)
        if self.배포판들()[0]:
            return
        self._저장(재부팅기다림=self.b.켜진때())
        raise 멈춤("재부팅")

    def _이미지찾기(self):
        """공식 목록에서 가장 새 WSL 용 파일 이름과 sha256 → (이름, sha256)"""
        rows = re.findall(r"^([0-9a-f]{64})\s+\*?(ubuntu-[\d.]+-wsl-amd64\.wsl)\s*$", self.b.글받기(이미지_목록), re.M)
        if not rows:
            raise 멈춤("받기실패", 무엇="우분투 목록")
        sha, name = max(rows, key=lambda r: [int(x) for x in re.findall(r"\d+", r[1])[:3]])
        return name, sha

    def _이미지받기(self):
        if self.s.get("만든배포판") and 이름 in self.배포판들()[1]:
            return
        try:
            name, sha = self._이미지찾기()
        except 멈춤:
            raise
        except Exception:  # noqa: BLE001
            raise 멈춤("받기실패", 무엇="우분투 목록") from None
        path = os.path.join(self.폴더, "받은것", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            if self.b.디스크여유(self.폴더) < 최소_디스크GB * 1024 ** 3:
                raise 멈춤("디스크", 필요=최소_디스크GB, 여유=f"{self.b.디스크여유(self.폴더) / 1024 ** 3:.0f}")
            self._적기(f"우분투를 받아요({name}).")
            last = [0.0]

            def note(have, total):
                if time.time() - last[0] > 1:
                    last[0] = time.time()
                    self._저장(받는중={"무엇": "우분투", "받음MB": round(have / MB), "전체MB": round(total / MB) if total else None})
            try:
                self.b.받기(이미지_자리 + name, path, note)
            except Exception:  # noqa: BLE001
                raise 멈춤("받기실패", 무엇="우분투") from None
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != sha:
            os.remove(path)
            raise 멈춤("받은것다름")
        self._저장(이미지=path)

    def _배포판만들기(self):
        _wsl, names = self.배포판들()
        if 이름 in names:
            if not self.s.get("만든배포판"):
                raise 멈춤("같은이름")
            return
        os.makedirs(self.디스크, exist_ok=True)
        self._적기(f"구름 전용 우분투({이름})를 만들어요. 다른 배포판은 건드리지 않아요.")
        code, out = self.b.wsl(["--import", 이름, self.디스크, self.s.get("이미지") or "", "--version", "2"], timeout=1800)
        if code != 0 or 이름 not in self.배포판들()[1]:
            raise 멈춤("만들기실패", 글=out.strip().splitlines()[-1][:120] if out.strip() else f"코드 {code}")
        self._저장(만든배포판=True, 만든때=time.time())

    def _안(self, 명령, root=False, timeout=300, 넣을글=None):
        return self.b.wsl(["--distribution", 이름, "--user", "root" if root else 사용자, "--exec", "sh", "-c", 명령], timeout=timeout, 넣을글=넣을글)

    def _안쪽설정(self):
        code, out = self._안(f"id -u {사용자} >/dev/null 2>&1 || useradd --create-home --shell /bin/bash {사용자}; cat > /etc/wsl.conf", root=True, 넣을글=안쪽설정)
        if code != 0:
            raise 멈춤("설정실패", 글=out.strip()[-120:] or f"코드 {code}")
        self.b.wsl(["--terminate", 이름], timeout=60)                    # 이 배포판만 끔(설정을 다시 읽게). --shutdown 은 쓰지 않음
        time.sleep(self.기다림)
        code, out = self._안("ls /mnt/c 2>/dev/null | wc -l; command -v cmd.exe || echo 없음; id -un")
        got = out.split()
        if code != 0 or got[:1] != ["0"] or "없음" not in got or 사용자 not in got:
            raise 멈춤("설정실패", 글="윈도우와 떼어 놓는 설정이 먹지 않았어요")
        self._적기("윈도우 드라이브 자동 연결과 윈도우 프로그램 실행을 껐어요.")

    def _깔기(self, 무엇, 명령, root=True, timeout=3600):
        self._적기(f"{무엇}을(를) 깔아요.")
        self._저장(받는중={"무엇": 무엇})
        code, out = self._안(명령, root=root, timeout=timeout)
        if code != 0:
            raise 멈춤("깔기실패", 무엇=무엇, 글=(out.strip().splitlines() or [f"코드 {code}"])[-1][:120])

    def _꾸러미(self):
        env = "export DEBIAN_FRONTEND=noninteractive; "
        self._깔기("우분투 업데이트와 기본 도구", env + "apt-get update && apt-get -y upgrade && apt-get install -y --no-install-recommends ca-certificates curl xdg-utils")
        self._깔기("한글 글꼴", env + "apt-get install -y --no-install-recommends fonts-noto-cjk fonts-noto-color-emoji")
        self._깔기("구글 크롬", env + f"curl -fsSLo /tmp/chrome.deb {크롬_주소} && apt-get install -y /tmp/chrome.deb; r=$?; rm -f /tmp/chrome.deb; exit $r")

    def _선택도구(self):
        for key, name, cmd in (("클로드", "Claude Code", 클로드_설치), ("코덱스", "Codex CLI", 코덱스_설치)):
            if key in (self.s.get("선택") or []):
                self._깔기(name, cmd, root=False)

    def _확인(self):
        code, out = self._안("google-chrome --version; fc-list :lang=ko | head -1")
        if code != 0 or "Chrome" not in out:
            raise 멈춤("깔기실패", 무엇="구글 크롬", 글="크롬이 실행되지 않아요")
        self._저장(크롬판=out.strip().splitlines()[0][:60], 끝난때=time.time())

    def 다시켜졌나(self):
        """다시 시작을 기다리던 중이었고, 그 뒤로 윈도우가 실제로 다시 켜졌는가"""
        t = self.s.get("재부팅기다림")
        return bool(t) and abs(self.b.켜진때() - t) >= 120

    # -- 다시 시작(사용자가 단추를 눌렀을 때만)
    def 다시시작(self, 확인):
        if 확인 is not True or (self.s.get("멈춤") or {}).get("까닭") != "재부팅":
            return {"ok": False, "말": "지금은 다시 시작할 차례가 아니에요."}
        self._적기("사용자가 [지금 다시 시작]을 눌렀어요. 30초 뒤 윈도우가 다시 시작해요.")
        self.b.다시시작()
        return {"ok": True, "말": "30초 뒤 윈도우가 다시 시작해요. 켜지면 구름을 다시 열어 주세요 — 이어서 할게요."}

    # -- 멈춤 알아채기
    def 살피기(self):
        """구름 전용 배포판이 대답하는지 봄. 안 하면 그 배포판만 껐다 켬(한 시간에 세 번까지). → {"ok", "다시켬", "말"}"""
        if self.s.get("단계") != "끝":
            return {"ok": False, "말": "아직 준비가 안 끝났어요."}
        if self._안("true", timeout=20)[0] == 0:
            return {"ok": True, "다시켬": False}
        now = time.time()
        recent = [t for t in (self.s.get("다시켬") or []) if now - t < 다시켬_동안]
        if len(recent) >= 다시켬_상한:
            self._저장(멈춤={"까닭": "자꾸멈춤", "말": 말["자꾸멈춤"], "때": now}, 다시켬=recent)
            return {"ok": False, "다시켬": False, "말": 말["자꾸멈춤"]}
        self._적기("구름 전용 우분투가 대답하지 않아 그 배포판만 껐다 켜요.")
        self.b.wsl(["--terminate", 이름], timeout=60)
        self._저장(다시켬=recent + [now])
        ok = self._안("true", timeout=60)[0] == 0
        return {"ok": ok, "다시켬": True, "말": "" if ok else "다시 켰는데도 대답이 없어요."}

    # -- 지우기(이름을 정확히 적고, 한 번 더 확인)
    def 지우기_묻기(self, 다시깔기=False):
        _wsl, names = self.배포판들()
        if 이름 not in names or not self.s.get("만든배포판"):
            return {"ok": False, "말": "구름이 만든 배포판이 없어요. 지울 것이 없습니다."}
        base = self.b.배포판폴더(이름)
        if not base or os.path.normcase(os.path.abspath(base)) != os.path.normcase(os.path.abspath(self.디스크)):
            return {"ok": False, "말": f"'{이름}'이 구름 폴더가 아닌 곳에 있어요. 구름이 만든 것이 아닐 수 있어 지우지 않아요."}
        t = secrets.token_hex(8)
        self._토큰 = {"1": t, "다시깔기": bool(다시깔기), "때": time.time()}
        return {"ok": True, "토큰": t, "대상": 이름, "폴더": self.디스크, "남는것": [n for n in names if n != 이름],
                "말": f"지우는 것은 구름 전용 배포판 '{이름}' 하나예요. 그 안의 크롬 로그인·받은 파일이 모두 사라지고 되돌릴 수 없어요. "
                      "다른 배포판과 WSL 자체는 그대로 둬요. 지우려면 아래 칸에 이름을 그대로 적어 주세요."}

    def 지우기_이름(self, 토큰, 적은이름):
        if not self._토큰 or 토큰 != self._토큰.get("1") or time.time() - self._토큰["때"] > 300:
            return {"ok": False, "말": "확인 시간이 지났어요. 처음부터 다시 눌러 주세요."}
        if str(적은이름 or "").strip() != 이름:
            return {"ok": False, "말": f"이름이 달라요. '{이름}'을 그대로 적어 주세요."}
        self._토큰["2"] = secrets.token_hex(8)
        return {"ok": True, "토큰": self._토큰["2"], "말": f"마지막 확인이에요. '{이름}'을 정말 지울까요? 되돌릴 수 없어요."}

    def 지우기_실행(self, 토큰):
        tk = self._토큰
        if not tk or not tk.get("2") or 토큰 != tk["2"] or time.time() - tk["때"] > 300:
            return {"ok": False, "말": "확인 시간이 지났어요. 처음부터 다시 눌러 주세요."}
        self._토큰 = {}
        if self._thread and self._thread.is_alive():
            return {"ok": False, "말": "지금 설치하는 중이에요. 끝난 뒤에 지울 수 있어요."}
        self.b.wsl(["--terminate", 이름], timeout=60)
        code, out = self.b.wsl(["--unregister", 이름], timeout=300)          # 이름은 위의 정해 둔 값 하나뿐(바깥에서 받은 글을 넣지 않음)
        if code != 0 or 이름 in self.배포판들()[1]:
            return {"ok": False, "말": f"지우지 못했어요({(out.strip().splitlines() or [code])[-1]})."}
        self.b.폴더지우기(self.디스크)
        had = self.s.get("원래WSL")
        self._적기(f"구름 전용 배포판 '{이름}'을 지웠어요.")
        if tk.get("다시깔기"):
            self._저장(단계="이미지받기", 만든배포판=False, 멈춤=None, 다시켬=[])
            self.이어가기()
            return {"ok": True, "말": "지웠어요. 새로 깔기 시작했어요."}
        self.b.폴더지우기(os.path.join(self.폴더, "받은것"))
        self._저장(단계="없음", 만든배포판=False, 멈춤=None, 다시켬=[], 이미지=None, 재부팅기다림=None)
        return {"ok": True, "말": f"'{이름}'을 지웠어요. " + ("다른 배포판과 WSL 은 그대로예요." if had else
                "윈도우의 리눅스 기능(WSL)은 그대로 켜 뒀어요 — 끄려면 윈도우 설정의 '선택적 기능'에서 직접 끌 수 있어요.")}


_하나 = {"값": None}


def 하나(log=print):
    if _하나["값"] is None:
        _하나["값"] = 준비(log=log)
    return _하나["값"]


def 붙이기(app, log=print):
    """웹 길: /api/workpc/* — 화면의 [작업 PC 준비] 카드가 씀."""
    import asyncio

    from fastapi import Request

    async def body(request):
        try:
            d = await request.json()
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}

    @app.get("/api/workpc/state")
    async def state():
        p = 하나(log)
        stop = (p.s.get("멈춤") or {}).get("까닭")
        if p.s.get("단계") not in ("없음", None, "끝") and not p.상태()["하는중"] and (not stop or (stop == "재부팅" and p.다시켜졌나())):
            p.이어가기()                                      # 꺼졌다 켜진 뒤(다시 시작 뒤 포함) 화면을 열면 하던 곳부터 이어서
        return {"ok": True, **p.상태()}

    @app.post("/api/workpc/check")
    async def check():
        p = 하나(log)
        c = await asyncio.to_thread(p.검사)
        return {"ok": True, "검사": c, "받을것": await asyncio.to_thread(p.받을것, ("클로드", "코덱스"))}

    @app.post("/api/workpc/start")
    async def start(request: Request):
        d = await body(request)
        return await asyncio.to_thread(하나(log).시작, d.get("동의"), d.get("선택") or [])

    @app.post("/api/workpc/continue")
    async def cont():
        return 하나(log).이어가기()

    @app.post("/api/workpc/reboot")
    async def reboot(request: Request):
        return 하나(log).다시시작((await body(request)).get("확인"))

    @app.post("/api/workpc/delete")
    async def delete(request: Request):
        d, p = await body(request), 하나(log)
        if d.get("토큰2"):
            return await asyncio.to_thread(p.지우기_실행, d["토큰2"])
        if d.get("토큰"):
            return p.지우기_이름(d["토큰"], d.get("이름"))
        return await asyncio.to_thread(p.지우기_묻기, bool(d.get("다시깔기")))
