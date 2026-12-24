"""작업 PC 준비 — 가짜 바깥일로 처음부터 끝까지(실제 설치·관리자 권한·다시 시작 없음).
  python -X utf8 시험/test_작업PC.py"""
import os
import sys
import atexit
import shutil
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def _임시(prefix):
    """시험이 쓰는 임시 폴더 — 시험이 끝나면 지운다(임시 폴더에 쌓이지 않게)."""
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


os.environ.setdefault("GUREUM_DATA", _임시(prefix="gureum_wp_"))

import 작업PC  # noqa: E402
from 가짜작업PC import 가짜바깥  # noqa: E402

N = 작업PC.이름


def 새(b, folder=None):
    p = 작업PC.준비(바깥=b, 폴더=folder or _임시(prefix="gureum_wp_"), log=lambda *_: None)
    p.기다림 = 0
    return p


def 돌림(p, fn, *a):
    r = fn(*a)
    p.기다리기(60)
    return r


def 지킴(b, 남의것=()):
    """어느 흐름에서든 지켜야 하는 것: 모든 배포판을 끄는 명령·기본값 바꾸기·업데이트 없음, 지우기·끄기·만들기는 구름 이름으로만, 남의 배포판 이름은 명령에 없음."""
    for a in b.명령:
        assert not {"--shutdown", "--set-default", "-s", "--update", "--set-version", "--set-default-version", "--export", "--mount"} & set(a), a
        if a[0] in ("--unregister", "--terminate", "--import", "--distribution"):
            assert a[1] == N, f"구름 이름이 아닌 배포판을 건드림: {a}"
        assert not any(x in a for x in 남의것), f"남의 배포판 이름이 명령에 있음: {a}"
    for a in b.관리자명령:
        assert a == ["--install", "--no-distribution"], f"관리자 권한으로는 이것만: {a}"
    assert not any(".wslconfig" in c for _u, c in b.안명령), "전역 설정은 건드리지 않음"


def test_success_when_wsl_already_on():
    b = 가짜바깥(wsl=True)
    p = 새(b)
    r = 돌림(p, p.시작, True, ["클로드"])
    st = p.상태()
    assert r["ok"] and st["단계"] == "끝" and not st["멈춤"], st
    assert b.관리자명령 == [] and b.다시시작부름 == 0, "이미 켜져 있으면 관리자 허용도 다시 시작도 없음"
    assert ["--import", N, p.디스크, p.s["이미지"], "--version", "2"] in b.명령
    assert "[automount]\nenabled=false" in b.wslconf and "[interop]\nenabled=false\nappendWindowsPath=false" in b.wslconf and "default=gureum" in b.wslconf
    cmds = " ; ".join(c for _u, c in b.안명령)
    assert "fonts-noto-cjk" in cmds and "dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb" in cmds
    assert "claude.ai/install.sh" in cmds and "chatgpt.com/codex" not in cmds, "고른 도구만 깜"
    assert [u for u, c in b.안명령 if "claude.ai" in c] == ["gureum"], "선택 도구는 관리자(root)가 아닌 사용자로"
    assert b.받은주소[0] == "https://releases.ubuntu.com/noble/SHA256SUMS" and b.받은주소[1].endswith("/ubuntu-24.04.5-wsl-amd64.wsl"), "목록에서 가장 새 WSL 용 파일"
    assert all(x["상태"] == "끝" for x in st["단계들"]) and st["원래WSL"] is True
    지킴(b)


def test_uac_refused_then_reboot_then_resume():
    b = 가짜바깥(wsl=False, 관리자="거절")
    folder = _임시(prefix="gureum_wp_")
    p = 새(b, folder)
    돌림(p, p.시작, True, [])
    assert p.상태()["멈춤"]["까닭"] == "관리자거절" and p.상태()["단계"] == "WSL켜기" and not [a for a in b.명령 if a[0] == "--import"]
    assert p.다시시작(True)["ok"] is False and b.다시시작부름 == 0, "다시 시작할 차례가 아니면 단추가 먹지 않음"
    b.관리자 = "허용"
    돌림(p, p.이어가기)
    assert p.상태()["멈춤"]["까닭"] == "재부팅" and len(b.관리자명령) == 2
    assert p.다시시작(None)["ok"] is False and b.다시시작부름 == 0, "확인 없이는 다시 시작하지 않음"
    # 구름을 껐다 켬(다시 시작은 아직 안 함) → 관리자 창을 또 띄우지 않고 다시 시작을 기다림
    p2 = 새(b, folder)
    돌림(p2, p2.이어가기)
    assert p2.상태()["멈춤"]["까닭"] == "재부팅" and len(b.관리자명령) == 2 and not p2.다시켜졌나()
    assert p2.다시시작(True)["ok"] is True and b.다시시작부름 == 1
    b.다시켜기()
    p3 = 새(b, folder)                                   # 다시 시작한 뒤 구름을 다시 엶
    assert p3.다시켜졌나() and p3.s["단계"] == "WSL켜기"
    돌림(p3, p3.이어가기)
    assert p3.상태()["단계"] == "끝" and len(b.관리자명령) == 2 and p3.상태()["원래WSL"] is False, p3.상태()
    지킴(b)


def test_reboot_but_feature_still_off():
    b = 가짜바깥(wsl=False)
    p = 새(b)
    돌림(p, p.시작, True, [])
    b.다시켜기()
    b.wsl_on = False
    돌림(p, p.이어가기)
    assert p.상태()["멈춤"]["까닭"] == "재부팅뒤실패"


def test_download_cut_and_install_cut_resume():
    b = 가짜바깥(wsl=True, 받기끊김=1, 깔기끊김="fonts-noto-cjk")
    p = 새(b)
    돌림(p, p.시작, True, [])
    m = p.상태()["멈춤"]
    assert m["까닭"] == "받기실패" and "이어서 받아요" in m["말"] and p.상태()["단계"] == "이미지받기"
    part = [f for f in os.listdir(os.path.join(p.폴더, "받은것")) if f.endswith(".받는중")]
    assert part, "받던 파일은 남겨 둠"
    돌림(p, p.이어가기)
    m = p.상태()["멈춤"]
    assert m["까닭"] == "깔기실패" and "한글 글꼴" in m["말"] and p.상태()["단계"] == "꾸러미", m
    돌림(p, p.이어가기)
    assert p.상태()["단계"] == "끝"
    assert len([a for a in b.명령 if a[0] == "--import"]) == 1, "이어 할 때 배포판을 다시 만들지 않음"
    지킴(b)


def test_bad_checksum_is_thrown_away():
    b = 가짜바깥(wsl=True, 틀린합=True)
    p = 새(b)
    돌림(p, p.시작, True, [])
    assert p.상태()["멈춤"]["까닭"] == "받은것다름" and not [f for f in os.listdir(os.path.join(p.폴더, "받은것")) if f.endswith(".wsl")]
    assert not [a for a in b.명령 if a[0] == "--import"]


def test_blocked_pcs_change_nothing():
    for kw, word, alt in (({"여유GB": 3}, "디스크 여유가 모자라요", None), ({"장치": "ARM64"}, "ARM", "전용크롬"), ({"가상화": False}, "가상화가 꺼져", "전용크롬"),
                          ({"빌드": 18363}, "옛 판", "전용크롬"), ({"메모리GB": 4}, "메모리가 모자라요", "전용크롬")):
        b = 가짜바깥(wsl=False, **kw)
        p = 새(b)
        r = 돌림(p, p.시작, True, [])
        assert r["ok"] is False and word in r["말"] and r["대신"] == alt, (kw, r)
        assert b.관리자명령 == [] and p.상태()["단계"] == "없음" and all(a[0] in ("--list", "--status") for a in b.명령), (kw, b.명령)
    b = 가짜바깥(wsl=True)
    p = 새(b)
    assert 돌림(p, p.시작, None, [])["ok"] is False and p.상태()["단계"] == "없음", "동의 없이는 시작하지 않음"


def test_existing_ubuntu_is_untouched():
    theirs = _임시(prefix="their_ubuntu_")
    b = 가짜바깥(wsl=True, 배포판={"Ubuntu": theirs, "Debian": theirs + "_d"})
    p = 새(b)
    c = p.검사()
    assert c["다른배포판"] == ["Ubuntu", "Debian"] and c["재부팅필요"] is False
    돌림(p, p.시작, True, [])
    assert p.상태()["단계"] == "끝" and list(b.배포판) == ["Ubuntu", "Debian", N] and b.배포판["Ubuntu"] == theirs
    지킴(b, 남의것=("Ubuntu", "Debian"))
    # 같은 이름이 이미 있는데 구름이 만든 것이 아닐 때 — 만들지도 지우지도 않음
    b2 = 가짜바깥(wsl=True, 배포판={N: theirs})
    p2 = 새(b2)
    돌림(p2, p2.시작, True, [])
    assert p2.상태()["멈춤"]["까닭"] == "같은이름" and not [a for a in b2.명령 if a[0] in ("--import", "--unregister", "--terminate")]
    assert p2.지우기_묻기()["ok"] is False and b2.배포판 == {N: theirs}


def test_delete_needs_exact_name_and_second_confirm():
    theirs = _임시(prefix="their_ubuntu_")
    b = 가짜바깥(wsl=True, 배포판={"Ubuntu": theirs})
    p = 새(b)
    돌림(p, p.시작, True, [])
    q = p.지우기_묻기()
    assert q["ok"] and q["대상"] == N and q["남는것"] == ["Ubuntu"] and N in q["말"]
    assert p.지우기_실행(q["토큰"])["ok"] is False, "첫 확인만으로는 지워지지 않음"
    for wrong in ("Ubuntu", "gureumwork", "", N + " 2"):
        assert p.지우기_이름(q["토큰"], wrong)["ok"] is False
    assert p.지우기_이름("틀린토큰", N)["ok"] is False and N in b.배포판
    r2 = p.지우기_이름(q["토큰"], N)
    assert r2["ok"] and "되돌릴 수 없어요" in r2["말"] and N in b.배포판, "이름을 맞게 적어도 아직 지우지 않음"
    done = p.지우기_실행(r2["토큰"])
    assert done["ok"] and list(b.배포판) == ["Ubuntu"] and not os.path.exists(p.디스크) and p.상태()["단계"] == "없음" and os.path.isdir(theirs)
    assert [a for a in b.명령 if a[0] == "--unregister"] == [["--unregister", N]] and b.관리자명령 == [], "WSL 자체는 지우지 않음"
    assert p.지우기_실행(r2["토큰"])["ok"] is False, "같은 확인으로 두 번은 안 됨"
    지킴(b, 남의것=("Ubuntu",))
    # 구름 폴더가 아닌 곳에 있으면 지우지 않음
    b3 = 가짜바깥(wsl=True)
    p3 = 새(b3)
    돌림(p3, p3.시작, True, [])
    b3.배포판[N] = theirs
    assert p3.지우기_묻기()["ok"] is False and N in b3.배포판


def test_reinstall_only_our_distro():
    b = 가짜바깥(wsl=True, 배포판={"Ubuntu": "x"})
    p = 새(b)
    돌림(p, p.시작, True, [])
    q = p.지우기_묻기(다시깔기=True)
    r2 = p.지우기_이름(q["토큰"], N)
    돌림(p, p.지우기_실행, r2["토큰"])
    assert p.상태()["단계"] == "끝" and len([a for a in b.명령 if a[0] == "--import"]) == 2 and list(b.배포판) == ["Ubuntu", N]
    assert len([u for u in b.받은주소 if u.endswith(".wsl")]) == 1, "받아 둔 우분투 파일은 다시 받지 않음"
    지킴(b, 남의것=("Ubuntu",))


def test_stall_restart_has_a_limit():
    b = 가짜바깥(wsl=True, 배포판={"Ubuntu": "x"})
    p = 새(b)
    돌림(p, p.시작, True, [])
    assert p.살피기() == {"ok": True, "다시켬": False}
    b.멈춤횟수 = 1
    r = p.살피기()
    assert r["ok"] and r["다시켬"] and b.명령[-2] == ["--terminate", N], b.명령[-3:]
    for _ in range(2):
        b.멈춤횟수 = 1
        assert p.살피기()["다시켬"] is True
    n = len([a for a in b.명령 if a[0] == "--terminate"])
    b.멈춤횟수 = 5
    r = p.살피기()
    assert r["ok"] is False and r["다시켬"] is False and "다시 깔기" in r["말"] and p.상태()["멈춤"]["까닭"] == "자꾸멈춤"
    assert len([a for a in b.명령 if a[0] == "--terminate"]) == n, "상한을 넘으면 더 껐다 켜지 않음"
    지킴(b, 남의것=("Ubuntu",))


def test_what_will_be_downloaded():
    b = 가짜바깥(wsl=False)
    p = 새(b)
    p.검사()
    g = p.받을것(("클로드", "코덱스"))
    names = [r["이름"] for r in g["목록"]]
    assert names[0].startswith("윈도우 리눅스 기능") and g["재부팅"] is True and any("Claude" in n for n in names) and any("Codex" in n for n in names)
    assert all(r["자리"] for r in g["목록"]) and g["아는합MB"] > 900
    b2 = 가짜바깥(wsl=True)
    p2 = 새(b2)
    p2.검사()
    g2 = p2.받을것(())
    assert not any("리눅스 기능" in r["이름"] or "Claude" in r["이름"] or "Codex" in r["이름"] for r in g2["목록"]) and g2["재부팅"] is False


def test_wsl_output_decoding():
    f = 작업PC.진짜바깥._글
    assert f("Linux용 하위\r\n".encode("utf-16-le")) == "Linux용 하위\n" and f("우분투\n".encode("utf-8")) == "우분투\n" and f(b"") == ""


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
                print("실패", k, str(ex)[:800])
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
