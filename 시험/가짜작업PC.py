"""가짜 바깥일 — 작업 PC 준비(작업PC.py)를 실제 설치 없이 돌려 보는 데 쓴다. wsl 명령·관리자 창·받기·다시 시작을 흉내 내고, 받은 명령을 모두 적어 둔다.
이 파일은 실제 wsl.exe 를 부르지 않고, 관리자 권한·다시 시작·인터넷도 쓰지 않는다."""
import hashlib
import os
import shutil

우분투_내용 = b"gajja-ubuntu-image " * 4000


class 가짜바깥:
    def __init__(self, *, wsl=False, 배포판=None, 관리자="허용", 재부팅필요=True, 여유GB=200, 메모리GB=16, 빌드=26200, 장치="AMD64", 가상화=True,
                 받기끊김=0, 깔기끊김="", 멈춤횟수=0, 틀린합=False):
        self.wsl_on, self.배포판 = wsl, dict(배포판 or {})          # 이름 → 폴더
        self.관리자, self.재부팅필요, self.켜기대기 = 관리자, 재부팅필요, False
        self.값 = {"빌드": 빌드, "장치": 장치, "메모리GB": 메모리GB, "가상화": 가상화}
        self.여유GB, self.받기끊김, self.깔기끊김, self.멈춤횟수, self.틀린합 = 여유GB, 받기끊김, 깔기끊김, 멈춤횟수, 틀린합
        self.명령, self.관리자명령, self.안명령, self.다시시작부름, self.켜짐 = [], [], [], 0, 1000.0
        self.wslconf, self.받은주소 = "", []

    # -- 시험이 부르는 것
    def 다시켜기(self):
        """윈도우를 다시 시작한 것처럼"""
        self.켜짐 += 5000
        if self.켜기대기:
            self.wsl_on, self.켜기대기 = True, False

    # -- 작업PC 가 부르는 것
    def wsl(self, args, timeout=60, 넣을글=None):
        args = list(args)
        self.명령.append(args)
        if args[:1] == ["--status"]:
            return (0, "기본 버전: 2") if self.wsl_on else (50, "Linux용 Windows 하위 시스템이 설치되어 있지 않습니다.")
        if not self.wsl_on:
            return 50, "Linux용 Windows 하위 시스템이 설치되어 있지 않습니다."
        if args[:2] == ["--list", "--quiet"]:
            return (0, "\n".join(self.배포판)) if self.배포판 else (-1, "설치된 배포판이 없습니다.")
        if args[:1] == ["--import"]:
            name, folder, file = args[1], args[2], args[3]
            if not os.path.isfile(file):
                return 1, "지정된 파일을 찾을 수 없습니다."
            os.makedirs(folder, exist_ok=True)
            open(os.path.join(folder, "ext4.vhdx"), "wb").write(b"x" * 100)
            self.배포판[name] = folder
            return 0, "작업을 완료했습니다."
        if args[:1] == ["--terminate"]:
            return 0, ""
        if args[:1] == ["--unregister"]:
            return (0, "등록 취소 중") if self.배포판.pop(args[1], None) is not None else (1, "해당 이름의 배포가 없습니다.")
        if args[:1] == ["--distribution"]:
            name, user, cmd = args[1], args[3], args[-1]
            if name not in self.배포판:
                return 1, "해당 이름의 배포가 없습니다."
            self.안명령.append((user, cmd))
            if cmd == "true":
                if self.멈춤횟수 > 0:
                    self.멈춤횟수 -= 1
                    return -9, "시간이 넘도록 답이 없어요"
                return 0, ""
            if "cat > /etc/wsl.conf" in cmd:
                self.wslconf = 넣을글 or ""
                return 0, ""
            if cmd.startswith("ls /mnt/c"):
                off = "enabled=false" in self.wslconf.split("[interop]")[0] and "enabled=false" in self.wslconf.split("[interop]")[-1]
                return (0, "0\n없음\ngureum\n") if off else (0, "12\n/mnt/c/Windows/system32/cmd.exe\nroot\n")
            if self.깔기끊김 and self.깔기끊김 in cmd:
                self.깔기끊김 = ""
                return 100, "E: Failed to fetch — 연결이 끊겼습니다"
            if "google-chrome --version" in cmd:
                return 0, "Google Chrome 143.0.7499.40\n/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc: Noto Sans CJK KR\n"
            return 0, ""
        return 1, "모르는 명령"

    def 관리자로(self, args):
        self.관리자명령.append(list(args))
        if self.관리자 == "거절":
            return 1223
        if self.관리자 == "실패":
            return 1
        if self.재부팅필요:
            self.켜기대기 = True
        else:
            self.wsl_on = True
        return 0

    def 검사값(self):
        return dict(self.값)

    def 디스크여유(self, folder):
        return int(self.여유GB * 1024 ** 3)

    def 켜진때(self):
        return self.켜짐

    def 다시시작(self):
        self.다시시작부름 += 1

    def 글받기(self, url):
        self.받은주소.append(url)
        sha = hashlib.sha256(우분투_내용).hexdigest() if not self.틀린합 else "0" * 64
        return f"{'1' * 64} *ubuntu-24.04.4-wsl-amd64.wsl\n{sha} *ubuntu-24.04.5-wsl-amd64.wsl\n{'2' * 64} *ubuntu-24.04.5-desktop-amd64.iso\n"

    def 크기묻기(self, url):
        return 388975696 if url.endswith(".wsl") else 151773312

    def 받기(self, url, path, 알림=None):
        self.받은주소.append(url)
        part = path + ".받는중"
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if self.받기끊김 > 0:
            self.받기끊김 -= 1
            with open(part, "ab") as f:
                f.write(우분투_내용[have:have + len(우분투_내용) // 3])
            raise ConnectionError("끊김")
        with open(part, "ab") as f:
            f.write(우분투_내용[have:])
        if 알림:
            알림(len(우분투_내용), len(우분투_내용))
        os.replace(part, path)

    def 배포판폴더(self, name):
        return self.배포판.get(name)

    def 폴더지우기(self, folder):
        shutil.rmtree(folder, ignore_errors=True)
