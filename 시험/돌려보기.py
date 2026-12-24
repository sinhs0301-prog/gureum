"""새 본체를 이 PC 에서 띄워 처음부터 끝까지 돌려 보는 시험(가짜 AI·가짜 구글만 씀 — 진짜 계정·진짜 AI 없음).
  python 시험/돌려보기.py [작업 폴더]      (포트 29120~29129 · 끝나면 자기가 띄운 것만 끔)
보는 것: 켜짐 · AI 없을 때 안내 · 주소로 AI 찾기(IP 만 넣기·까닭 한 줄·대화 길이) · AI 연결 · 글 대화 · 생각 글 걸러내기 · 연결 부탁을 코드가 알아듣기 · 지어낸 '연결했다' 바로잡기 ·
        가짜 구글 로그인 · 일정 읽기 · 일정이 막는 AI 로 안 나가기(문·도구 둘 다) · 기록 파일에 일정 없음 · 일정 넣기 확인 카드 · 끊기 · 다른 곳에서 온 요청 거절"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
WORK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="gureum_test_")
os.makedirs(WORK, exist_ok=True)
P_BODY, P_AI, P_GEM, P_GOOGLE = 29120, 29121, 29122, 29123
P_SHORT, P_OVER, P_TIGHT, P_KEY, P_DEAD = 29124, 29125, 29126, 29127, 29129
BASE = f"http://127.0.0.1:{P_BODY}"
DATA = os.path.join(WORK, "data")
SENT, SENT_GEM, GLOG = (os.path.join(WORK, n) for n in ("sent.jsonl", "sent_gem.jsonl", "google.log"))
for f in (SENT, SENT_GEM, GLOG):
    open(f, "w").close()
ENV = dict(os.environ, GUREUM_DATA=DATA, GUREUM_PORT=str(P_BODY), GUREUM_FAKE_GOOGLE=f"http://127.0.0.1:{P_GOOGLE}", PYTHONUTF8="1")
ENV["GUREUM_FAKE_GPU"] = "none"                # 그래픽카드가 없는 PC 로 돌림 — 그래도 주소로 연결돼야 함
ENV["GUREUM_SCAN_PORTS"] = str(P_AI)            # '흔한 포트' 대신 시험 포트 하나만(이 PC 의 다른 프로그램을 건드리지 않게)
procs, results = [], []
SECRET_WORD = "가상비밀검진"


def spawn(args, log):
    p = subprocess.Popen([sys.executable, "-X", "utf8", *args], cwd=SRC, env=ENV, stdout=open(os.path.join(WORK, log), "w", encoding="utf-8"), stderr=subprocess.STDOUT)
    procs.append(p)
    return p


def call(path, body=None, headers=None, timeout=40):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **(headers or {})}, method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except ValueError:
            return e.code, {}


def check(name, ok, note=""):
    results.append((name, bool(ok), note))
    print(("  통과  " if ok else "  실패  ") + name + (f" — {note}" if note else ""), flush=True)


def say(text, wait=40):
    """글을 보내고 차례가 끝날 때까지의 사건을 모음 → (구름이 한 말, 사건들)"""
    _c, st = call("/api/textchat/status")
    after = st.get("번호", 0)
    _c, r = call("/api/textchat/send", {"text": text})
    if not r.get("ok"):
        return "(보내기 실패: " + str(r.get("말")) + ")", []
    evs, t0, started = [], time.time(), False
    while time.time() - t0 < wait:
        _c, d = call(f"/api/textchat/events?after={after}&wait=3")
        for e in d.get("사건") or []:
            evs.append(e)
            after = max(after, e.get("번호", after))
            started = started or e.get("type") == "turn_start"
        if started and any(e.get("type") == "turn_end" for e in evs):
            break
    return " ".join(e.get("text", "") for e in evs if e.get("type") == "bot"), evs


def lines(path):
    return [json.loads(x) for x in open(path, encoding="utf-8").read().splitlines() if x.strip()]


def all_files_text(folder):
    out = []
    for root, _d, files in os.walk(folder):
        for n in files:
            try:
                out.append(open(os.path.join(root, n), "rb").read().decode("utf-8", "ignore"))
            except OSError:
                pass
    return "\n".join(out)


def main():
    spawn([os.path.join(HERE, "가짜두뇌.py"), str(P_AI), SENT, "fake-local"], "ai.log")
    spawn([os.path.join(HERE, "가짜두뇌.py"), str(P_GEM), SENT_GEM, "gemini-fake"], "gem.log")
    spawn([os.path.join(HERE, "가짜구글.py"), str(P_GOOGLE), GLOG], "google.out")
    for port, mode in ((P_SHORT, "짧음"), (P_OVER, "넘침"), (P_TIGHT, "빠듯"), (P_KEY, "열쇠")):
        spawn([os.path.join(HERE, "가짜두뇌.py"), str(port), "", "fake-" + str(port), mode], f"ai_{port}.log")
    spawn([os.path.join(SRC, "구름_본체.py")], "body.log")
    for _ in range(60):
        try:
            if call("/api/status", timeout=2)[0] == 200:
                break
        except OSError:
            time.sleep(0.5)
    print("[1] 켜짐·처음 상태")
    c, st = call("/api/status")
    check("본체가 켜지고 판 번호를 답함", c == 200 and st.get("본체") and st.get("판") == "0.2.0-시험", str(st.get("판")))
    check("AI 가 아직 없음 → 처음 설정 필요", call("/api/setup/state?scan=0")[1].get("필요") is True)
    said, _e = say("안녕")
    check("AI 없이 말하면 연결 안내(지어낸 답 없음)", "AI 모델이 연결되지 않았어요" in said and not lines(SENT), said[:60])
    c, _r = call("/api/status", headers={"Host": "evil.example"})
    check("다른 이름(Host)으로 온 요청 거절", c in (400, 403), str(c))
    c, _r = call("/api/shutdown", {}, headers={"Origin": "http://evil.example"})
    check("다른 곳(Origin)에서 온 끄기 요청 거절", c in (400, 403), str(c))

    print("[1-2] 처음 설정: 이미 돌리는 AI 에 연결(그래픽카드 없는 PC)")
    st = call("/api/setup/state")[1]
    check("그래픽카드가 없다고 알려 주되 연결을 막지 않음", st["사양"]["판정"] == "없음" and "주소" in st["사양"]["말"] and "추천" not in st["사양"], st["사양"]["말"][:50])
    check("이 PC 에서 켜진 AI 를 자동으로 찾음", [(x["주소"], x["프로그램"]) for x in st["서버"]] == [(f"http://127.0.0.1:{P_AI}/v1", "llama.cpp")], str(st["서버"])[:80])
    r = call("/api/setup/find", {"주소": "127.0.0.1"})[1]
    check("IP 만 넣어도 그 주소에서 찾음", r.get("ok") and r["후보"][0]["주소"] == f"http://127.0.0.1:{P_AI}/v1" and "fake-local" in r["후보"][0]["모델"], str(r)[:120])
    for addr, body, why in ((f"127.0.0.1:{P_DEAD}", {}, "꺼짐"), ("999.1.1.1", {}, "주소틀림"), (f"127.0.0.1:{P_KEY}", {}, "열쇠필요"), ("", {}, "빈칸")):
        r = call("/api/setup/find", {"주소": addr, **body})[1]
        check(f"찾기 실패 까닭 한 줄: {why}", r.get("ok") is False and r.get("까닭") == why and r.get("말") and "\n" not in r["말"], str(r.get("말"))[:50])
    r = call("/api/setup/find", {"주소": f"http://127.0.0.1:{P_KEY}/v1", "열쇠": "gasang-yeolsoe"})[1]
    check("열쇠(선택)를 넣으면 열쇠가 필요한 서버도 찾음", r.get("ok") is True, str(r)[:80])
    one = lambda port, **kw: call("/api/brains/test", {"종류": "로컬", "주소": f"127.0.0.1:{port}", "생각": True, **kw}, timeout=120)[1]   # noqa: E731
    r = one(P_SHORT)
    check("연결 시험: 대화 길이가 너무 짧게 설정됨(서버가 알려 줌)", r.get("ok") is False and r.get("까닭") == "대화길이" and "4,096" in r["오류"], str(r.get("오류"))[:70])
    r = one(P_OVER)
    check("연결 시험: 대화 길이 넘침(실제 도구 설명을 붙여 보내 보고 앎)", r.get("ok") is False and r.get("까닭") == "대화길이", str(r.get("오류"))[:70])
    r = one(P_TIGHT)
    check("연결 시험: 대화 길이가 빠듯하면 되긴 하되 알려 줌", r.get("ok") is True and any("12,000" in a for a in r.get("알림") or []), str(r.get("알림"))[:90])
    r = one(P_KEY, 열쇠="wrong-key")
    check("연결 시험: 열쇠가 틀림", r.get("ok") is False and r.get("까닭") == "열쇠틀림", str(r.get("오류"))[:60])
    r = one(P_DEAD, 모델="x")
    check("연결 시험: 꺼져 있음", r.get("ok") is False and r.get("까닭") == "꺼짐", str(r.get("오류"))[:60])
    n0 = len(lines(SENT))
    r = call("/api/brains/test", {"종류": "로컬", "주소": "127.0.0.1", "모델": "fake-local", "생각": True}, timeout=120)[1]
    sent = lines(SENT)[n0:]
    check("연결 시험: IP 만 넣어도 실제 짧은 대화가 흘러나오는지까지 확인", r.get("ok") is True and "받은 말" in str(r.get("답")) and r.get("스트리밍") and r["주소"] == f"http://127.0.0.1:{P_AI}/v1",
          str(r.get("답"))[:40])
    check("연결 시험: 대화 길이를 알려 주지 않는 서버면 '넉넉히 설정해 달라'는 한 줄", any("넉넉히" in x for x in r.get("알림") or []), str(r.get("알림"))[:80])
    check("연결 시험: 구름의 실제 도구 설명을 붙인 요청도 보내 봄", any(len(x["tools"]) >= 6 for x in sent) and all("연결 시험이에요" in x["messages"][-1]["content"] for x in sent),
          str([len(x["tools"]) for x in sent]))
    check("AI 를 아직 고르지 않았으면 처음 설정이 계속 필요", call("/api/setup/state?scan=0")[1].get("필요") is True)

    print("[2] AI 연결·글 대화")
    n0 = len(lines(SENT))
    c, r = call("/api/brains/save", {"종류": "로컬", "주소": "127.0.0.1", "모델": "fake-local", "이름": "시험 AI", "생각": True}, timeout=120)
    check("내 PC AI 저장(IP 만 넣은 주소 · 그래픽카드 없는 PC)", r.get("ok") is True and r["항목"]["주소"] == f"http://127.0.0.1:{P_AI}/v1", str(r.get("오류") or ""))
    check("방금 통과한 연결 시험은 저장할 때 다시 하지 않음", len(lines(SENT)) == n0, str(len(lines(SENT)) - n0))
    check("처음 연결한 AI 가 바로 대화 AI 가 됨", call("/api/status")[1]["화면"]["두뇌"] == "시험 AI")
    check("처음 설정이 더는 필요 없음", call("/api/setup/state?scan=0")[1].get("필요") is False)
    n0 = len(lines(SENT))
    said, evs = say("오늘 기분 어때")
    kinds = [e.get("type") for e in evs]
    check("글 대화: 답이 옴", "받은 말: 오늘 기분 어때" in said, said[:80])
    check("글 대화: 사건 차례(turn_start → typed → bot → turn_end)", kinds and kinds[0] == "turn_start" and "typed" in kinds and "bot" in kinds and kinds[-1] == "turn_end", ",".join(dict.fromkeys(kinds)))
    bots = [e["text"] for e in evs if e.get("type") == "bot"]
    check("글 대화: 문장·줄 단위 조각(줄바꿈 유지)", len(bots) >= 3 and any(b.startswith("\n") for b in bots), repr(bots))
    req = lines(SENT)[n0:]
    check("AI 로 나간 요청: 시스템 글 + 사용자 말 + 도구 6개", len(req) == 1 and req[0]["messages"][0]["role"] == "system" and req[0]["messages"][-1]["content"] == "오늘 기분 어때"
          and sorted(req[0]["tools"]) == ["calendar_add", "calendar_list", "forget", "get_time", "recall", "remember"], str(req[0]["tools"]) if req else "요청 없음")
    check("시스템 글에 '구글 캘린더: 연결 안 됨' 사실이 들어감", "구글 캘린더: 연결 안 됨" in req[0]["messages"][0]["content"])
    said, _e = say("생각 시험")
    check("생각 글(<think>)은 화면에 안 나감", "생각을 뺀 답입니다." in said and "속으로" not in said and "think" not in said, said[:80])

    n0 = len(lines(SENT))
    said, evs = say("코드 보여 줘")
    whole = "".join((e["text"] if e["text"].startswith("\n") else " " + e["text"]) for e in evs if e.get("type") == "bot").strip()
    want = "예시입니다.\n```python\ndef f(x):\n    if x:\n        return 1\n\n    return 0\n```\n끝."
    check("코드 상자: 들여쓰기·빈 줄이 그대로 화면에 감", whole == want, repr(whole))
    say("고마워")
    prev = [m for m in lines(SENT)[-1]["messages"] if m["role"] == "assistant"][-1]["content"]
    check("코드 상자: AI 가 다음에 받는 문맥에도 그대로 남음", prev.strip() == want, repr(prev))

    print("[3] 구글 연결 — 코드가 알아듣고, 사실로만 말함")
    n0 = len(lines(SENT))
    said, evs = say("구글 로그인")
    cards = call("/api/kbs/cards")[1]["카드"]
    check("'구글 로그인' → AI 를 거치지 않고 카드가 뜸", len(lines(SENT)) == n0 and len(cards) == 1 and cards[0]["종류"] == "연결", said[:70])
    check("로그인 값이 없는 시험판: '지금은 연결할 수 없어요'라고 사실대로", "연결할 수 없어요" in said and cards[0]["상태글"] == "준비 필요", cards[0]["상태글"])
    call("/api/kbs/card/act", {"id": cards[0]["id"], "동작": "그만"})
    out = subprocess.run([sys.executable, "-X", "utf8", "-c", "import 구글연결; print(구글연결.내클라이언트넣기('1234567890-abcdefg.apps.googleusercontent.com', 'test-client-value'))"],
                         cwd=SRC, env=ENV, capture_output=True, text=True, encoding="utf-8")
    check("시험용 로그인 값 넣기(사용자 자료 폴더에 잠가서)", out.returncode == 0 and out.stdout.strip() == "", (out.stdout + out.stderr)[-200:])
    said, _e = say("구글 캘린더 연결해 줘")
    cards = [c for c in call("/api/kbs/cards")[1]["카드"] if not c.get("끝남")]
    check("'구글 캘린더 연결해 줘' → 로그인 카드(구글로 계속하기 단추)", len(cards) == 1 and cards[0].get("로그인폼") and cards[0].get("소셜") == ["구글"])
    check("카드를 띄웠을 뿐 '연결했다'고 하지 않음", "아직 연결된 것은 아니에요" in said, said[:90])
    said, _e = say("구글 로그인 됐어?")
    check("'됐어?' → 저장된 사실대로 '아니요'", said.startswith("아니요"), said[:60])
    said, _e = say("거짓 시험")
    check("AI 가 '연결해 드렸습니다'라고 지어내면 바로잡음", "연결해 드렸습니다" not in said and "아직 연결되지 않았어요" in said and "이제 일정을" not in said, said[:120])
    call("/api/kbs/card/act", {"id": cards[0]["id"], "동작": "그만"})
    said, _e = say("카드말 시험")
    cards = [c for c in call("/api/kbs/cards")[1]["카드"] if not c.get("끝남")]
    check("AI 가 도구 없이 '카드에서 로그인하세요'라고만 해도 카드가 실제로 뜸", len(cards) == 1 and cards[0].get("로그인폼"), said[:60])
    cid = cards[0]["id"]
    c, r = call("/api/kbs/card/act", {"id": cid, "동작": "방식", "방식": "구글"})
    for _ in range(40):
        card = next(x for x in call("/api/kbs/cards")[1]["카드"] if x["id"] == cid)
        if card.get("끝남") or card.get("상태") == "멈춤":
            break
        time.sleep(0.5)
    gst = call("/api/connect/state")[1]["구글"]
    check("[구글로 계속하기] → 가짜 구글 로그인 → 카드 '연결됨'", card.get("상태글") == "연결됨" and gst.get("연결") is True, f"{card.get('상태글')} / {gst}")
    check("계정은 가려서 보여 줌", "tester@example.com" not in json.dumps(gst, ensure_ascii=False) and "···@" in str(gst.get("계정")), str(gst.get("계정")))
    glog = open(GLOG, encoding="utf-8").read()
    check("구글에 청한 권한 = 내 일정만(calendar.events.owned) + PKCE", "calendar.events.owned" in glog and "S256" in glog and "calendar " not in glog.replace("calendar.events.owned", ""))
    blob = all_files_text(DATA)
    check("연결 열쇠·로그인 값이 사용자 자료 폴더에 평문으로 없음", "test-client-value" not in blob and '"R"' not in blob and "refresh_token" not in blob)
    said, _e = say("구글 연결 됐어?")
    check("연결 뒤 '됐어?' → '네'", said.startswith("네"), said[:60])
    time.sleep(1.0)
    hist = " ".join(str(e.get("text")) for e in call("/api/sync/history?n=60")[1]["줄"])
    check("로그인 성공이 대화에 한 줄로 남음(코드가 아는 사실)", "구글 캘린더가 연결됐어요" in hist)

    print("[4] 일정 읽기·막기")
    n0 = len(lines(SENT))
    said, _e = say("이번 주 일정 알려 줘")
    check("일정 읽기: 가짜 구글의 일정이 답에 나옴", SECRET_WORD in said, said[:120])
    check("내 PC AI 로는 일정이 감(막는 AI 가 아니므로)", any(SECRET_WORD in json.dumps(x, ensure_ascii=False) for x in lines(SENT)[n0:]))
    time.sleep(1.5)
    blob = all_files_text(DATA)
    check("대화 기록 파일에는 일정이 안 남음(그 줄은 자리만)", SECRET_WORD not in blob and "이 PC 에 남기지 않음" in blob and "이번 주 일정 알려 줘" in blob)
    c, r = call("/api/brains/save", {"종류": "로컬", "주소": f"http://127.0.0.1:{P_GEM}/v1", "모델": "gemini-fake", "이름": "막는 AI", "생각": True}, timeout=120)
    c2, r2 = call("/api/ui", {"두뇌": "막는 AI"})
    check("막아야 하는 AI(이름에 gemini)로 바꿈", r.get("ok") and r2.get("두뇌") == "막는 AI", str(r.get("오류") or ""))
    g0 = len(lines(SENT_GEM))
    said, _e = say("방금 뭐라고 했지")
    sent = lines(SENT_GEM)[g0:]
    check("문: 일정이 섞인 앞 대화가 막는 AI 로 안 나감", sent and all(SECRET_WORD not in json.dumps(x, ensure_ascii=False) for x in sent) and [m["role"] for m in sent[0]["messages"]] == ["system", "user"],
          str([m["role"] for m in sent[0]["messages"]]) if sent else "요청 없음")
    g0 = len(lines(SENT_GEM))
    k0 = open(GLOG, encoding="utf-8").read().count("GET")
    said, _e = say("내일 일정 알려 줘")
    sent = lines(SENT_GEM)[g0:]
    check("도구: 막는 AI 를 쓰는 동안은 일정을 아예 읽지 않음", open(GLOG, encoding="utf-8").read().count("GET") == k0 and SECRET_WORD not in said
          and all(SECRET_WORD not in json.dumps(x, ensure_ascii=False) for x in sent) and "막아 뒀어요" in said, said[:100])
    check("막는 AI 로 나간 모든 요청에 일정 0건", all(SECRET_WORD not in json.dumps(x, ensure_ascii=False) for x in lines(SENT_GEM)))
    call("/api/ui", {"두뇌": "시험 AI"})
    n0 = len(lines(SENT))
    say("고마워")
    sent = lines(SENT)[n0:]
    check("문이 끊은 뒤에는 문맥에도 옛 일정이 없음(새로 시작)", sent and SECRET_WORD not in json.dumps(sent[0], ensure_ascii=False))

    print("[5] 일정 넣기 — 확인 카드")
    said, _e = say("내일 2시에 가상 치과 일정 넣어 줘")
    cards = [c for c in call("/api/kbs/cards")[1]["카드"] if not c.get("끝남") and c.get("허락")]
    check("넣기 전에 확인 카드가 뜸(아직 안 넣음)", len(cards) == 1 and "넣음" not in open(GLOG, encoding="utf-8").read(), said[:100])
    if cards:
        c, r = call("/api/kbs/card/act", {"id": cards[0]["id"], "동작": "답", "허락": True})
        check("'네' → 구글에 들어감", "넣음 가상 치과" in open(GLOG, encoding="utf-8").read() and r["카드"]["상태글"] == "했어요", str(r.get("카드", {}).get("결과")))
    time.sleep(1.5)

    print("[6] 기억·끊기·남은 것")
    c, r = call("/api/memory/add", {"내용": "좋아하는 차는 보리차"})
    mem = call("/api/memory")[1]
    check("기억 넣기·보기", r.get("ok") and any("보리차" in f["내용"] for f in mem["지식"]))
    n0 = len(lines(SENT))
    say("내가 좋아하는 차 뭐야")
    check("기억이 AI 에게 주는 글에 들어감", "보리차" in lines(SENT)[n0]["messages"][0]["content"])
    said, _e = say("구글 연결 끊어 줘")
    check("'구글 연결 끊어 줘' → 끊김(사실 확인)", call("/api/connect/state")[1]["구글"]["연결"] is False and "REVOKE" in open(GLOG, encoding="utf-8").read(), said[:60])
    blob = all_files_text(DATA)
    check("끝난 뒤 사용자 자료 폴더에 일정·열쇠 평문 0건", SECRET_WORD not in blob and "test-client-value" not in blob)
    log = open(os.path.join(WORK, "body.log"), encoding="utf-8", errors="ignore").read()
    check("본체 기록에 오류(Traceback) 없음", "Traceback" not in log, str(log.count("Traceback")))
    check("본체 기록에 일정·사용자 말이 안 남음", SECRET_WORD not in log and "보리차" not in log and "오늘 기분 어때" not in log)
    c, r = call("/api/shutdown", {})
    check("화면의 끄기 요청으로 꺼짐", r.get("ok") is True)


try:
    main()
except Exception as ex:   # noqa: BLE001
    import traceback
    traceback.print_exc()
    check("시험이 끝까지 돎", False, f"{type(ex).__name__}: {ex}")
finally:
    time.sleep(1.5)
    for p in procs:           # 자기가 띄운 것만 끔
        if p.poll() is None:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else p.terminate()
bad = [r for r in results if not r[1]]
print(f"\n결과: {len(results) - len(bad)}/{len(results)} 통과" + ("" if not bad else " · 실패: " + ", ".join(b[0] for b in bad)))
print("작업 폴더:", WORK)
sys.exit(1 if bad else 0)
