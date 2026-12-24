"""AI 주소 찾기 시험 — 가짜 AI 서버(이 PC 127.0.0.1)만 씀. 다른 기기로 아무것도 보내지 않음.
  python 시험/test_주소찾기.py      (포트 29131~29136 · 자기가 띄운 것만 끔)
보는 것: 주소 글 읽기(IP 만 · IP:포트 · http://…/v1) · 포트가 없으면 그 주소 한 곳의 흔한 포트만 · 까닭 갈래(꺼짐·주소 틀림·닿지 않음·바깥 접속 안 받음·열쇠·AI 서버 아님·모델 없음)"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import 주소찾기 as J  # noqa: E402

P = {"보통": 29131, "열쇠": 29132, "모델없음": 29133, "서버아님": 29134, "빈포트": 29136}
procs = []


def start():
    for mode, port in P.items():
        if mode != "빈포트":
            procs.append(subprocess.Popen([sys.executable, "-X", "utf8", os.path.join(HERE, "가짜두뇌.py"), str(port), "", "fake-" + str(port), "" if mode == "보통" else mode],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    for _ in range(40):
        if all(J.닿는지("127.0.0.1", p, 0.3) == "열림" for m, p in P.items() if m != "빈포트"):
            return
        time.sleep(0.25)
    raise RuntimeError("가짜 서버가 안 켜짐")


def test_parse():
    for text, want in (("192.0.2.10", (True, None, True)), ("192.0.2.10:1234", (True, 1234, False)), ("http://192.0.2.10:1234/v1", (True, 1234, False)),
                       ("  192.0.2.10  ", (True, None, True)), ("http://192.0.2.10/v1", (True, None, True)), ("https://ai.example/v1", (True, None, False)),
                       ("localhost:8080/v1/chat/completions", (True, 8080, False)), ("my-pc", (True, None, True))):
        p = J.풀기(text)
        assert (p["ok"], p.get("port"), p.get("찾아봄")) == want, (text, p)
    assert J.풀기("localhost:8080/v1/chat/completions")["path"] == "/v1"
    for text, why in (("", "빈칸"), ("999.1.1.1", "주소틀림"), ("192.0.2", "주소틀림"), ("a b", "주소틀림"), ("ftp://x", "주소틀림"), ("id:pw@192.0.2.10", "주소틀림"), ("http://", "주소틀림")):
        p = J.풀기(text)
        assert not p["ok"] and p["까닭"] == why, (text, p)


def test_find_ip_only_checks_only_common_ports_of_that_host():
    os.environ["GUREUM_SCAN_PORTS"] = f"{P['빈포트']},{P['보통']},{P['모델없음']}"
    calls = []
    real = J.닿는지
    J.닿는지 = lambda h, p, timeout=1.5: (calls.append((h, p)), real(h, p, timeout))[1]
    try:
        r = J.찾기("127.0.0.1")
    finally:
        J.닿는지 = real
    assert r["ok"] and [c["주소"] for c in r["후보"]] == [f"http://127.0.0.1:{P['보통']}/v1"], r
    assert r["후보"][0]["모델"][0] == f"fake-{P['보통']}"
    assert r["후보"][0]["프로그램"] == "llama.cpp"      # 서버가 스스로 밝힌 값(포트로 짐작하지 않음)
    assert J.찾기("127.0.0.1", 건너뛸포트=P["보통"])["ok"] is False
    assert {h for h, _ in calls} == {"127.0.0.1"} and sorted(p for _, p in calls) == sorted([P["빈포트"], P["보통"], P["모델없음"]]), calls


def test_find_with_port_checks_one_place():
    calls = []
    real = J.닿는지
    J.닿는지 = lambda h, p, timeout=1.5: (calls.append((h, p)), real(h, p, timeout))[1]
    try:
        r = J.찾기(f"127.0.0.1:{P['보통']}")
        r2 = J.찾기(f"http://127.0.0.1:{P['보통']}/v1")
    finally:
        J.닿는지 = real
    assert r["ok"] and r2["ok"] and calls == [("127.0.0.1", P["보통"])] * 2, (r, calls)


def test_reasons_local():
    assert J.찾기(f"127.0.0.1:{P['빈포트']}")["까닭"] == "꺼짐"
    assert J.찾기(f"127.0.0.1:{P['열쇠']}")["까닭"] == "열쇠필요"
    assert J.찾기(f"127.0.0.1:{P['열쇠']}", "틀린열쇠")["까닭"] == "열쇠필요"
    assert J.찾기(f"127.0.0.1:{P['열쇠']}", "wrong-key")["까닭"] == "열쇠필요"
    ok = J.찾기(f"127.0.0.1:{P['열쇠']}", "gasang-yeolsoe")
    assert ok["ok"] and ok["후보"][0]["모델"], ok
    assert J.찾기(f"127.0.0.1:{P['모델없음']}")["까닭"] == "모델없음"
    assert J.찾기(f"127.0.0.1:{P['서버아님']}")["까닭"] == "서버아님"
    os.environ["GUREUM_SCAN_PORTS"] = f"{P['빈포트']}"
    assert J.찾기("127.0.0.1")["까닭"] == "꺼짐"
    for k in ("꺼짐", "열쇠필요", "모델없음", "서버아님", "바깥안받음", "닿지않음", "이름모름", "주소틀림", "대화길이"):
        assert J.말[k] and "\n" not in J.말[k], k


def test_reasons_other_pc():
    """다른 PC 인 경우의 갈래 — 실제로 다른 기기에 보내지 않고, 닿는지·이PC 를 바꿔 끼워 봄."""
    real, mine = J.닿는지, J.이PC
    J.이PC = lambda h: False
    try:
        for state, why in (("거절", "바깥안받음"), ("시간초과", "닿지않음"), ("이름모름", "이름모름")):
            J.닿는지 = lambda h, p, timeout=1.5, _s=state: _s
            r = J.찾기("192.0.2.10")
            assert r["까닭"] == why and r["이PC"] is False, (state, r)
            assert J.시험까닭("192.0.2.10:1234", {"오류": "연결이 안 돼요"})[0] == why, state
    finally:
        J.닿는지, J.이PC = real, mine
    assert J.시험까닭(f"127.0.0.1:{P['빈포트']}", {"오류": "연결이 안 돼요"})[0] == "꺼짐"
    assert J.시험까닭("127.0.0.1:1", {"코드": 401, "오류": "x"})[0] == "열쇠틀림"
    assert J.시험까닭("127.0.0.1:1", {"코드": 400, "오류": "오류(400): the request exceeds the available context size"})[0] == "대화길이"
    assert J.시험까닭("127.0.0.1:1", {"코드": 404, "오류": "x"})[0] == "서버아님"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    fails = 0
    try:
        start()
        for k, v in list(globals().items()):
            if k.startswith("test_"):
                try:
                    v()
                    print("통과", k)
                except AssertionError as ex:
                    fails += 1
                    print("실패", k, str(ex)[:600])
    finally:
        for p in procs:
            p.kill()
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
