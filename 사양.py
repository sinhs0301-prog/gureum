"""이 PC 사양 보기 — 그래픽카드(이름·그래픽 메모리)를 읽어 '이 PC 에서 AI 를 돌릴 만한지' 알려 준다(알려 주기만 — 연결을 막지 않음).
구름은 모델을 받아 켜 주지 않는다. 사용자가 이미 돌리는 AI(이 PC·집 안 다른 PC)나 클라우드 AI 에 연결한다(CPU 로만 도는 작은 AI 는 넣지 않음).
  엔비디아: nvidia-smi · 그 밖(AMD·인텔 아크): 윈도우 등록 정보의 그래픽 메모리 크기
  시험: 환경변수 GUREUM_FAKE_GPU="이름:전체MiB" 또는 "none"
이 PC 에서 이미 켜 둔 AI 서버(OpenAI 호환)는 127.0.0.1 의 흔한 포트에서 찾는다."""
import os
import shutil
import subprocess
import sys

import 주소찾기

넉넉_MiB = 6 * 1024          # 이 이상이면 보통 크기 모델
가벼움_MiB = 4 * 1024        # 이 이상이면 가벼운 모델
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _엔비디아():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10, encoding="utf-8", errors="replace",
                             creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    res = []
    for line in out.splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 3:
            try:
                res.append({"이름": p[0], "전체_MiB": int(float(p[1])), "남은_MiB": int(float(p[2])), "종류": "엔비디아"})
            except ValueError:
                pass
    return res


def _윈도우등록정보():
    """엔비디아가 아닌 그래픽카드 — 윈도우가 적어 둔 그래픽 메모리 크기(내장 그래픽은 작게 나옴)."""
    if os.name != "nt":
        return []
    import winreg
    res = []
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
    except OSError:
        return []
    for i in range(32):
        try:
            sub = winreg.EnumKey(root, i)
        except OSError:
            break
        if not sub.isdigit():
            continue
        try:
            k = winreg.OpenKey(root, sub)
            name = str(winreg.QueryValueEx(k, "DriverDesc")[0])
        except OSError:
            continue
        mib = 0
        for val in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
            try:
                v = winreg.QueryValueEx(k, val)[0]
                mib = int.from_bytes(v, "little") // 2 ** 20 if isinstance(v, bytes) else int(v) // 2 ** 20
                if mib:
                    break
            except (OSError, ValueError, TypeError):
                continue
        low = name.lower()
        if "nvidia" in low or "basic" in low or "virtual" in low or "remote" in low:
            continue
        res.append({"이름": name, "전체_MiB": mib, "남은_MiB": None, "종류": "AMD" if ("amd" in low or "radeon" in low) else ("인텔" if "intel" in low else "기타")})
    return res


def _맥그래픽(brand: str = "", mem_bytes: int = 0):
    """macOS(Apple Silicon 통합 메모리 · Intel Mac) 그래픽/메모리 감지."""
    if not brand and not mem_bytes:
        if sys.platform != "darwin":
            return []
        try:
            brand = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, timeout=4).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            brand = ""
        try:
            mem_bytes = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=4).stdout.strip() or 0)
        except (OSError, ValueError, subprocess.SubprocessError):
            mem_bytes = 0
    if not mem_bytes:
        return []
    total_mib = int(mem_bytes) // (1024 * 1024)
    is_apple = "apple" in brand.lower() or brand.lower().startswith("m")
    # Apple Silicon 은 통합 메모리의 약 75%를 GPU(Metal)로 사용 가능
    gpu_mib = int(total_mib * 0.75) if is_apple else min(total_mib // 4, 4096)
    name = (brand or "Apple Silicon Mac") + (" (통합 메모리)" if is_apple else " (Mac)")
    return [{"이름": name, "전체_MiB": gpu_mib, "남은_MiB": None, "종류": "Apple" if is_apple else "Mac"}]


def 그래픽카드():
    fake = os.environ.get("GUREUM_FAKE_GPU")
    if fake:
        if fake.strip().lower() == "none":
            return []
        name, _, mib = fake.rpartition(":")
        try:
            total = int(mib)
        except ValueError:
            return []
        return [{"이름": name or "시험용 그래픽카드", "전체_MiB": total, "남은_MiB": total, "종류": "시험"}]
    return _엔비디아() + _윈도우등록정보() + _맥그래픽()


def 판정(cards=None):
    """→ {"판정": "넉넉"|"가벼움"|"모자람"|"없음", "카드": {...}|None, "말": 글}"""
    cards = 그래픽카드() if cards is None else cards
    best = max(cards, key=lambda c: c.get("전체_MiB") or 0) if cards else None
    mib = (best or {}).get("전체_MiB") or 0
    gb = round(mib / 1024)
    if best is None:
        return {"판정": "없음", "카드": None,
                "말": "AI 를 돌릴 그래픽카드를 찾지 못했어요. 다른 PC 에서 돌리는 AI 의 주소를 넣거나 클라우드 AI 열쇠를 연결하면 돼요."}
    if mib >= 넉넉_MiB:
        return {"판정": "넉넉", "카드": best,
                "말": f"{best['이름']}(그래픽 메모리 {gb}GB) — 이 PC 에서 AI 를 돌릴 수 있어요. 이 PC 의 AI 를 쓰면 대화가 밖으로 나가지 않고 돈이 들지 않아요."}
    if mib >= 가벼움_MiB:
        return {"판정": "가벼움", "카드": best,
                "말": f"{best['이름']}(그래픽 메모리 {gb}GB) — 이 PC 에서는 가벼운 AI 를 돌릴 수 있어요. 어려운 일은 더 큰 AI 가 잘해요."}
    return {"판정": "모자람", "카드": best,
            "말": f"{best['이름']}(그래픽 메모리 {gb if mib >= 1024 else '1 미만'}GB) — 이 PC 에서 AI 를 돌리기에는 그래픽 메모리가 모자라요(4GB 이상 필요). "
                  "다른 PC 에서 돌리는 AI 의 주소를 넣거나 클라우드 AI 열쇠를 연결하면 돼요."}


def 켜진서버():
    """이 PC(127.0.0.1)에서 이미 켜져 있는 OpenAI 호환 AI 서버 → [{"주소", "프로그램", "모델": [...]}]. 구름 자신의 포트는 건너뜀."""
    own = os.environ.get("GUREUM_PORT")
    return 주소찾기.찾기("127.0.0.1", 건너뛸포트=int(own) if own and own.isdigit() else None)["후보"]


def 보기():
    v = 판정()
    v["카드들"] = 그래픽카드()
    return v
