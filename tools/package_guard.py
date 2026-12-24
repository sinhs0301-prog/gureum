#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""꾸러미 막이(package_guard) — 공개 꾸러미에 개인 것·숨김 연동·비공개 코드가 섞이지 않게 막는 검사 7가지.

표준 라이브러리만. tools/release_check.py 가 불러 씀(check·scan·artifact 에 규칙으로 붙고 history·cleaninstall 명령).
설치 파일·업데이트 꾸러미를 만드는 도구(make_setup_zip·make_update)는 safe_pick 으로 담을 파일을 한 번 더 거름.

  1 연동 이름표 검사   app/connectors/<id>/ 마다 규격(app/core/connector_spec.py) 통과 · 숨김 연동은 기본 꾸러미에 금지
  2 에이전트 SDK 검사  클로드 Agent SDK(개인 하네스 전용)를 부르는 글이 하나라도 있으면 실패
  3 개인 자료 검사     프로필·비밀값·통화녹음·연동설치·개인확장·비공개 저장소 폴더 이름이 경로에 있으면 실패
  4 비밀 꼴 검사       윈도우 DPAPI 로 잠근 비밀값 머리(원본 바이트·base64) · 활성화 코드 서명 열쇠 꼴
  5 씨앗 글 검사       비공개 폴더마다 심은 씨앗 글(저장소 밖 <자료>/씨앗글_비공개.json)이 섞이면 실패
  6 경로 막이         담을 파일이 저장소 밖·비공개 폴더·바로가기 연결이면 거절(safe_pick) + 담는 도구가 막이를 쓰는지 확인
  7 깨끗한 설치 시험   허용 목록 파일만 빈 폴더에 풀고, 빈 사용자 설정으로 본체 연동 관리자를 띄워 켜진 연동 0 · 숨김 0 확인
  + 기록 검사(history) 아직 안 올린 커밋(origin/main..HEAD)에 숨김 경로·씨앗 글이 있으면 실패(올리기 전 합치기 필요)
"""
from __future__ import annotations

import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

SEED_SCHEMA = "gureum-seed/1"
SEED_ENV = "KIMBISEO_SEED_WORDS"
DEFAULT_SEED_PARTS = ("..", "자료", "씨앗글_비공개.json")

# 3 · 6 — 공개 꾸러미 경로에 있으면 안 되는 폴더 이름(소문자로 비교)
PRIVATE_DIR_NAMES = {
    "secrets", "vault", "profile", "profiles", "통화녹음", "recordings", "연동설치", "개인확장",
    "개인확장_비공개", "카톡연동_비공개", "private_connectors", "memory_db",
    "비밀", "대화", "기억", "기록", "조사표", "검증결과", "만들기도구",      # 새 밑바탕(0.2.0~): 사용자 자료 폴더·저장소 밖 작업 폴더 이름
}
# 공개 저장소에서 뺀(숨김·비공개) 경로 — 꾸러미·아직 안 올린 기록 어디에도 있으면 안 됨
HIDDEN_PATHS = (
    "app/kakao/", "app/tools/kakao/", "app/ui/kakao.js", "android/kakaohelper/",
    "tools/build_kakaohelper.py", "tests/unit/test_kakao.py", "app/connectors/kakao/",
    "카톡", "카카오", "클로드", "구독다리", "구름하네스다리", "구글_클라이언트.json",      # 새 밑바탕: 넣지 않는 것의 파일 이름 머리
)
# 저장소에는 있지만 설치 파일·업데이트 꾸러미에는 안 넣는 파일 — 클로드 구독 연결(공개판에서 안 씀, app/core/sub_brain.py)
NOT_SHIPPED = ("app/core/cli_mcp.py",)
# 담는 도구가 safe_pick 을 써야 하는 파일
PACKERS = ("tools/make_setup_zip.py", "tools/make_update.py")


# ---------------------------------------------------------------- 2 · 4 규칙(글 꼴)
def _sdk_regex():
    # 이 꼴 자체(소스 글)는 자기에게 안 걸림 — [_-] 자리에 '[' 가 오므로
    return re.compile(r"(?i)claude[_-](?:agent|code)[_-]sdk|@anthropic-ai/claude-(?:agent|code)")


DPAPI_HEAD = bytes.fromhex("01000000" "d08c9ddf" "0115d111" "8c7a00c0" "4fc297eb")   # 나눠 적음(긴 16진수 검사에 안 걸리게)


def _dpapi_b64_regex():
    """DPAPI 머리 바이트를 base64 로 바꾼 글 — 앞 자리(0·1·2 바이트 밀림) 셋 다."""
    pats = []
    for pad in range(3):
        b = base64.b64encode(b"\x00" * pad + DPAPI_HEAD).decode("ascii")
        start = 0 if pad == 0 else 4             # 덧붙인 0 바이트가 든 첫 묶음(4글자)은 건너뜀
        pats.append(re.escape(b[start:start + 20]))
    return re.compile("|".join(pats))


def _sigkey_regex():
    # 활성화 코드 서명 열쇠(ed25519 개인 열쇠)를 글로 둔 꼴 — 발급 도구는 개인 확장에만
    return re.compile(r"-----BEGIN (?:OPENSSH |ED25519 )?PRIVATE KEY-----|\"(?:서명_개인열쇠|signing_private_key)\"\s*:")


def guard_rules():
    """(rid, category, severity, label, regex) — release_check 의 Rule 로 바꿔 모든 글·이진·압축 속에 씀."""
    return [
        ("guard.agent_sdk", "guard", "error", "클로드 Agent SDK 사용(공개판 금지 — 개인 하네스 전용)", _sdk_regex()),
        ("guard.dpapi_b64", "guard", "error", "DPAPI 로 잠근 비밀값(base64) — 이 PC 비밀값 저장소에서 나온 것", _dpapi_b64_regex()),
        ("guard.sign_key", "guard", "error", "서명 개인 열쇠 꼴(활성화 코드 발급 열쇠는 개인 확장에만)", _sigkey_regex()),
    ]


def dpapi_raw_in(data: bytes) -> bool:
    return DPAPI_HEAD in data


# ---------------------------------------------------------------- 5 씨앗 글
def resolve_seed_path(root: Path | None, given: str | None = None) -> Path | None:
    if given:
        return Path(given)
    if os.environ.get(SEED_ENV):
        return Path(os.environ[SEED_ENV])
    return root.joinpath(*DEFAULT_SEED_PARTS) if root is not None else None


def load_seeds(root: Path | None, given: str | None = None):
    """→ (씨앗 글 목록, 알림 목록[(severity, code, message)])."""
    p = resolve_seed_path(root, given)
    notes = []
    if p is None or not p.is_file():
        return [], [("warn", "seed.missing", "씨앗 글 목록이 없어 씨앗 글 검사를 건너뜀" + (f" (찾은 곳: {p})" if p else ""))]
    if root is not None:
        try:
            p.resolve().relative_to(root.resolve())
            notes.append(("error", "seed.inside_repo", "씨앗 글 목록이 저장소 안에 있음 — 저장소 밖으로 옮기세요"))
        except ValueError:
            pass
    try:
        d = json.loads(p.read_bytes().decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return [], notes + [("error", "seed.invalid", f"씨앗 글 목록을 읽지 못함: {type(e).__name__}")]
    if d.get("schema") != SEED_SCHEMA or not isinstance(d.get("씨앗"), dict):
        return [], notes + [("error", "seed.invalid", f"씨앗 글 목록 schema 가 {SEED_SCHEMA} 가 아님")]
    seeds = [str(v) for v in d["씨앗"].values() if isinstance(v, str) and len(v) >= 12]
    if len(seeds) != len(d["씨앗"]):
        notes.append(("error", "seed.invalid", "씨앗 글은 12자 이상 글이어야 함"))
    return seeds, notes


def seed_rules(seeds):
    return [(f"guard.seed{i + 1}", "guard", "error", "비공개 폴더의 씨앗 글(비공개 것이 섞임)", re.compile(re.escape(s)))
            for i, s in enumerate(seeds)]


# ---------------------------------------------------------------- 3 · 6 경로
def path_problems(rel: str):
    """공개 꾸러미 경로 하나 → 문제 목록(개인 자료 폴더·숨김 경로)."""
    out = []
    parts = PurePosixPath(rel).parts
    for d in parts[:-1]:
        if d.lower() in PRIVATE_DIR_NAMES:
            out.append(("guard.private_dir", f"개인 자료 폴더 '{d}' 안의 파일"))
            break
    for h in HIDDEN_PATHS:
        if rel == h.rstrip("/") or rel.startswith(h):
            out.append(("guard.hidden_path", "공개판에서 뺀 숨김·비공개 경로"))
            break
    return out


def private_roots(extra=()):
    """이 PC 의 개인 폴더들(있으면) — 사용자 자료·비밀값·개인 확장. 꾸러미에 담을 파일이 이 안이면 거절."""
    out = []
    ad = os.environ.get("APPDATA")
    la = os.environ.get("LOCALAPPDATA")
    for base in (ad, la):
        if base:
            out.append(os.path.join(base, "KimBiseo"))
    out += [p for p in os.environ.get("KIMBISEO_PRIVATE_CONNECTORS", "").split(";") if p.strip()]
    out += list(extra)
    return [os.path.normcase(os.path.realpath(p)) for p in out if p]


def _inside(path: str, folder: str) -> bool:
    try:
        return os.path.commonpath([path, folder]) == folder
    except ValueError:
        return False


def safe_pick(root, pick, extra_private=()):
    """[(꾸러미 안 경로, 실제 파일)] → 같은 목록. 하나라도 어긋나면 SystemExit(멈춤 — 꾸러미를 만들지 않음).
    어긋남: 실제 파일이 저장소 밖 · 바로가기 연결 · 개인 폴더 안 · 꾸러미 경로가 개인 자료/숨김 경로."""
    r = os.path.normcase(os.path.realpath(root))
    privs = private_roots(extra_private)
    for rel, full in pick:
        rp = os.path.normcase(os.path.realpath(full))
        if os.path.islink(full) or rp != os.path.normcase(os.path.abspath(full)):
            raise SystemExit(f"멈춤(경로 막이): 바로가기 연결 — {rel}")
        if not _inside(rp, r):
            raise SystemExit(f"멈춤(경로 막이): 저장소 밖 파일 — {rel}")
        if any(_inside(rp, p) for p in privs):
            raise SystemExit(f"멈춤(경로 막이): 개인 폴더 안 파일 — {rel}")
        if "\\" in rel or rel.startswith("/") or ".." in PurePosixPath(rel).parts:
            raise SystemExit(f"멈춤(경로 막이): 이상한 꾸러미 경로 — {rel}")
        probs = path_problems(rel)
        if probs:
            raise SystemExit(f"멈춤(경로 막이): {probs[0][1]} — {rel}")
        with open(full, "rb") as f:
            head = f.read(1 << 20)
        if dpapi_raw_in(head):
            raise SystemExit(f"멈춤(경로 막이): 잠근 비밀값이 든 파일 — {rel}")
    return pick


def packer_problems(root: Path):
    out = []
    for rel in PACKERS:
        p = root / rel
        if p.is_file() and "safe_pick" not in p.read_text("utf-8", "replace"):
            out.append(("guard.packer", rel, "꾸러미 만드는 도구가 경로 막이(safe_pick)를 쓰지 않음"))
    return out


# ---------------------------------------------------------------- 1 연동 이름표
def load_spec(root: Path):
    p = root / "app" / "core" / "connector_spec.py"
    spec = importlib.util.spec_from_file_location("gureum_connector_spec_check", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def connector_problems(root: Path):
    """app/connectors 의 연동마다 → [(rid, 파일, 내용)]."""
    base = root / "app" / "connectors"
    if not (root / "app").is_dir():
        return []          # 새 밑바탕(0.2.0~)은 연동 폴더 구조가 아직 없음 — 연동을 옮기는 단계에서 이 검사를 다시 켬
    if not base.is_dir():
        return [("guard.connectors_dir", "app/connectors", "연동 폴더가 없음")]
    try:
        spec = load_spec(root)
    except Exception as e:  # noqa: BLE001
        return [("guard.connector_spec", "app/core/connector_spec.py", f"연동 규격을 못 불러옴: {type(e).__name__}")]
    out = []
    for d in sorted(base.iterdir()):
        if not d.is_dir() or d.name.startswith(("_", ".")) or d.name == "__pycache__":
            continue
        man, _tools, errs = spec.load_dir(str(d))
        rel = f"app/connectors/{d.name}"
        for e in errs:
            out.append(("guard.connector", rel, e))
        if isinstance(man, dict) and man.get("숨김"):
            out.append(("guard.connector_hidden", rel, "숨김 연동은 공개 꾸러미에 넣을 수 없음(활성화 코드로만)"))
    # 견본(_template)도 규격은 지켜야 함(복사해 쓰는 틀)
    tpl = base / "_template"
    if tpl.is_dir():
        man, _t, errs = spec.load_dir(str(tpl))
        for e in errs:
            if "폴더 이름" not in e:
                out.append(("guard.connector_template", "app/connectors/_template", e))
    return out


# ---------------------------------------------------------------- 기록 검사
def _git(root: Path, *a):
    return subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, encoding="utf-8", errors="replace")


def history_problems(root: Path, base: str = "origin/main", seeds=()):
    """아직 안 올린 커밋 → [(rid, 커밋/경로, 내용)]. 원격 갈래가 없으면 HEAD 전체 기록."""
    out = []
    has = _git(root, "rev-parse", "--verify", "--quiet", base).returncode == 0
    rng = f"{base}..HEAD" if has else "HEAD"
    r = _git(root, "log", "--format=@@%h", "--name-only", rng)
    if r.returncode != 0:
        return [("history.git", rng, "git 기록을 읽지 못함")]
    cur = None
    seen = set()
    for line in r.stdout.splitlines():
        if line.startswith("@@"):
            cur = line[2:]
            continue
        rel = line.strip()
        if not rel:
            continue
        for rid, msg in path_problems(rel):
            if rid == "guard.hidden_path" and (cur, rel) not in seen:
                seen.add((cur, rel))
                out.append(("history.hidden_path", f"{cur}:{rel}", "아직 안 올린 기록에 숨김·비공개 경로가 있음 — 올리기 전 기록 합치기 필요"))
    if seeds:
        p = _git(root, "log", "-p", "--format=@@%h", rng)
        text = p.stdout if p.returncode == 0 else ""
        for i, s in enumerate(seeds):
            if s in text:
                out.append(("history.seed", rng, f"아직 안 올린 기록에 씨앗 글 {i + 1} 이 있음"))
    return out


# ---------------------------------------------------------------- 7 깨끗한 설치 시험
CLEAN_PROBE = r'''
import json, os, sys
sys.path.insert(0, os.getcwd())
from app.core import config as C
from app.core import connectors as CN
cfg = C.load(None, warn=lambda m: None)
cfg["_settings_path"] = os.path.join(os.environ["APPDATA"], "KimBiseo", "settings.json")
m = CN.Manager(cfg, save=lambda ch: True)
rows = m.view("ko")
specs, handlers = m.tools()
from app.tools.registry import load_packs
pspecs, phand = load_packs(cfg)
print(json.dumps({
  "연동": [r["id"] for r in rows], "켜짐": [r["id"] for r in rows if r["켜짐"]],
  "숨김": [cid for cid, it in m.items.items() if it.man.get("숨김")],
  "문제": {r["id"]: r["문제"] for r in rows if r["문제"]},
  "연동도구": len(specs), "도구": sorted(phand),
  "카톡칸": "카톡" in cfg, "연동칸": "연동" in cfg,
  "찾는곳": [src for src, p in m.roots()],
}, ensure_ascii=False))
'''


def cleaninstall(root: Path, python: str, files):
    """허용 목록 파일만 빈 폴더에 풀고(사용자 설정·자료 = 빈 임시 폴더) 본체 연동 관리자를 띄움 → (문제 목록, 결과 dict)."""
    tmp = Path(tempfile.mkdtemp(prefix="gureum_clean_"))
    try:
        app = tmp / "app_root"
        for rel in files:
            src = root / rel
            dst = app / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        env = {k: v for k, v in os.environ.items() if not k.startswith("KIMBISEO_")}
        env["APPDATA"] = str(tmp / "appdata")
        env["LOCALAPPDATA"] = str(tmp / "localappdata")
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        r = subprocess.run([python, "-B", "-X", "utf8", "-c", CLEAN_PROBE], cwd=str(app), env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
            return [("clean.run", "본체를 띄우지 못함: " + " / ".join(tail))], {}
        last = [ln for ln in r.stdout.splitlines() if ln.startswith("{")]
        res = json.loads(last[-1]) if last else {}
        probs = []
        if res.get("켜짐"):
            probs.append(("clean.enabled", f"처음부터 켜진 연동이 있음: {res['켜짐']}"))
        if res.get("숨김"):
            probs.append(("clean.hidden", f"숨김 연동이 보임: {res['숨김']}"))
        if res.get("문제"):
            probs.append(("clean.connector", f"문제 있는 연동: {sorted(res['문제'])}"))
        if res.get("연동도구"):
            probs.append(("clean.tools", "켜지 않았는데 연동 도구가 붙음"))
        if res.get("카톡칸") or any("kakao" in t for t in res.get("도구", [])):
            probs.append(("clean.kakao", "카톡 설정·도구가 기본 꾸러미에 남아 있음"))
        if not res.get("연동칸"):
            probs.append(("clean.config", "기본 설정에 '연동' 칸이 없음"))
        return probs, res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
