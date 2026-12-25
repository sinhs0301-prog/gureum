import ctypes
import json
import os
import secrets
import subprocess
import sys

EXT = ".보호"
_ENTROPY = b"gureum-secret-file-v1"
_FLAGS = 0x1
_MAGIC = b"GRM1"
_MAC_MAGIC = b"GRMM"
_MAC_SERVICE = "kr.gureum.local.masterkey"


def _mac_keychain_key(create: bool) -> bytes | None:
    """macOS 키체인에서 이 계정의 32바이트 AES 마스터 키를 읽거나(처음이면 생성) 돌려준다."""
    if sys.platform != "darwin":
        return None
    acct = os.environ.get("USER") or "gureum"
    try:
        r = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", _MAC_SERVICE, "-a", acct, "-w"],
            capture_output=True, text=True, timeout=5,
        )
        if r.returncode == 0 and r.stdout.strip():
            raw = bytes.fromhex(r.stdout.strip())
            if len(raw) == 32:
                return raw
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not create:
        return None
    key = secrets.token_bytes(32)
    try:
        r = subprocess.run(
            ["/usr/bin/security", "add-generic-password", "-U", "-s", _MAC_SERVICE, "-a", acct, "-w", key.hex()],
            capture_output=True, text=True, timeout=5,
        )
        return key if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _mac_crypt(data: bytes, lock: bool, key_fn=None):
    """macOS 키체인 마스터 키 + AES-256-GCM 으로 잠그기/풀기."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        return None
    getter = key_fn or _mac_keychain_key
    key = getter(lock)
    if not key or len(key) != 32:
        return None
    aes = AESGCM(key)
    try:
        if lock:
            nonce = secrets.token_bytes(12)
            return _MAC_MAGIC + nonce + aes.encrypt(nonce, data, _ENTROPY)
        if not data.startswith(_MAC_MAGIC) or len(data) < len(_MAC_MAGIC) + 28:
            return None
        rest = data[len(_MAC_MAGIC):]
        return aes.decrypt(rest[:12], rest[12:], _ENTROPY)
    except Exception:
        return None


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(b):
    buf = ctypes.create_string_buffer(b, len(b))
    return _BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _dpapi(data: bytes, lock: bool):
    if sys.platform == "darwin":
        return _mac_crypt(data, lock)
    if os.name != "nt":
        return None
    try:
        crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
        i, _k1 = _blob(data)
        e, _k2 = _blob(_ENTROPY)
        o = _BLOB()
        fn = crypt32.CryptProtectData if lock else crypt32.CryptUnprotectData
        if not fn(ctypes.byref(i), None, ctypes.byref(e), None, None, _FLAGS, ctypes.byref(o)):
            return None
        try:
            return ctypes.string_at(o.pbData, o.cbData)
        finally:
            kernel32.LocalFree(o.pbData)
    except Exception:
        return None


def 잠근경로(path):
    return path + EXT


def 있음(path) -> bool:
    return os.path.isfile(잠근경로(path)) or os.path.isfile(path)


def 잠김(path) -> bool:
    return os.path.isfile(잠근경로(path))


def 읽기(path):
    """dict(또는 JSON 값). 파일이 없으면 FileNotFoundError, 못 풀거나 깨졌으면 ValueError — 예전 json.load(open()) 과 같은 예외 모양."""
    sp = 잠근경로(path)
    if os.path.isfile(sp):
        raw = open(sp, "rb").read()
        plain = _dpapi(raw[len(_MAGIC):], False) if raw.startswith(_MAGIC) else None
        if plain is not None:
            return json.loads(plain.decode("utf-8"))
        if os.path.isfile(path):
            return json.load(open(path, encoding="utf-8"))
        raise ValueError("보호 파일을 풀 수 없어요(이 PC에서 잠근 파일이 아님)")
    return json.load(open(path, encoding="utf-8"))


def 쓰기(path, obj) -> str:
    """잠가서 path.보호 에 쓰고 평문 path 는 지움. 잠그기가 안 되면 쓰지 않음. → '보호' 또는 '실패'"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8")
    enc = _dpapi(data, True)
    if enc is None:
        return "실패"
    sp = 잠근경로(path)
    tmp = sp + ".tmp"
    with open(tmp, "wb") as f:
        f.write(_MAGIC + enc)
    os.replace(tmp, sp)
    try:
        os.remove(path)
    except OSError:
        pass
    return "보호"


def 잠그기(path) -> str:
    """평문 path → path.보호(그리고 평문 지움). 이미 잠겼거나 파일이 없으면 그대로."""
    if not os.path.isfile(path):
        return "보호됨" if 잠김(path) else "없음"
    obj = json.load(open(path, encoding="utf-8"))
    r = 쓰기(path, obj)
    if r == "보호" and 읽기(path) != obj:
        풀기(path)
        return "확인 실패(평문 유지)"
    return r


def 풀기(path) -> str:
    """path.보호 → 평문 path(되돌리기). .보호는 지움."""
    if not 잠김(path):
        return "평문" if os.path.isfile(path) else "없음"
    obj = 읽기(path)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    os.remove(잠근경로(path))
    return "평문으로 되돌림"


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("잠그기", "풀기", "상태"):
        print("사용: 보호저장.py 잠그기|풀기|상태 <파일> ...")
        raise SystemExit(2)
    fn = {"잠그기": 잠그기, "풀기": 풀기, "상태": lambda p: ("보호" if 잠김(p) else "평문" if os.path.isfile(p) else "없음")}[sys.argv[1]]
    for p in sys.argv[2:]:
        print(os.path.basename(p), "→", fn(p))
