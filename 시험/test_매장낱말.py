"""공개판은 만든 곳의 서버에 기대지 않는다 — 나가는 파일 전부에서 확인.
  ① 집 안(내부망) IP 0건  ② 코드에 든 바깥 주소는 정해 둔 곳뿐(AI 회사·구글·모델 받는 곳)  ③ 매장 전용 낱말 0건(낱말 목록은 저장소 밖)
  ④ 기본 설정에 미리 든 AI 주소·열쇠 없음(각자 연결)   ⑤ 구글 일정 막기 문이 AI 로 나가는 모든 길에 달려 있음
  python 시험/test_매장낱말.py     (보는 것: tools/allowlist.json 에 있는 = 실제로 나가는 파일. 검사 도구·시험 도구는 뺌)"""
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LAN = re.compile(r"(?<![\d.])(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})(?![\d.])")
EXAMPLE_IP = ".".join(("192", "168", "1", "20"))      # 화면·안내 글에 보여 주는 '예시' 주소 하나만 허용(실제 기기 주소가 아님)
URL = re.compile(r"(?:https?|wss?|stun|turn)s?:(?://)?([A-Za-z0-9.-]+)")
OUTSIDE_OK = {
    "api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com",        # 사용자가 자기 열쇠로 연결하는 AI 회사
    "accounts.google.com", "oauth2.googleapis.com", "www.googleapis.com",              # 구글 로그인·캘린더(사용자 계정)
    "search.naver.com", "m.place.naver.com", "m.blog.naver.com", "search.danawa.com", "www.youtube.com",   # 검색 도구가 이 PC 에서 직접 읽는 공개 페이지
    "api.open-meteo.com", "geocoding-api.open-meteo.com", "air-quality-api.open-meteo.com",                # 날씨·대기질(열쇠 없음)
    "open-meteo.com",                                                                                      # 날씨 자료의 출처 링크(사용권이 요구) — 접속하지 않고 답 끝에 적기만 함
    "api.frankfurter.dev", "open.er-api.com",                                                              # 환율(열쇠 없음)
    "releases.ubuntu.com", "dl.google.com", "claude.ai", "chatgpt.com",                # 작업 PC 준비: 사용자가 동의한 뒤 그 PC 가 직접 받는 공식 자리(우분투·크롬, 고른 사람만 CLI 설치)
    "www.nayuki.io",                                                                   # QR 부품(qrcodegen.py) 머리글에 적힌 출처 주소 — 사용권 글의 일부라 그대로 둠 · 접속하지 않음
    "tailscale.com",                                                                   # 집 밖에서 쓰기: 사용자가 누를 때만 여는 테일스케일 공식 설치 안내(구름이 받아 깔지 않음 · 접속하지 않음)
    "nid.naver.com",                                                                   # 로그인 창: 사용자가 누를 때만 그 사이트의 로그인 화면을 엶(본인이 직접 넣음)
    "www.naver.com", "mail.naver.com",                                                 # 사이트 연결: 로그인 쿠키가 있는지 볼 주소(접속 안 함) · 사용자가 로그인해 둔 뒤 읽어 달라고 한 내 메일함
    "imap.naver.com", "smtp.naver.com", "imap.daum.net", "smtp.daum.net",              # 메일: 사용자가 자기 메일을 연결했을 때만 가는 그 회사의 메일 서버(주소는 각 회사 공식 안내의 것 · 인증서 확인)
    "help.naver.com", "cs.daum.net",                                                   # 메일 연결 카드의 '앱 비밀번호 만드는 법' 공식 안내 — 사용자가 단추를 누를 때만 자기 브라우저로 엶
    "schemas.android.com",                                                             # 안드로이드 화면·설정 파일의 이름표(네임스페이스) — 접속하지 않음
    "www.w3.org", "schemas.openxmlformats.org",                                        # 문서 형식의 이름표(네임스페이스) — 접속하지 않음
}
WORDS = os.environ.get("GUREUM_SHOP_WORDS") or os.path.join(ROOT, "..", "..", "자료", "매장낱말_비공개.json")
SHOP = None
if os.path.isfile(WORDS):
    with open(WORDS, encoding="utf-8") as _f:
        SHOP = re.compile("|".join(json.load(_f)["낱말"]), re.I)
CODE = (".py", ".js", ".json", ".bat", ".html", ".css", ".txt", ".md", ".ps1", ".kt", ".kts", ".xml", ".properties")


def shipped():
    with open(os.path.join(ROOT, "tools", "allowlist.json"), encoding="utf-8") as f:
        d = json.load(f)
    for e in d["files"]:
        p = e["path"]
        if p.endswith(CODE) and p.split("/")[0] not in ("tools", "시험") and os.path.isfile(os.path.join(ROOT, p)):
            with open(os.path.join(ROOT, p), encoding="utf-8", errors="ignore") as f:
                yield p, f.read()


def test_no_shop_server():
    bad, n = [], 0
    for p, text in shipped():
        n += 1
        for i, line in enumerate(text.split("\n"), 1):
            bad += [(p, i, "집 안 IP") for m in LAN.finditer(line) if not m[0].endswith(".0") and m[0] != EXAMPLE_IP]
            for m in URL.finditer(line):
                host = m[1].lower().strip(".")
                if "." in host and host not in ("127.0.0.1", "0.0.0.0", EXAMPLE_IP) and not host.endswith((".example", "example.com")) and host not in OUTSIDE_OK:
                    bad.append((p, i, "정해 두지 않은 바깥 주소 " + host))
            if SHOP and SHOP.search(line):
                bad.append((p, i, "매장 전용 낱말"))
    assert n >= 20, n
    if not SHOP:
        print("  (매장 낱말 목록 없음 — 주소·IP 만 봄)")
    assert not bad, bad[:20]


def test_nothing_preconnected():
    with open(os.path.join(ROOT, "설정_기본.json"), encoding="utf-8") as f:
        d = json.load(f)
    b = d["두뇌"]
    assert b["목록"] == {} and not b["선택"], "기본 설정에 미리 든 AI 가 있으면 안 됨(각자 연결)"
    def walk(o, path=""):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from walk(v, f"{path}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from walk(v, f"{path}[{i}]")
        else:
            yield path, o
    filled = [(k, v) for k, v in walk(d) if ("주소" in k and v not in ("", None)) or (isinstance(v, str) and re.search(r"https?://|\d+\.\d+\.\d+\.\d+", v))]
    assert not filled, f"기본 설정에 미리 든 주소가 있으면 안 됨(주소 칸은 비워 둠): {filled}"
    assert not os.path.exists(os.path.join(ROOT, "구글_클라이언트.json")), "구글 클라이언트 값 파일은 저장소에 두지 않음(설치 파일 단계에서만 넣음)"


def test_phone_app_has_no_relay_login_push():
    """폰 앱 소스: 만든 곳의 서버(중계)·구글 로그인·푸시·옛 판의 다른 기능이 한 줄도 없어야 하고, 권한은 정해 둔 것뿐이어야 한다(새 소식 알림 = 폰이 가끔 내 PC 에 묻는 방식 — 늘 떠 있는 서비스·바깥 푸시 없음).
    앱에 적힌 바깥 주소도 없어야 한다(붙는 곳은 QR 로 받은 내 PC 주소뿐)."""
    src = [(p, t) for p, t in shipped() if p.startswith("android/") and p.endswith((".kt", ".kts", ".xml", ".properties"))]
    assert len([p for p, _ in src if p.endswith(".kt")]) >= 4, "폰 앱 소스를 못 찾음"
    banned = re.compile(r"firebase|fcm|com\.google\.android\.gms|googleid|credentials|GoogleLogin|relay|wss?://|kakao|accessibility|litert|okhttp|FOREGROUND_SERVICE|READ_CONTACTS|CALENDAR|WAKE_LOCK|SCHEDULE_EXACT_ALARM|IGNORE_BATTERY", re.I)
    bad = [(p, i, m[0]) for p, t in src for i, line in enumerate(t.splitlines(), 1) for m in banned.finditer(line)]
    assert not bad, f"폰 앱에 들어가면 안 되는 것: {bad[:8]}"
    urls = [(p, m[0]) for p, t in src for m in re.finditer(r"https?://[A-Za-z0-9.$\-{}:]+", t)
            if not m[0].startswith(("http://schemas.android.com", "https://$h:", "https://$host:"))]
    assert not urls, f"폰 앱에 적힌 바깥 주소: {urls[:8]}"
    manifest = dict(src)["android/app/src/main/AndroidManifest.xml"]
    perms = sorted(re.findall(r'uses-permission android:name="android\.permission\.([A-Z_]+)"', manifest))
    assert perms == ["ACCESS_NETWORK_STATE", "CAMERA", "INTERNET", "MODIFY_AUDIO_SETTINGS", "POST_NOTIFICATIONS", "RECEIVE_BOOT_COMPLETED", "RECORD_AUDIO", "USE_BIOMETRIC"], perms
    assert 'usesCleartextTraffic="false"' in manifest and 'allowBackup="false"' in manifest
    gradle = dict(src)["android/app/build.gradle.kts"]
    assert 'applicationId = "kr.kimbiseo.phone"' in gradle and "versionCode = 12" in gradle and 'versionName = "0.2.0"' in gradle
    deps = re.findall(r'implementation\("([^"]+)"\)', gradle)
    assert sorted(d.rsplit(":", 1)[0] for d in deps) == ["androidx.core:core", "com.journeyapps:zxing-android-embedded"], deps
    main = dict(src)["android/app/src/main/java/kr/kimbiseo/phone/MainActivity.kt"]
    assert "addJavascriptInterface" not in main, "웹 화면에 앱 기능을 내주지 않는다"
    i = main.index("override fun onReceivedSslError"); j = main.index("override fun onPageStarted")
    ssl = main[i:j]
    assert ssl.count("handler.proceed()") == 1 and "Link.fingerprint(der) == pc.fp" in ssl and "isGate(u)" in ssl and "handler.cancel()" in ssl, "인증서는 지문이 같을 때만 넘어간다"


def test_gate_on_every_brain_path():
    """AI 로 글을 보내는 곳(chat.completions.create · /chat/completions 로 POST)은 정해 둔 자리뿐이어야 한다.
    새 길을 붙이면 이 시험이 먼저 실패한다 → 그 길도 _AI보내기 를 지나게 하고 일정막기.길 에 이름을 적는다."""
    known = {"구름_본체.py": "_AI보내기 한 곳 — 대화·그림 읽기·문서 요약·일기가 모두 여기를 지나고, 보내기 직전에 일정막기.gate",
             "내두뇌.py": "연결 시험 — 정해진 시험 글과 누구에게나 같은 안내 글만 보냄(대화·기억·일정 없음)"}
    seen = {}
    for p, text in shipped():
        if p.endswith(".py") and re.search(r"chat\.completions\.create|/chat/completions|/v1/messages|:generateContent", text):
            seen[p] = True
    assert set(seen) <= set(known), f"문이 없는 새 AI 길: {sorted(set(seen) - set(known))}"
    body = open(os.path.join(ROOT, "구름_본체.py"), encoding="utf-8").read()
    assert body.count("chat.completions.create") == 1, "AI 로 보내는 곳은 _AI보내기 하나"
    i, j, k = body.index("async def _AI보내기("), body.index("chat.completions.create"), body.index("async def 따로묻기(")
    assert i < body.index("일정막기.gate(", i) < j < k, "보내기 전에(같은 함수 안에서) 일정 막기 문을 지나야 함"
    assert body.count("일정막기.gate(") == 1
    declared = re.search(r"일정막기\.길 \+= \[([^\]]*)\]", body)
    names = re.findall(r'"([^"]+)"', declared.group(1))
    used = re.findall(r'(?<!def )(?:_AI보내기|따로묻기)\(\s*("[^"]*"|[A-Za-z_가-힣]+)', body)
    lits = [u.strip('"') for u in used if u.startswith('"')]
    assert [u for u in used if not u.startswith('"')] == ["길이름"], f"길 이름은 글자 그대로 적어야 함(따로묻기 → _AI보내기 넘기기 하나만 예외): {used}"
    assert set(lits) == set(names) and len(names) == len(set(names)), f"적어 둔 길 {names} ≠ 실제로 보내는 길 {sorted(set(lits))}"
    a, b = body.index("async def 일기쓰기("), body.index('따로묻기("일기"')
    diary = body[a:b]
    assert "일정막기.trains_at(" in diary and "일정막기.has_title(" in diary and 'x["구글"]' in diary, "일기 요약은 구글 일정을 뺀 뒤에만 보냄"
    lib = open(os.path.join(ROOT, "내두뇌.py"), encoding="utf-8").read()
    sends = re.findall(r'"messages":\s*([A-Za-z_가-힣]+)', lib)
    assert sends == ["TEST_Q"], f"연결 시험은 정해진 시험 글(TEST_Q)만 보내야 함: {sends}"
    assert len(re.findall(r'\+ "/chat/completions"', lib)) == 1, "내두뇌.py 에서 AI 로 보내는 곳은 연결 시험 한 곳"
    assert re.findall(r"안내=([^,)\s]+\(?\)?)", body) == ["고정안내()"], "연결 시험에 붙이는 안내 글은 고정안내() 뿐"
    fixed = body[body.index("def 고정안내("):body.index("def 시스템글(")]
    assert not re.search(r"MEM|구글연결|facts|context|user_texts", fixed), "고정안내 에는 기억·사실·대화가 들면 안 됨"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fails = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            try:
                v()
                print("통과", k)
            except AssertionError as ex:
                fails += 1
                print("실패", k, str(ex)[:1500])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
