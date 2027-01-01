#!/usr/bin/env python3
"""전체 검사 — 커밋·공개 전에 한 번에 돌리는 것. 하나라도 실패하면 종료 코드 1.
  ① 허용 목록 대조 + 금지 낱말 + 비밀 꼴 + 파일 종류 (tools/release_check.py check)
  ② 바깥 주소·내부망 IP·기본 설정·AI 길의 문 (시험/test_매장낱말.py)
  ③ 작업 PC 준비가 구름 배포판 하나만 다루는지 (시험/test_작업PC.py — 가짜 wsl, 실제 설치 없음)
  ④ 크롬 조작 통로·로그인 창이 포트를 열지 않고 안쪽 주소를 막는지 (시험/test_크롬통로.py — 가짜 크롬, 네트워크 없음)
  ⑤ 넣기·지우기·끊기가 확인 카드의 '네' 없이는 실행되지 않는지 (시험/test_확인문.py)
  ⑥ 사이트 연결이 코드가 아는 사실로만 '연결됨'이라고 하고, 정해 둔 곳만 읽는지 (시험/test_사이트연결.py — 가짜 크롬)
  ⑦ 메일이 잠가서만 저장하고, 인증서를 확인하고, 읽기는 읽기 전용이고, 보여 준 그대로만 보내는지 (시험/test_메일.py — 가짜 메일 서버)
  ⑧ 폰·다른 기기 연결의 문(기기 관문)이 정한 주소로만 듣고, 대표 PC 가 눌러야 붙고, 표에 없는 길은 막는지 (시험/test_기기관문.py — 이 PC 안에서만)
  ⑨ 다른 PC 쪽 붙는 다리가 지문이 같은 대표 PC 로만 넘기고, 구름이 연 창만 받는지 (시험/test_붙는다리.py — 이 PC 안에서만)
  ⑩ 사이트에서 대신 누르기·칸 채우기가 묻지 않고는 위험한 것을 누르지 않고, 비밀번호 칸·보안문자·사이트 밖에서 멈추는지
     (시험/test_사이트일.py — 이 PC 의 크롬 + 지어낸 사이트, 바깥 접속 0. 크롬·엣지가 없는 PC 에서는 건너뜀)
  python tools/전체검사.py [--비공개필수] [--폴더]
git 저장소면 커밋에 담길 것(git 색인)만 꺼내서 본다 — 폴더에 생긴 캐시와 무관하게. --폴더 를 주면 지금 폴더를 그대로 본다.
비공개 낱말 목록(금지 낱말·씨앗 글·매장 낱말)은 저장소 밖에 둔다. 찾는 차례: 환경변수 → <저장소>/../../자료/
  KIMBISEO_PRIVATE_WORDS · KIMBISEO_SEED_WORDS · GUREUM_SHOP_WORDS
목록이 없으면 일반 꼴만 검사하고 알려 준다. --비공개필수 를 주면 목록이 없을 때 실패로 본다(공개 직전)."""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PRIV = os.path.abspath(os.path.join(ROOT, "..", "..", "자료"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if os.path.isdir(os.path.join(ROOT, ".git")) and "--폴더" not in sys.argv:
        with tempfile.TemporaryDirectory(prefix="gureum_idx_") as tmp:
            tree = os.path.join(tmp, "t")
            r = subprocess.run(["git", "-C", ROOT, "checkout-index", "-a", "--prefix=" + tree.replace(os.sep, "/") + "/"])
            if r.returncode != 0 or not os.path.isdir(tree):
                print("git 색인을 꺼내지 못했어요(아직 담은 파일이 없나요?)")
                return 1
            return run(tree)
    return run(ROOT)


def run(tree):
    need = "--비공개필수" in sys.argv
    words = os.environ.get("KIMBISEO_PRIVATE_WORDS") or os.path.join(PRIV, "금지낱말_비공개.json")
    seeds = os.environ.get("KIMBISEO_SEED_WORDS") or os.path.join(PRIV, "씨앗글_비공개.json")
    shop = os.environ.get("GUREUM_SHOP_WORDS") or os.path.join(PRIV, "매장낱말_비공개.json")
    cmd = [sys.executable, "-X", "utf8", os.path.join(tree, "tools", "release_check.py"), "check", "--root", tree, "--max-show", "40"]
    if os.path.isfile(words):
        cmd += ["--private-list", words]
    if os.path.isfile(seeds):
        cmd += ["--seed-list", seeds]
    if need:
        cmd += ["--require-private"]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GUREUM_SHOP_WORDS=shop)
    print("== ① 허용 목록·금지 낱말·비밀 꼴", flush=True)
    a = subprocess.run(cmd, env=env).returncode
    print("== ② 바깥 주소·내부망 IP·AI 길의 문", flush=True)
    b = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_매장낱말.py")], env=env).returncode
    print("== ③ 작업 PC 준비(가짜 wsl) — 남의 배포판·전체 설정을 건드리지 않는지", flush=True)
    c = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_작업PC.py")], env=env).returncode
    print("== ④ 크롬 조작 통로·로그인 창(가짜 크롬) — 여는 포트 없음·안쪽 주소 막기·입력이 남지 않는지", flush=True)
    d = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_크롬통로.py")], env=env).returncode
    print("== ⑤ 확인 문 — '네' 없이는 실행 안 됨·글로 한 답 판정·10분 뒤 닫힘", flush=True)
    e = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_확인문.py")], env=env).returncode
    print("== ⑥ 사이트 연결(가짜 크롬) — 사실로만 연결됨·정해 둔 곳만 읽기·끊기는 확인 뒤", flush=True)
    f = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_사이트연결.py")], env=env).returncode
    print("== ⑦ 메일(가짜 메일 서버) — 잠가서만 저장·인증서 확인·읽기 전용·보여 준 그대로만 보내기·휴지통으로만", flush=True)
    g = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_메일.py")], env=env).returncode
    print("== ⑧ 기기 관문(폰·다른 기기 연결, 이 PC 안에서만) — 정한 주소로만 듣기·지문·짝 코드 한 번·대표 PC 가 눌러야 붙음·열쇠는 해시만·갈 수 있는 길 표", flush=True)
    h = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_기기관문.py")], env=env).returncode
    print("== ⑨ 붙는 다리(다른 PC 에서 대표 PC 에 붙어 쓰기) — 지문이 다르면 아무것도 안 보냄·표 없는 요청 막기·열쇠는 잠가서만·꺼졌다 켜지면 이어짐", flush=True)
    i = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_붙는다리.py")], env=env).returncode
    print("== ⑩ 사이트 일(이 PC 의 크롬 + 지어낸 사이트) — 묻기 전엔 안 누름·'네' 뒤 한 번만·바뀐 화면 안 누름·비밀번호 칸 안 채움·보안문자·밖에서 멈춤·프로필만 지움", flush=True)
    j = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_사이트일.py")], env=env).returncode
    print("== ⑪ 다국어(한국어·영어·중국어·일본어) — 언어 설정·화면 사전·4개 국어 README·안드로이드 리소스", flush=True)
    k = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_다국어.py")], env=env).returncode
    print("== ⑫ 생활 비서 · AI 단톡방 — 브리핑·생활주기·장기계획·취향코스·구독·택배·중요메일·여러 AI 동시질문", flush=True)
    l = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_생활비서.py")], env=env).returncode
    print("== ⑬ 목소리 대화 — 브라우저 기본 음성·로컬 STT/TTS 서버·열쇠 보호·4개 국어 화면", flush=True)
    m = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_목소리.py")], env=env).returncode
    print("== ⑭ macOS 지원 — 키체인+AES-GCM 잠금·Apple Silicon 통합메모리·크롬 파이프·Gureum.app 번들", flush=True)
    n = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_맥지원.py")], env=env).returncode
    print("== ⑮ 미디어 스트리밍·범용 파일 첨부 — HTTP 206 Range·다운로드·비밀/실행파일 차단", flush=True)
    o = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_미디어스트림.py")], env=env).returncode
    print("== ⑯ 고속 화면 제어 — 4단 역할 배분·단축 실행·OS 변화 판정·묶음 안전 문지기·안내 모드", flush=True)
    p = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_화면고속.py")], env=env).returncode
    print("== ⑰ 도구 다이어트 — 지연 도구 검색·환각 모델코드 차단·알림 마크다운 정리·수정취소 판정", flush=True)
    q = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tree, "시험", "test_도구다이어트.py")], env=env).returncode
    ok = a == 0 and b == 0 and c == 0 and d == 0 and e == 0 and f == 0 and g == 0 and h == 0 and i == 0 and j == 0 and k == 0 and l == 0 and m == 0 and n == 0 and o == 0 and p == 0 and q == 0
    print("\n전체 검사:", "통과" if ok else "실패")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
