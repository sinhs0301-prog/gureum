"""macOS 지원 단위 시험 — 키체인+AES-256-GCM 잠금 · Application Support 경로 · Apple Silicon 통합메모리 · 크롬 파이프 · .app 번들 생성."""
import atexit
import os
import plistlib
import secrets
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "macos"))

import 보호저장  # noqa: E402
import 사양  # noqa: E402
import 자리  # noqa: E402
import 크롬통로  # noqa: E402
import make_mac_app  # noqa: E402


def test_mac_keychain_aesgcm():
    key = secrets.token_bytes(32)
    other = secrets.token_bytes(32)
    plain = b'{"sample": "hello-gureum-macos"}'
    enc = 보호저장._mac_crypt(plain, True, key_fn=lambda _c: key)
    assert enc is not None and enc.startswith(보호저장._MAC_MAGIC) and plain not in enc
    dec = 보호저장._mac_crypt(enc, False, key_fn=lambda _c: key)
    assert dec == plain
    # 다른 키 또는 변조된 데이터는 절대 풀리지 않는다
    assert 보호저장._mac_crypt(enc, False, key_fn=lambda _c: other) is None
    tampered = enc[:-1] + bytes([enc[-1] ^ 0xFF])
    assert 보호저장._mac_crypt(tampered, False, key_fn=lambda _c: key) is None
    # 키체인 접근 불가 시 None 반환(평문 저장 금지)
    assert 보호저장._mac_crypt(plain, True, key_fn=lambda _c: None) is None


def test_mac_paths_and_apple_silicon():
    p = 자리.기본경로("darwin").replace("\\", "/")
    assert p.endswith("Library/Application Support/Gureum"), p
    cards = 사양._맥그래픽("Apple M3 Pro", 36 * 1024 * 1024 * 1024)
    assert len(cards) == 1 and "Apple M3 Pro" in cards[0]["이름"] and cards[0]["전체_MiB"] == int(36 * 1024 * 0.75)
    j = 사양.판정(cards)
    assert j["판정"] == "넉넉"
    # macOS 크롬 파이프 명령: 여는 포트 0개 + fd 3/4 파이프 연결
    cmd = 크롬통로.유닉스_명령("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/tmp/gprof")
    joined = " ".join(cmd)
    assert "--remote-debugging-pipe" in joined and "--remote-debugging-port" not in joined and "3<&0 4>&1" in joined


def test_mac_launcher_and_app_bundle():
    cmd_path = os.path.join(ROOT, "켜기_mac.command")
    raw = open(cmd_path, "rb").read()
    assert b"\r\n" not in raw and raw.startswith(b"#!/bin/bash\n"), "켜기_mac.command must use LF line endings"
    assert "구름_본체.py --열기" in raw.decode("utf-8")
    assert os.path.isfile(os.path.join(ROOT, "macos", "README.md"))

    tmp = tempfile.mkdtemp(prefix="gureum_macapp_")
    atexit.register(shutil.rmtree, tmp, True)
    app = make_mac_app.build_app(tmp)
    plist_path = os.path.join(app, "Contents", "Info.plist")
    exe_path = os.path.join(app, "Contents", "MacOS", "Gureum")
    assert os.path.isfile(plist_path) and os.path.isfile(exe_path)
    info = plistlib.load(open(plist_path, "rb"))
    assert info["CFBundleName"] == "Gureum" and info["CFBundleExecutable"] == "Gureum"
    assert "NSMicrophoneUsageDescription" in info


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
