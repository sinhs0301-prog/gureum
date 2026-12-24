# 구름 폰 앱 만들기 — 이 폴더(android)를 영문 경로 빌드 폴더로 복사해 gradle 로 APK 를 만든다(한글 경로에서 gradle 이 깨지는 것 피함).
#   필요: JDK 17+, 안드로이드 SDK(platform 36, build-tools 36), gradle 8.7~8.9 (gradle 실행 파일 경로를 --gradle 또는 환경변수 GRADLE).
#   python build_apk.py [--release] [--unit] [--offline] [--out 폴더] [--sdk C:\android-sdk] [--gradle C:\gradle-8.7\bin\gradle.bat]
#     기본은 디버그 APK(시험용 — 배포하지 말 것). --release 는 자기 열쇠로 서명(환경변수 GUREUM_KS_FILE · GUREUM_KS_PASS · GUREUM_KS_ALIAS),
#     열쇠가 없으면 서명 안 된 APK 가 나온다. --unit 은 단위 시험만. --offline 은 이미 받아 둔 부품만 써서 만든다.
import argparse
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", action="store_true")
    ap.add_argument("--unit", action="store_true")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--sdk", default=os.environ.get("ANDROID_HOME") or r"C:\android-sdk")
    ap.add_argument("--gradle", default=os.environ.get("GRADLE") or r"C:\gradle-8.7\bin\gradle.bat")
    ap.add_argument("--build", default=os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Temp", "gureum_android_build"))
    a = ap.parse_args()
    if os.path.exists(a.build):
        shutil.rmtree(a.build)
    shutil.copytree(HERE, a.build, ignore=shutil.ignore_patterns("build", ".gradle", "out", "*.jks", "local.properties"))
    with open(os.path.join(a.build, "local.properties"), "w", encoding="utf-8") as f:
        f.write("sdk.dir=" + a.sdk.replace("\\", "\\\\").replace(":", "\\:") + "\n")
    env = dict(os.environ, ANDROID_HOME=a.sdk)
    kind = "Release" if a.release else "Debug"
    tasks = [f":app:test{kind}UnitTest"] if a.unit else [f":app:test{kind}UnitTest", f":app:assemble{kind}"]
    r = subprocess.run([a.gradle, "--no-daemon", "-q", *(["--offline"] if a.offline else []), *tasks], cwd=a.build, env=env)
    if r.returncode:
        sys.exit("빌드 실패")
    if a.unit:
        print("단위 시험 통과")
        return
    apks = glob.glob(os.path.join(a.build, "app", "build", "outputs", "apk", kind.lower(), "*.apk"))
    if not apks:
        sys.exit("APK 를 못 찾았어요")
    os.makedirs(a.out, exist_ok=True)
    signed = bool(env.get("GUREUM_KS_FILE"))
    name = "gureum-phone-" + ("debug" if not a.release else "release" if signed else "release-unsigned") + ".apk"
    dst = os.path.join(a.out, name)
    shutil.copy2(apks[0], dst)
    print(dst)


if __name__ == "__main__":
    main()
