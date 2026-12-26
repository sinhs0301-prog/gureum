"""미디어스트림 — 구름 공개판 범용 파일 전달 및 오디오·비디오 HTTP Range(206) 스트리밍.
  · 허용된 사용자 폴더(구름 자료 폴더 및 홈의 Music·Videos·Downloads·Documents·Desktop) 안의 안전한 파일만 등록한다.
  · 비밀 파일(.env·.key·.pem·.잠금·.보호·설정.json·기기.json·메일계정 등)과 실행 파일(.exe·.bat·.ps1 등)은 무조건 차단한다.
  · 클라이언트에 PC 내부 절대 경로를 노출하지 않고 짧은 무작위 id(/api/media/{id})만 제공한다.
  · RFC 9110 단일 바이트 범위(Range: bytes=start-end / start- / -suffix)를 206 Partial Content 청크 스트리밍으로 응답한다."""
import mimetypes
import os
import re
import secrets
import time
import urllib.parse

import 자리

기본_최대크기 = 200 * 1024 * 1024       # 200MB
청크_크기 = 64 * 1024                   # 64KB 스트리밍 청크
보관_초 = 7 * 86400                     # 7일

차단_확장자 = frozenset({
    ".exe", ".msi", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe",
    ".js", ".jse", ".wsf", ".wsh", ".scr", ".com", ".pif", ".dll",
    ".sys", ".drv", ".cpl", ".reg", ".lnk", ".sh", ".command", ".app",
})
비밀_확장자 = frozenset({".env", ".key", ".pem", ".p12", ".pfx", ".jks", ".잠금", ".보호"})
비밀_이름조각 = ("secret", "credential", "token", "passwd", "password", "private", "id_rsa", "id_ed25519", "비밀", "열쇠", "인증서")
비밀_파일명 = frozenset({"설정.json", "기기.json", "메일계정.json", "메일허락.json", "연결.json"})

종류_표 = {
    "음원": frozenset({".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac"}),
    "영상": frozenset({".mp4", ".webm", ".mov", ".m4v"}),
    "사진": frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic", ".heif"}),
    "압축": frozenset({".zip", ".tar", ".gz", ".tgz", ".7z", ".rar"}),
    "문서": frozenset({".pdf", ".docx", ".xlsx", ".xlsm", ".xls", ".pptx", ".hwp", ".hwpx", ".txt", ".md", ".csv", ".tsv", ".json", ".log"}),
    "3D": frozenset({".glb", ".gltf", ".stl", ".obj", ".3mf"}),
}
MIME_표 = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".flac": "audio/flac",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".m4v": "video/mp4",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
    ".zip": "application/zip",
    ".glb": "model/gltf-binary",
    ".stl": "model/stl",
}

_ID꼴 = re.compile(r"^m[0-9a-f]{16}$")
_범위꼴 = re.compile(r"^\s*bytes=(\d*)-(\d*)\s*$", re.I)


def 크기표시(n: int) -> str:
    n = int(n or 0)
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.1f}MB"
    if n >= 1024:
        return f"{n / 1024:.0f}KB"
    return f"{n}B"


def 분류(filename: str) -> tuple[str, str]:
    ext = os.path.splitext(filename or "")[1].lower()
    for kind, exts in 종류_표.items():
        if ext in exts:
            mime = MIME_표.get(ext) or mimetypes.guess_type(filename)[0] or "application/octet-stream"
            return kind, mime
    mime = MIME_표.get(ext) or mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return "파일", mime


def 범위풀기(header: str, total: int):
    """RFC 9110 단일 바이트 범위 해석 → (start, end) 또는 잘못된 범위면 None."""
    if total <= 0:
        return None
    m = _범위꼴.match(str(header or ""))
    if not m:
        return None
    a, b = m.group(1), m.group(2)
    if not a and not b:
        return None
    if not a:
        # bytes=-N (끝에서 N바이트)
        suffix = int(b)
        if suffix <= 0:
            return None
        start = max(0, total - suffix)
        return start, total - 1
    start = int(a)
    if start >= total:
        return None
    end = total - 1 if not b else min(int(b), total - 1)
    if end < start:
        return None
    return start, end


def 기본허용폴더() -> list[str]:
    home = os.path.expanduser("~")
    cands = [
        자리.데이터(),
        os.path.join(home, "Music"),
        os.path.join(home, "Videos"),
        os.path.join(home, "Downloads"),
        os.path.join(home, "Documents"),
        os.path.join(home, "Desktop"),
    ]
    out = []
    for p in cands:
        if p:
            rp = os.path.realpath(p)
            if rp not in out:
                out.append(rp)
    return out


def _안전경로확인(path: str, roots: list[str], max_bytes: int) -> tuple[str, str]:
    if not path or not isinstance(path, str):
        return "", "파일 경로가 비어 있어요."
    raw = os.path.expanduser(path.strip().strip('"').strip("'"))
    rp = os.path.realpath(raw)
    if not os.path.isfile(rp):
        return "", "해당 파일을 찾을 수 없어요."
    # 허용된 폴더 안인지 확인
    ok_root = False
    for r in roots:
        try:
            if os.path.commonpath([rp, r]) == r:
                ok_root = True
                break
        except ValueError:
            continue
    if not ok_root:
        return "", "허용된 사용자 폴더 밖의 파일은 공유할 수 없어요."
    base = os.path.basename(rp)
    low = base.lower()
    ext = os.path.splitext(low)[1]
    if ext in 차단_확장자:
        return "", "실행 파일 형식은 보안을 위해 공유할 수 없어요."
    if ext in 비밀_확장자 or low in 비밀_파일명 or low.startswith(".env"):
        return "", "설정·열쇠·비밀 파일은 공유할 수 없어요."
    parts_low = [p.lower() for p in rp.replace("\\", "/").split("/")]
    for piece in 비밀_이름조각:
        if piece in low or any(piece == part for part in parts_low):
            return "", "비밀·인증 관련 파일은 공유할 수 없어요."
    sz = os.path.getsize(rp)
    if sz <= 0:
        return "", "빈 파일은 공유할 수 없어요."
    if sz > max_bytes:
        return "", f"파일이 너무 커요({크기표시(sz)}, 최대 {크기표시(max_bytes)})."
    return rp, ""


class 미디어보관:
    """안전 검증을 통과한 로컬 파일을 짧은 id로 등록해 스트리밍·다운로드를 중계한다."""

    def __init__(self, roots=None, max_bytes: int = 기본_최대크기, ttl_secs: int = 보관_초, log=print):
        self.roots = [os.path.realpath(r) for r in (roots if roots is not None else 기본허용폴더())]
        self.max_bytes = int(max_bytes)
        self.ttl_secs = int(ttl_secs)
        self.log = log
        self._items: dict[str, dict] = {}
        self._by_path: dict[str, str] = {}

    def _정리(self):
        now = time.time()
        dead = [k for k, v in self._items.items() if now - v["등록시각"] > self.ttl_secs or not os.path.isfile(v["경로"])]
        for k in dead:
            old = self._items.pop(k, None)
            if old and self._by_path.get(old["경로"]) == k:
                self._by_path.pop(old["경로"], None)

    def 등록(self, path: str, 제목: str = "") -> tuple[dict | None, str]:
        self._정리()
        rp, why = _안전경로확인(path, self.roots, self.max_bytes)
        if not rp:
            return None, why
        sz = os.path.getsize(rp)
        name = os.path.basename(rp)
        kind, mime = 분류(name)
        label = (str(제목 or "").strip()[:100]) or name
        existing = self._by_path.get(rp)
        if existing and existing in self._items:
            rec = self._items[existing]
            rec["크기"] = sz
            rec["등록시각"] = time.time()
            if 제목:
                rec["제목"] = label
            return self.카드(rec), ""
        item_id = "m" + secrets.token_hex(8)
        rec = {
            "id": item_id,
            "경로": rp,
            "이름": name,
            "제목": label,
            "종류": kind,
            "mime": mime,
            "크기": sz,
            "등록시각": time.time(),
        }
        self._items[item_id] = rec
        self._by_path[rp] = item_id
        # 상한 200개 유지
        if len(self._items) > 200:
            oldest = sorted(self._items.values(), key=lambda x: x["등록시각"])[:-200]
            for o in oldest:
                self._items.pop(o["id"], None)
                if self._by_path.get(o["경로"]) == o["id"]:
                    self._by_path.pop(o["경로"], None)
        return self.카드(rec), ""

    def 찾기(self, item_id: str) -> dict | None:
        self._정리()
        if not _ID꼴.match(str(item_id or "")):
            return None
        rec = self._items.get(item_id)
        if not rec or not os.path.isfile(rec["경로"]):
            return None
        return rec

    def 카드(self, rec: dict) -> dict:
        iid = rec["id"]
        return {
            "id": iid,
            "이름": rec["이름"],
            "제목": rec["제목"],
            "종류": rec["종류"],
            "mime": rec["mime"],
            "크기": rec["크기"],
            "크기글": 크기표시(rec["크기"]),
            "스트림": f"/api/media/{iid}",
            "받기": f"/api/media/{iid}?download=1",
        }

    def 목록(self, 개수: int = 20) -> list[dict]:
        self._정리()
        xs = sorted(self._items.values(), key=lambda x: x["등록시각"], reverse=True)[: max(1, min(int(개수 or 20), 50))]
        return [self.카드(r) for r in xs]


async def _파일청크(path: str, start: int, length: int):
    rem = length
    with open(path, "rb") as f:
        f.seek(start)
        while rem > 0:
            chunk = f.read(min(청크_크기, rem))
            if not chunk:
                break
            rem -= len(chunk)
            yield chunk


def mount(app, store: 미디어보관, log=print):
    from fastapi import Request
    from fastapi.responses import JSONResponse, Response, StreamingResponse

    @app.get("/api/media/list")
    async def api_media_list(limit: int = 20):
        return {"ok": True, "목록": store.목록(limit)}

    @app.api_route("/api/media/{item_id}", methods=["GET", "HEAD"])
    async def api_media_stream(item_id: str, request: Request, download: int = 0):
        rec = store.찾기(item_id)
        if not rec:
            return JSONResponse({"ok": False, "오류": "그 파일은 없거나 보관 기간이 지났어요."}, status_code=404)
        path = rec["경로"]
        total = os.path.getsize(path)
        mime = rec["mime"]
        headers = {
            "Accept-Ranges": "bytes",
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        }
        if download:
            enc_name = urllib.parse.quote(rec["이름"])
            headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{enc_name}"
        range_hdr = request.headers.get("range")
        if range_hdr:
            parsed = 범위풀기(range_hdr, total)
            if parsed is None:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{total}", "Accept-Ranges": "bytes"},
                )
            start, end = parsed
            length = end - start + 1
            headers["Content-Range"] = f"bytes {start}-{end}/{total}"
            headers["Content-Length"] = str(length)
            if request.method == "HEAD":
                return Response(status_code=206, media_type=mime, headers=headers)
            return StreamingResponse(_파일청크(path, start, length), status_code=206, media_type=mime, headers=headers)

        headers["Content-Length"] = str(total)
        if request.method == "HEAD":
            return Response(status_code=200, media_type=mime, headers=headers)
        return StreamingResponse(_파일청크(path, 0, total), status_code=200, media_type=mime, headers=headers)

    log("미디어 스트리밍 길 붙임: /api/media/{id} (HTTP 206 Range)")
