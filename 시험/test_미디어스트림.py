#!/usr/bin/env python3
"""미디어스트림·범용 파일 첨부 단위 시험 — HTTP 206 Range 스트리밍·다운로드·보안 차단·첨부파일 수용 확인."""
import os
import sys
import tempfile
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi import FastAPI
from fastapi.testclient import TestClient

import 미디어스트림
import 첨부파일


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="gureum_media_test_") as tmp:
        allowed = os.path.join(tmp, "allowed")
        outside = os.path.join(tmp, "outside")
        os.makedirs(allowed, exist_ok=True)
        os.makedirs(outside, exist_ok=True)

        # 1. 가짜 MP3 / MP4 / ZIP / 비밀파일 / 실행파일 생성
        mp3_bytes = b"ID3\x03\x00\x00\x00\x00\x00\x00" + bytes(range(256)) * 8
        mp3_path = os.path.join(allowed, "밤노래.mp3")
        with open(mp3_path, "wb") as f:
            f.write(mp3_bytes)

        mp4_path = os.path.join(allowed, "데모.mp4")
        with open(mp4_path, "wb") as f:
            f.write(b"\x00\x00\x00\x18ftypmp42" + b"V" * 1024)

        env_path = os.path.join(allowed, ".env")
        with open(env_path, "wb") as f:
            f.write(b"API_KEY=dummy-not-a-real-secret\n")

        exe_path = os.path.join(allowed, "bad.exe")
        with open(exe_path, "wb") as f:
            f.write(b"MZ" + b"0" * 64)

        cfg_path = os.path.join(allowed, "설정.json")
        with open(cfg_path, "wb") as f:
            f.write(b"{}")

        out_mp3 = os.path.join(outside, "밖노래.mp3")
        with open(out_mp3, "wb") as f:
            f.write(mp3_bytes)

        store = 미디어스트림.미디어보관(roots=[allowed], log=lambda *a: None)
        app = FastAPI()
        미디어스트림.mount(app, store, log=lambda *a: None)
        cli = TestClient(app)

        # 2. 보안 차단 검증
        for bad_p, label in ((env_path, ".env"), (exe_path, ".exe"), (cfg_path, "설정.json"), (out_mp3, "허용폴더밖")):
            card, why = store.등록(bad_p)
            assert card is None and why, f"{label} 차단이 풀림: {card} / {why}"

        # 3. 정상 등록 및 경로 미노출 검증
        card, why = store.등록(mp3_path, 제목="테스트 노래")
        assert card and not why, f"MP3 등록 실패: {why}"
        assert card["종류"] == "음원" and card["mime"] == "audio/mpeg", card
        assert "경로" not in card and tmp not in str(card), f"내부 경로 노출: {card}"

        # 4. 전체 GET + HEAD + HTTP 206 Partial Content (앞·중간·끝) + 416 + 다운로드 검증
        r_full = cli.get(card["스트림"])
        assert r_full.status_code == 200 and r_full.content == mp3_bytes
        assert r_full.headers.get("accept-ranges") == "bytes"
        assert r_full.headers.get("content-type", "").startswith("audio/mpeg")

        r_head = cli.head(card["스트림"])
        assert r_head.status_code == 200 and int(r_head.headers["content-length"]) == len(mp3_bytes)

        r_p1 = cli.get(card["스트림"], headers={"Range": "bytes=0-99"})
        assert r_p1.status_code == 206 and len(r_p1.content) == 100 and r_p1.content == mp3_bytes[:100]
        assert r_p1.headers.get("content-range") == f"bytes 0-99/{len(mp3_bytes)}"

        r_p2 = cli.get(card["스트림"], headers={"Range": "bytes=100-299"})
        assert r_p2.status_code == 206 and r_p2.content == mp3_bytes[100:300]

        r_suf = cli.get(card["스트림"], headers={"Range": "bytes=-50"})
        assert r_suf.status_code == 206 and r_suf.content == mp3_bytes[-50:]

        r_bad = cli.get(card["스트림"], headers={"Range": f"bytes={len(mp3_bytes) + 10}-"})
        assert r_bad.status_code == 416

        r_dl = cli.get(card["받기"])
        assert r_dl.status_code == 200 and "attachment;" in r_dl.headers.get("content-disposition", "")

        r_404 = cli.get("/api/media/m0000000000000000")
        assert r_404.status_code == 404

        r_list = cli.get("/api/media/list")
        assert r_list.status_code == 200 and len(r_list.json().get("목록") or []) == 1

        # 5. 첨부파일 범용 확장(음원·영상·ZIP 허용, 실행파일 차단) 검증
        kind_mp3, _ = 첨부파일.종류찾기("song.mp3", mp3_bytes[:16])
        kind_mp4, _ = 첨부파일.종류찾기("clip.mp4", b"\x00\x00\x00\x18ftypmp42")
        kind_zip, _ = 첨부파일.종류찾기("bundle.zip", b"PK\x03\x04")
        kind_glb, _ = 첨부파일.종류찾기("fig.glb", b"glTF")
        kind_exe, _ = 첨부파일.종류찾기("run.exe", b"MZ0000")
        assert kind_mp3 == "음원" and kind_mp4 == "영상" and kind_zip == "압축" and kind_glb == "3D"
        assert kind_exe is None, f"실행파일 차단 실패: {kind_exe}"

        # ZIP 내용 목록 추출 검증
        zbuf_path = os.path.join(allowed, "pack.zip")
        with zipfile.ZipFile(zbuf_path, "w") as zf:
            zf.writestr("hello.txt", "hi")
            zf.writestr("music/song.mp3", b"ID3abc")
        with open(zbuf_path, "rb") as f:
            zraw = f.read()
        ztxt = 첨부파일._압축목록(zraw)
        assert "hello.txt" in ztxt and "music/song.mp3" in ztxt, ztxt

    print("통과 — 미디어스트림 HTTP 206 · 다운로드 · 보안 차단 · 범용 첨부파일 전부 정상")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
