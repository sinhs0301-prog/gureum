#!/usr/bin/env python3
"""macOS 앱 묶음(Gureum.app) 만들기 — 맥에서 더블클릭해 바로 켜는 네이티브 .app 번들을 만든다.

사용법 (macOS 터미널):
  python3 macos/make_mac_app.py                  # ./dist/Gureum.app 생성
  python3 macos/make_mac_app.py --out ~/Applications
"""
import argparse
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOGO = os.path.join(ROOT, "화면", "구름_로고.png")


def _build_icns(png_path: str, out_icns: str) -> bool:
    """macOS(sips + iconutil)가 있으면 PNG 로부터 Gureum.icns 생성."""
    if sys.platform != "darwin" or not os.path.isfile(png_path):
        return False
    if not (shutil.which("sips") and shutil.which("iconutil")):
        return False
    tmp = tempfile.mkdtemp(prefix="gureum_icon_")
    try:
        iconset = os.path.join(tmp, "Gureum.iconset")
        os.makedirs(iconset, exist_ok=True)
        for sz in (16, 32, 128, 256, 512):
            for scale, suffix in ((1, ""), (2, "@2x")):
                px = sz * scale
                dst = os.path.join(iconset, f"icon_{sz}x{sz}{suffix}.png")
                subprocess.run(["sips", "-z", str(px), str(px), png_path, "--out", dst], check=True, capture_output=True)
        subprocess.run(["iconutil", "-c", "icns", iconset, "-o", out_icns], check=True, capture_output=True)
        return os.path.isfile(out_icns)
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_app(out_dir: str, python_bin: str = "") -> str:
    """out_dir/Gureum.app 번들을 생성하고 경로를 돌려준다."""
    app_dir = os.path.join(os.path.abspath(out_dir), "Gureum.app")
    contents = os.path.join(app_dir, "Contents")
    macos_dir = os.path.join(contents, "MacOS")
    res_dir = os.path.join(contents, "Resources")
    os.makedirs(macos_dir, exist_ok=True)
    os.makedirs(res_dir, exist_ok=True)

    icon_name = ""
    if _build_icns(LOGO, os.path.join(res_dir, "Gureum.icns")):
        icon_name = "Gureum.icns"
    elif os.path.isfile(LOGO):
        shutil.copy2(LOGO, os.path.join(res_dir, "Gureum.png"))
        icon_name = "Gureum.png"

    plist = {
        "CFBundleName": "Gureum",
        "CFBundleDisplayName": "Gureum",
        "CFBundleIdentifier": "kr.gureum.desktop",
        "CFBundleVersion": "0.2.0",
        "CFBundleShortVersionString": "0.2.0",
        "CFBundleExecutable": "Gureum",
        "CFBundlePackageType": "APPL",
        "LSMinimumSystemVersion": "13.0",
        "NSMicrophoneUsageDescription": "Gureum uses the microphone for local voice conversation.",
        "NSHighResolutionCapable": True,
    }
    if icon_name:
        plist["CFBundleIconFile"] = icon_name
    with open(os.path.join(contents, "Info.plist"), "wb") as f:
        plistlib.dump(plist, f)

    py_line = f'PY="{python_bin}"' if python_bin else (
        'if [ -n "$GUREUM_PYTHON" ]; then PY="$GUREUM_PYTHON"\n'
        'elif [ -x "$SRC/.venv/bin/python3" ]; then PY="$SRC/.venv/bin/python3"\n'
        'elif [ -x "/opt/homebrew/bin/python3" ]; then PY="/opt/homebrew/bin/python3"\n'
        'else PY="python3"; fi'
    )
    launcher = (
        "#!/bin/bash\n"
        "set -e\n"
        f'SRC="{ROOT}"\n'
        'cd "$SRC"\n'
        f"{py_line}\n"
        'exec "$PY" -X utf8 "$SRC/구름_본체.py" --열기\n'
    )
    exe_path = os.path.join(macos_dir, "Gureum")
    with open(exe_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(launcher)
    try:
        os.chmod(exe_path, os.stat(exe_path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return app_dir


def main():
    p = argparse.ArgumentParser(description="Build macOS Gureum.app launcher bundle")
    p.add_argument("--out", default=os.path.join(ROOT, "dist"), help="Output folder (default: ./dist)")
    p.add_argument("--python", default="", help="Explicit python3 binary path to embed")
    args = p.parse_args()
    app = build_app(args.out, python_bin=args.python)
    print("Created macOS app bundle:", app)


if __name__ == "__main__":
    main()
