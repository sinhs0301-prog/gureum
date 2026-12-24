"""이 PC 사양 보기 — 그래픽카드(이름·그래픽 메모리)를 읽어 '내 그래픽카드로 AI 를 돌릴 수 있는지' 판정한다.
구름은 그래픽카드가 있거나 클라우드 AI 를 연결한 PC 를 기준으로 한다(CPU 로만 도는 작은 AI 는 넣지 않음).
  엔비디아: nvidia-smi · 그 밖(AMD·인텔 아크): 윈도우 등록 정보의 그래픽 메모리 크기
  시험: 환경변수 GUREUM_FAKE_GPU="이름:전체MiB" 또는 "none"
이 PC 에서 이미 켜 둔 AI 서버(OpenAI 호환)는 127.0.0.1 의 흔한 포트에서 찾는다."""
import json
import os
import shutil
import subprocess

넉넉_MiB = 6 * 1024          # 이 이상이면 보통 크기 모델
가벼움_MiB = 4 * 1024        # 이 이상이면 가벼운 모델
흔한포트 = (1234, 8080, 8000, 5001, 5000, 11434, 8081, 8083)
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
    return _엔비디아() + _윈도우등록정보()


def _모델표():
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "추천모델.json"), encoding="utf-8") as f:
            return json.load(f).get("모델") or []
    except (OSError, ValueError):
        return []


def 판정(cards=None):
    """→ {"판정": "넉넉"|"가벼움"|"모자람"|"없음", "카드": {...}|None, "말": 글, "추천": 모델표 항목|None}"""
    cards = 그래픽카드() if cards is None else cards
    best = max(cards, key=lambda c: c.get("전체_MiB") or 0) if cards else None
    mib = (best or {}).get("전체_MiB") or 0
    gb = round(mib / 1024)
    if best is None:
        return {"판정": "없음", "카드": None, "추천": None,
                "말": "이 PC 에서는 AI 를 돌릴 그래픽카드를 찾지 못했어요. 클라우드 AI 열쇠를 연결하면 바로 쓸 수 있어요."}
    pick = None
    for m in sorted(_모델표(), key=lambda m: -int(m.get("필요_MiB") or 0)):
        if mib >= int(m.get("필요_MiB") or 0):
            pick = m
            break
    if mib >= 넉넉_MiB:
        return {"판정": "넉넉", "카드": best, "추천": pick,
                "말": f"{best['이름']}(그래픽 메모리 {gb}GB)로 AI 를 이 PC 안에서 돌릴 수 있어요. 대화가 밖으로 나가지 않고 돈이 들지 않아요."}
    if mib >= 가벼움_MiB:
        return {"판정": "가벼움", "카드": best, "추천": pick,
                "말": f"{best['이름']}(그래픽 메모리 {gb}GB)로 가벼운 AI 를 돌릴 수 있어요. 어려운 일은 클라우드 AI 가 더 잘해요."}
    return {"판정": "모자람", "카드": best, "추천": None,
            "말": f"{best['이름']}(그래픽 메모리 {gb if mib >= 1024 else '1 미만'}GB)는 AI 를 돌리기에 그래픽 메모리가 모자라요(4GB 이상 필요). "
                  "클라우드 AI 열쇠를 연결하면 바로 쓸 수 있어요."}


def 켜진서버(ports=흔한포트, timeout=0.6):
    """이 PC(127.0.0.1)에서 이미 켜져 있는 OpenAI 호환 AI 서버 → [{"주소", "모델": [...]}]. 구름 자신의 포트는 건너뜀."""
    import httpx
    own = os.environ.get("GUREUM_PORT")
    extra = os.environ.get("GUREUM_SCAN_PORTS")          # 시험·특수한 포트용: "1234,8080" 꼴이면 이 포트들만 봄
    if extra:
        ports = tuple(int(x) for x in extra.replace(" ", "").split(",") if x.isdigit())
    def one(p):
        try:
            r = httpx.get(f"http://127.0.0.1:{p}/v1/models", timeout=timeout, trust_env=False)
            if r.status_code != 200:
                return None
            d = r.json()
            ids = [str(m.get("id")) for m in (d.get("data") or []) if isinstance(m, dict) and m.get("id")]
        except Exception:  # noqa: BLE001
            return None
        return {"주소": f"127.0.0.1:{p}", "모델": ids[:20]} if ids else None

    ports = [p for p in ports if not (own and str(p) == own)]
    if not ports:
        return []
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=len(ports)) as ex:      # 닫힌 포트는 답이 늦어서 한꺼번에 봄
        return [x for x in ex.map(one, ports) if x]


def 보기():
    v = 판정()
    v["카드들"] = 그래픽카드()
    return v
