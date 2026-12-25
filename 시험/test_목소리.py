"""목소리 대화(목소리.py · 화면/voice.js) 단위 시험 — 로컬 가짜 STT/TTS 서버로만, 바깥 접속 0."""
import asyncio
import atexit
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="gureum_voice_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["GUREUM_DATA"] = _TMP

import 목소리  # noqa: E402


class _FakeVoiceHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n)
        if self.path.endswith("/audio/transcriptions"):
            out = json.dumps({"text": f"테스트 받아쓰기 {len(body)}바이트"}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
            return
        if self.path.endswith("/audio/speech"):
            data = json.loads(body.decode("utf-8"))
            fake_mp3 = b"ID3-FAKE-AUDIO-" + str(data.get("input") or "").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(fake_mp3)))
            self.end_headers()
            self.wfile.write(fake_mp3)
            return
        self.send_response(404)
        self.end_headers()


def test_defaults_and_validation():
    st = 목소리.상태(None)
    assert st["방식"] == "브라우저" and st["속도"] == 1.0 and st["stt_주소"] == "" and st["tts_주소"] == ""
    assert st["stt_있음"] is False and st["tts_있음"] is False
    # 대표 PC 가 아니면 서버 주소·방식 변경 차단
    _, err = 목소리.바꾸기(None, {"방식": "로컬서버"}, 대표PC=False)
    assert "대표 PC" in err
    # 속도와 글답도읽기는 붙은 기기에서도 변경 가능
    v, err = 목소리.바꾸기(None, {"속도": 1.2, "글답도읽기": True}, 대표PC=False)
    assert err == "" and v["속도"] == 1.2 and v["글답도읽기"] is True
    # 주소 안 아이디·비번 금지
    _, err = 목소리.바꾸기(None, {"stt_주소": "http://" + "user" + ":" + "pass" + "@127.0.0.1:8000"}, 대표PC=True)
    assert err != ""
    # 브라우저 모드에서 서버 TTS 호출 시 '브라우저' 안내 반환
    audio, _mime, err = asyncio.run(목소리.말하기(None, "안녕하세요"))
    assert audio is None and err == "브라우저"


def test_local_stt_and_tts_roundtrip():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _FakeVoiceHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        cfg, err = 목소리.바꾸기(None, {
            "방식": "로컬서버",
            "stt_주소": f"http://127.0.0.1:{port}",
            "tts_주소": f"http://127.0.0.1:{port}/v1",
            "속도": 1.2,
        }, 대표PC=True)
        assert err == "" and cfg["stt_주소"] == f"http://127.0.0.1:{port}"
        r = asyncio.run(목소리.받아쓰기(cfg, b"FAKE-WEBM-BYTES-1234", lang="ko"))
        assert r["ok"] and "테스트 받아쓰기" in r["글"], r
        audio, mime, err = asyncio.run(목소리.말하기(cfg, "안녕 구름", lang="ko", speed=1.2))
        assert err == "" and mime == "audio/mpeg" and audio.startswith(b"ID3-FAKE-AUDIO-"), (err, mime)
    finally:
        srv.shutdown()
        srv.server_close()


def test_voice_frontend_present():
    js = open(os.path.join(ROOT, "화면", "voice.js"), encoding="utf-8").read()
    for tok in ("SpeechRecognition", "speechSynthesis", "/api/voice/state", "/api/voice/stt", "/api/voice/speak", "ko-KR", "en-US", "zh-CN", "ja-JP"):
        assert tok in js, tok


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fails = 0
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            try:
                v()
                print("통과", k)
            except Exception as ex:  # noqa: BLE001
                fails += 1
                print("실패", k, type(ex).__name__, str(ex)[:500])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
