"""목소리 대화(공개판) — 내 PC 브라우저 기본 음성(설치 0) 또는 사용자가 연결한 로컬 STT·TTS 서버를 쓴다.

· 만든 곳의 서버에 음성을 보내지 않는다.
· 기본값은 '브라우저' 방식(추가 설치 없이 한국어·영어·중국어·일본어 말하고 듣기 바로 동작).
· 원하면 설정에서 내 PC·집 안의 OpenAI 호환 STT(Whisper 등) · TTS(Kokoro·Piper·CosyVoice 등) 서버 주소를 연결할 수 있다.
· 열쇠(API 키)가 필요한 로컬/사설 서버라면 보호저장(DPAPI)으로 잠가서만 저장하고, 평문으로 남기지 않는다."""
import contextlib
import json
import os
import urllib.parse

import httpx

import 보호저장
import 언어
import 자리

허용방식 = ("브라우저", "로컬서버")
허용속도 = (1.0, 1.2, 1.4)
최대오디오_바이트 = 10 * 1024 * 1024   # 10MB
언어코드 = {"ko": "ko", "en": "en", "zh": "zh", "ja": "ja"}

기본설정 = {
    "방식": "브라우저",
    "속도": 1.0,
    "글답도읽기": False,
    "자동이어듣기": True,
    "stt_주소": "",
    "stt_모델": "whisper-1",
    "tts_주소": "",
    "tts_모델": "tts-1",
    "tts_목소리": "alloy",
}


def _열쇠파일() -> str:
    return 자리.안("목소리열쇠.json.보호")


def _열쇠읽기() -> dict:
    p = _열쇠파일()
    if not os.path.isfile(p):
        return {}
    try:
        raw = 보호저장.열기(open(p, "rb").read())
        d = json.loads(raw.decode("utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _열쇠저장(kind: str, val: str) -> bool:
    cur = _열쇠읽기()
    if val:
        cur[kind] = str(val).strip()
    else:
        cur.pop(kind, None)
    p = _열쇠파일()
    if not cur:
        with contextlib.suppress(OSError):
            os.remove(p)
        return True
    blob = 보호저장.잠그기(json.dumps(cur, ensure_ascii=False).encode("utf-8"))
    if not blob:
        return False
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "wb") as f:
        f.write(blob)
    os.replace(tmp, p)
    return True


def 주소다듬기(raw: str) -> tuple[str, str]:
    """사용자 입력 서버 주소 정규화 → (정규화 주소, 오류). 빈칸은 허용(미사용)."""
    s = str(raw or "").strip()
    if not s:
        return "", ""
    if len(s) > 240 or any(ch.isspace() for ch in s):
        return "", "서버 주소를 다시 확인해 주세요."
    if not s.startswith(("http://", "https://")):
        s = "http://" + s
    try:
        u = urllib.parse.urlsplit(s)
    except ValueError:
        return "", "서버 주소 형식이 올바르지 않아요."
    if u.scheme not in ("http", "https") or not u.hostname:
        return "", "http:// 또는 https:// 주소만 넣을 수 있어요."
    if u.username or u.password:
        return "", "주소 안에 아이디·비밀번호를 넣지 마세요."
    return s.rstrip("/"), ""


def 정리(cfg_voice: dict | None) -> dict:
    v = dict(기본설정)
    if isinstance(cfg_voice, dict):
        if cfg_voice.get("방식") in 허용방식:
            v["방식"] = cfg_voice["방식"]
        try:
            sp = round(float(cfg_voice.get("속도", 1.0)), 1)
            v["속도"] = sp if sp in 허용속도 else 1.0
        except (TypeError, ValueError):
            v["속도"] = 1.0
        v["글답도읽기"] = bool(cfg_voice.get("글답도읽기", False))
        v["자동이어듣기"] = bool(cfg_voice.get("자동이어듣기", True))
        for k in ("stt_주소", "tts_주소"):
            norm, err = 주소다듬기(cfg_voice.get(k) or "")
            v[k] = norm if not err else ""
        for k, dflt in (("stt_모델", "whisper-1"), ("tts_모델", "tts-1"), ("tts_목소리", "alloy")):
            s = str(cfg_voice.get(k) or "").strip()[:80]
            v[k] = s or dflt
    return v


def 상태(cfg_voice: dict | None) -> dict:
    v = 정리(cfg_voice)
    keys = _열쇠읽기()
    return {
        **v,
        "속도목록": list(허용속도),
        "방식목록": list(허용방식),
        "stt_있음": bool(v["stt_주소"]),
        "tts_있음": bool(v["tts_주소"]),
        "stt_열쇠있음": bool(keys.get("stt")),
        "tts_열쇠있음": bool(keys.get("tts")),
    }


def 바꾸기(cur_voice: dict | None, patch: dict, *, 대표PC: bool = True) -> tuple[dict, str]:
    """설정 변경 검증 → (새 설정, 오류). 서버 주소·방식·열쇠 변경은 대표 PC 에서만."""
    v = 정리(cur_voice)
    d = dict(patch or {})
    if "속도" in d:
        try:
            sp = round(float(d["속도"]), 1)
            if sp not in 허용속도:
                return v, "말 속도는 1.0 · 1.2 · 1.4 중에서 골라 주세요."
            v["속도"] = sp
        except (TypeError, ValueError):
            return v, "말 속도 값이 올바르지 않아요."
    if "글답도읽기" in d:
        v["글답도읽기"] = bool(d["글답도읽기"])
    if "자동이어듣기" in d:
        v["자동이어듣기"] = bool(d["자동이어듣기"])

    priv_fields = ("방식", "stt_주소", "stt_모델", "stt_열쇠", "tts_주소", "tts_모델", "tts_목소리", "tts_열쇠")
    if any(k in d for k in priv_fields) and not 대표PC:
        return v, "목소리 서버 설정은 구름이 켜져 있는 PC(대표 PC) 화면에서 바꿔 주세요."

    if "방식" in d:
        if d["방식"] not in 허용방식:
            return v, "지원하지 않는 목소리 방식이에요."
        v["방식"] = d["방식"]
    for k in ("stt_주소", "tts_주소"):
        if k in d:
            norm, err = 주소다듬기(d.get(k) or "")
            if err:
                return v, err
            v[k] = norm
    for k, dflt in (("stt_모델", "whisper-1"), ("tts_모델", "tts-1"), ("tts_목소리", "alloy")):
        if k in d:
            v[k] = str(d.get(k) or "").strip()[:80] or dflt
    if "stt_열쇠" in d and d["stt_열쇠"] is not None:
        if not _열쇠저장("stt", str(d["stt_열쇠"])):
            return v, "이 PC 에서 열쇠를 안전하게 잠글 수 없어 저장하지 않았어요."
    if "tts_열쇠" in d and d["tts_열쇠"] is not None:
        if not _열쇠저장("tts", str(d["tts_열쇠"])):
            return v, "이 PC 에서 열쇠를 안전하게 잠글 수 없어 저장하지 않았어요."
    return v, ""


def _끝주소(base: str, suffix: str) -> str:
    b = base.rstrip("/")
    if b.endswith(suffix):
        return b
    if b.endswith("/v1"):
        return b + suffix
    return b + "/v1" + suffix


async def 받아쓰기(cfg_voice: dict | None, audio_bytes: bytes, *, filename: str = "voice.webm", lang: str = "ko", content_type: str = "audio/webm") -> dict:
    """사용자가 설정한 로컬 OpenAI 호환 STT 서버로 음성을 글로 바꾼다."""
    v = 정리(cfg_voice)
    if v["방식"] != "로컬서버" or not v["stt_주소"]:
        return {"ok": False, "방식": "브라우저", "오류": "로컬 받아쓰기(STT) 서버가 설정되어 있지 않아요."}
    if not audio_bytes:
        return {"ok": False, "오류": "음성 데이터가 비어 있어요."}
    if len(audio_bytes) > 최대오디오_바이트:
        return {"ok": False, "오류": "음성 파일이 너무 커요(최대 10MB)."}
    url = _끝주소(v["stt_주소"], "/audio/transcriptions")
    key = _열쇠읽기().get("stt") or ""
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    code = 언어코드.get(언어.정규화(lang), "ko")
    safe_name = os.path.basename(str(filename or "voice.webm"))[:60] or "voice.webm"
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=httpx.Timeout(30.0, connect=4.0)) as cl:
            r = await cl.post(
                url,
                headers=headers,
                data={"model": v["stt_모델"], "language": code},
                files={"file": (safe_name, audio_bytes, content_type or "audio/webm")},
            )
            r.raise_for_status()
            ctype = (r.headers.get("content-type") or "").lower()
            if "json" in ctype:
                j = r.json()
                text = str(j.get("text") or "").strip()
            else:
                text = r.text.strip()
        return {"ok": True, "글": text}
    except Exception as ex:  # noqa: BLE001
        return {"ok": False, "오류": f"로컬 받아쓰기 서버에 연결하지 못했어요({type(ex).__name__})."}


async def 말하기(cfg_voice: dict | None, text: str, *, lang: str = "ko", speed=None) -> tuple[bytes | None, str, str]:
    """사용자가 설정한 로컬 OpenAI 호환 TTS 서버로 글을 음성으로 바꾼다 → (오디오 바이트, mime, 오류)."""
    v = 정리(cfg_voice)
    body_text = str(text or "").strip()[:1200]
    if not body_text:
        return None, "", "읽을 글이 없어요."
    if v["방식"] != "로컬서버" or not v["tts_주소"]:
        return None, "", "브라우저"
    url = _끝주소(v["tts_주소"], "/audio/speech")
    key = _열쇠읽기().get("tts") or ""
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        sp = float(speed) if speed is not None else float(v["속도"])
        sp = max(0.5, min(2.0, sp))
    except (TypeError, ValueError):
        sp = float(v["속도"])
    payload = {
        "model": v["tts_모델"],
        "input": body_text,
        "voice": v["tts_목소리"],
        "speed": sp,
        "response_format": "mp3",
    }
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=httpx.Timeout(30.0, connect=4.0)) as cl:
            r = await cl.post(url, headers=headers, json=payload)
            r.raise_for_status()
            ctype = (r.headers.get("content-type") or "audio/mpeg").split(";")[0].strip()
            if not ctype.startswith("audio/"):
                ctype = "audio/mpeg"
            return r.content, ctype, ""
    except Exception as ex:  # noqa: BLE001
        return None, "", f"로컬 목소리 서버에 연결하지 못했어요({type(ex).__name__})."
