"""AI 주소 찾기 — 사용자가 넣은 주소로 이미 켜져 있는 AI 서버(OpenAI 호환)를 찾는다.
  받는 꼴: 192.168.1.20 · 192.168.1.20:1234 · localhost:8080 · http://192.168.1.20:1234/v1 · https://이름/v1
  포트가 없으면 '그 주소 한 곳'에서만 흔한 포트를 확인한다. 집 안 다른 기기를 훑어 찾지 않는다.
  못 찾으면 까닭을 갈래로 나눠 한 줄로 알려 준다(꺼짐 · 주소 틀림 · 닿지 않음 · 바깥 접속 안 받음 · 열쇠 필요 · AI 서버 아님 · 모델 없음 · 대화 길이 짧음).
구름은 모델을 받아 켜 주지 않는다 — 사용자가 이미 돌리는 AI 에 연결한다."""
import ipaddress
import os
import re
import socket
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

# 포트가 없을 때 확인하는 흔한 포트: LM Studio 1234 · Ollama 11434 · llama.cpp 8080 · vLLM 8000 · KoboldCpp 5001 · text-generation-webui 5000 · 그 밖 8081·8083
흔한포트 = (1234, 11434, 8080, 8000, 5001, 5000, 8081, 8083)
만든곳 = {"llamacpp": "llama.cpp", "vllm": "vLLM", "library": "Ollama", "organization_owner": "LM Studio", "koboldcpp": "KoboldCpp"}   # 서버가 스스로 밝힌 값만(포트로 짐작하지 않음)
필요_문맥 = 8192          # 이보다 짧으면 구름의 안내 글·도구 설명과 대화가 들어가지 않음(서버가 실제 토큰 수를 알려 주면 그 수로 다시 셈 — 길이셈)
권하는_문맥 = 16384
답_여유 = 3000            # 안내 글·도구 설명 말고 최소한 남아야 하는 자리(사용자 말 + 답 한 번)
대화_여유 = 12000         # 검색 결과·파일·앞 대화까지 넉넉히 들어가는 자리

말 = {
    "빈칸": "주소를 넣어 주세요. 예: 192.168.1.20 또는 192.168.1.20:1234",
    "주소틀림": "주소를 알아볼 수 없어요. IP 나 이름을 다시 확인해 주세요. 예: 192.168.1.20 또는 192.168.1.20:1234",
    "이름모름": "그 이름의 기기를 찾지 못했어요(주소가 틀렸어요). IP 로 넣어 보세요. 예: 192.168.1.20",
    "꺼짐": "그 주소에서 AI 가 꺼져 있어요. AI 프로그램(LM Studio·Ollama·llama.cpp 등)에서 서버를 켠 뒤 다시 눌러 주세요.",
    "닿지않음": "그 주소에 닿지 않아요. IP 가 맞는지, 그 PC 가 켜져 있고 같은 공유기에 연결돼 있는지 확인해 주세요.",
    "바깥안받음": ("그 PC 가 다른 기기의 접속을 받지 않고 있어요(또는 AI 가 꺼져 있어요). 그 PC 의 AI 프로그램에서 '네트워크에서 접속 허용'을 켜고"
               "(LM Studio: Serve on Local Network · Ollama: OLLAMA_HOST=0.0.0.0 · llama.cpp: --host 0.0.0.0) 방화벽에서 그 포트를 열어 주세요."),
    "열쇠필요": "이 서버는 열쇠(API 키)가 있어야 해요. 열쇠 칸에 넣고 다시 눌러 주세요.",
    "열쇠틀림": "열쇠(API 키)가 맞지 않아요. 다시 확인해 주세요.",
    "서버아님": "그 주소는 열려 있지만 AI 서버(OpenAI 호환)가 아니에요. AI 프로그램의 포트를 붙여 주세요. 예: 192.168.1.20:1234",
    "모델없음": "서버는 켜져 있는데 올라온 모델이 없어요. AI 프로그램에서 모델을 하나 올린 뒤 다시 눌러 주세요.",
    "대화길이": ("AI 는 연결되지만 대화 길이(컨텍스트)가 너무 짧게 설정돼 있어요{지금}. AI 프로그램에서 대화 길이(Context Length)를 "
             "{권함} 이상으로 올리고 모델을 다시 올려 주세요."),
    "답없음": "연결은 됐는데 답이 흘러나오지 않아요. 모델이 다 올라왔는지 확인하고 다시 눌러 주세요.",
}
_문맥글 = re.compile(r"context|n_ctx|too long|too many tokens|exceed|maximum.{0,20}token|token limit|prompt is too", re.I)


def 포트표():
    """확인할 흔한 포트. 시험·특수한 포트용: 환경변수 GUREUM_SCAN_PORTS="1234,8080" 이면 이 포트들만."""
    extra = os.environ.get("GUREUM_SCAN_PORTS")
    if extra:
        return tuple(int(x) for x in extra.replace(" ", "").split(",") if x.isdigit())
    return 흔한포트


def 풀기(text):
    """→ {"ok", "scheme", "host", "port"(없으면 None), "path", "찾아봄"(포트를 찾아봐야 하는가), "까닭"}"""
    s = str(text or "").strip().strip('"').strip("'").strip()
    if not s:
        return {"ok": False, "까닭": "빈칸"}
    if len(s) > 300 or any(ch.isspace() for ch in s):
        return {"ok": False, "까닭": "주소틀림"}
    explicit = bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", s))
    try:
        u = urllib.parse.urlsplit(s if explicit else "http://" + s)
        host, port = u.hostname, u.port
    except ValueError:
        return {"ok": False, "까닭": "주소틀림"}
    if u.scheme not in ("http", "https") or not host or u.username or u.password:
        return {"ok": False, "까닭": "주소틀림"}
    if not re.fullmatch(r"[A-Za-z0-9._\-:]+", host):
        return {"ok": False, "까닭": "주소틀림"}
    if re.fullmatch(r"[\d.]+", host):
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            return {"ok": False, "까닭": "주소틀림"}
    path = re.sub(r"/(chat/completions|completions|models)$", "", re.sub(r"/+$", "", u.path or ""))
    probe = port is None and path in ("", "/v1") and u.scheme == "http"
    return {"ok": True, "scheme": u.scheme, "host": host, "port": port, "path": path, "찾아봄": probe}


def _주소(p, port=None):
    port = port or p.get("port")
    host = f"[{p['host']}]" if ":" in p["host"] else p["host"]
    path = p.get("path") or ""
    if path in ("", "/", "/api"):
        path = "/v1"
    return f"{p['scheme']}://{host}" + (f":{port}" if port else "") + path


def 이PC(host):
    h = str(host or "").lower()
    if h in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return True
    try:
        if ipaddress.ip_address(h).is_loopback:
            return True
    except ValueError:
        pass
    try:
        mine = {x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None)}
    except OSError:
        mine = set()
    return h in mine or h == socket.gethostname().lower()


def 닿는지(host, port, timeout=1.5):
    """→ '열림' | '거절'(기기는 있는데 그 포트가 닫힘) | '시간초과' | '이름모름' | '안됨'"""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return "이름모름"
    last = "안됨"
    for fam, kind, proto, _n, addr in infos[:2]:
        s = socket.socket(fam, kind, proto)
        s.settimeout(timeout)
        try:
            s.connect(addr)
            return "열림"
        except ConnectionRefusedError:
            last = "거절"
        except (socket.timeout, TimeoutError):
            last = "시간초과"
        except OSError:
            last = "안됨"
        finally:
            s.close()
    return last


def _보기(base, key="", timeout=3.0):
    """base/models 를 읽음 → {"상태": '모델'|'모델없음'|'열쇠'|'서버아님'|'안닿음', "모델": [...], "코드"}"""
    import httpx
    if key and not key.isascii():
        return {"상태": "열쇠", "모델": [], "코드": 401}
    h = {"Authorization": "Bearer " + key} if key else {}
    try:
        r = httpx.get(base + "/models", headers=h, timeout=httpx.Timeout(timeout, connect=min(timeout, 1.5)), trust_env=False)
    except Exception:  # noqa: BLE001
        return {"상태": "안닿음", "모델": []}
    if r.status_code in (401, 403):
        return {"상태": "열쇠", "모델": [], "코드": r.status_code}
    if r.status_code != 200:
        return {"상태": "서버아님", "모델": [], "코드": r.status_code}
    try:
        d = r.json()
    except ValueError:
        return {"상태": "서버아님", "모델": [], "코드": 200}
    data = d.get("data") if isinstance(d, dict) else d
    if not isinstance(data, list):
        return {"상태": "서버아님", "모델": [], "코드": 200}
    ids = [str(m.get("id")) for m in data if isinstance(m, dict) and m.get("id")]
    who = next((만든곳[str(m.get("owned_by"))] for m in data if isinstance(m, dict) and str(m.get("owned_by")) in 만든곳), "")
    return {"상태": "모델" if ids else "모델없음", "모델": ids[:50], "프로그램": who}


def 찾기(text, key="", 건너뛸포트=None):
    """사용자가 넣은 주소 → {"ok", "후보": [{"주소", "프로그램", "모델": [...]}], "까닭", "말", "이PC"}"""
    p = 풀기(text)
    if not p["ok"]:
        return {"ok": False, "후보": [], "까닭": p["까닭"], "말": 말[p["까닭"]]}
    host, local = p["host"], 이PC(p["host"])
    ports = [x for x in 포트표() if x != 건너뛸포트] if p["찾아봄"] else [p["port"] or (443 if p["scheme"] == "https" else 80)]

    def one(port):
        st = 닿는지(host, port)
        if st != "열림":
            return {"포트": port, "닿음": st, "상태": "안닿음", "모델": []}
        base = _주소(p, port if (p["찾아봄"] or p["port"]) else None)
        v = _보기(base, key)
        return {"포트": port, "닿음": st, "주소": base, **v}

    with ThreadPoolExecutor(max_workers=max(1, len(ports))) as ex:      # 닫힌 포트는 답이 늦어서 한꺼번에 봄
        seen = list(ex.map(one, ports))
    found = [{"주소": x["주소"], "프로그램": x.get("프로그램") or "", "모델": x["모델"]} for x in seen if x["상태"] == "모델"]
    if found:
        return {"ok": True, "후보": found, "이PC": local}
    why = _까닭(seen, local)
    return {"ok": False, "후보": [], "까닭": why, "말": 말[why], "이PC": local}


def _까닭(seen, local):
    st = {x["상태"] for x in seen}
    reach = {x["닿음"] for x in seen}
    if "모델없음" in st:
        return "모델없음"
    if "열쇠" in st:
        return "열쇠필요"
    if "서버아님" in st:
        return "서버아님"
    if reach == {"이름모름"}:
        return "이름모름"
    if "거절" in reach:
        return "꺼짐" if local else "바깥안받음"
    if local:
        return "꺼짐"
    return "닿지않음"


def 시험까닭(주소글, 결과):
    """내두뇌.연결시험 이 실패했을 때 → (까닭, 한 줄 말). 결과 = 그 시험이 돌려준 것({"코드", "오류"} 등)."""
    code = 결과.get("코드")
    text = str(결과.get("오류") or "")
    if code in (401, 403) or "열쇠" in text and "틀렸" in text:
        return "열쇠틀림", 말["열쇠틀림"]
    if code in (400, 413, 422, 500) and _문맥글.search(str(결과.get("오류원문") or text)):
        return "대화길이", 말["대화길이"].format(지금="", 권함=f"{권하는_문맥:,}")
    if "비어 있어요" in text:
        return "답없음", 말["답없음"]
    if "모델을 하나도" in text:
        return "모델없음", 말["모델없음"]
    p = 풀기(주소글)
    if p.get("ok") and code is None:
        port = p["port"] or (443 if p["scheme"] == "https" else 80)
        st = 닿는지(p["host"], port)
        local = 이PC(p["host"])
        if st == "이름모름":
            return "이름모름", 말["이름모름"]
        if st == "거절":
            return ("꺼짐", 말["꺼짐"]) if local else ("바깥안받음", 말["바깥안받음"])
        if st in ("시간초과", "안됨"):
            return ("꺼짐", 말["꺼짐"]) if local else ("닿지않음", 말["닿지않음"])
    if code == 404:
        return "서버아님", 말["서버아님"]
    return "", text


def 설정된_문맥(base, model="", key=""):
    """서버가 알려 주는 '지금 설정된' 대화 길이(토큰) → 수 또는 None. llama.cpp(/props) · LM Studio(/api/v0/models) 만 알 수 있음."""
    import httpx
    root = re.sub(r"/v1$", "", base.rstrip("/"))
    h = {"Authorization": "Bearer " + key} if key else {}
    try:
        with httpx.Client(timeout=httpx.Timeout(3.0, connect=1.5), trust_env=False, headers=h) as c:
            try:
                r = c.get(root + "/props")
                if r.status_code == 200:
                    n = ((r.json() or {}).get("default_generation_settings") or {}).get("n_ctx")
                    if isinstance(n, int) and n > 0:
                        return n
            except (httpx.HTTPError, ValueError):
                pass
            try:
                r = c.get(root + "/api/v0/models")
                if r.status_code == 200:
                    for m in (r.json() or {}).get("data") or []:
                        if isinstance(m, dict) and (not model or m.get("id") == model) and isinstance(m.get("loaded_context_length"), int):
                            return m["loaded_context_length"]
            except (httpx.HTTPError, ValueError):
                pass
    except Exception:  # noqa: BLE001
        return None
    return None


def 길이셈(받은토큰=None):
    """구름의 안내 글·도구 설명이 그 AI 에서 실제로 차지한 토큰 수 → (꼭 필요한 대화 길이, 권하는 대화 길이). 모르면 기본값."""
    if not 받은토큰:
        return 필요_문맥, 권하는_문맥
    need = max(필요_문맥, int(받은토큰) + 답_여유)
    want = 권하는_문맥
    while want < int(받은토큰) + 대화_여유:
        want *= 2
    return need, want


def 문맥글인가(text):
    return bool(_문맥글.search(str(text or "")))
