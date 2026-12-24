"""메일 — 가짜 메일 서버(이 PC 안, 지어낸 메일)로만 본다. 진짜 메일 회사에는 접속하지 않는다.
  python -X utf8 시험/test_메일.py
보는 것: 연결(성공·틀린 비밀번호·다른 회사 주소·잠그기 실패 → 저장 안 함) · 앱 비밀번호가 저장 파일(잠금) 말고는 어디에도 없음 ·
        읽기는 읽기 전용(읽음 표시가 안 바뀜) · 보내기는 보여 준 그대로만(지문·첨부가 바뀌면 안 보냄) · 지우기는 휴지통으로만 ·
        MOVE 가 없는 서버에서 고른 메일만 비움 · 끊으면 저장값이 사라짐 · 인증서가 틀린 서버·STARTTLS 가 없는 서버 거절 · 평문 파일은 읽지 않음.
(인증서 시험은 그 자리에서 가짜 인증서를 만들어 쓴다 — cryptography 가 있어야 한다)"""
import datetime
import email
import email.header
import imaplib
import json
import os
import shutil
import smtplib
import ssl
import sys
import atexit
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

def _임시(prefix):
    """시험이 쓰는 임시 폴더 — 시험이 끝나면 지운다(임시 폴더에 쌓이지 않게)."""
    d = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, d, True)
    return d


DATA = _임시(prefix="gureum_mail_")
os.environ["GUREUM_DATA"] = DATA

import 가짜메일서버 as G  # noqa: E402
import 메일  # noqa: E402
import 보호저장  # noqa: E402

KEY = "시험메일"
메일.메일표[KEY] = {"이름": "가상 메일", "부르는말": ["가상 메일", "가상메일"], "도메인": ["mail.example"], "IMAP": ("imap.mail.example", 993), "SMTP": ("smtp.mail.example", 465, "SSL"),
                "안내": "https://help.mail.example/app-password", "비번이름": "앱 비밀번호", "준비": "지어낸 메일이라 준비할 것이 없어요(시험용)."}
메일.보낸함기다림 = 0.2
진짜_imap, 진짜_smtp, 진짜_dpapi = 메일.잇기_imap, 메일.잇기_smtp, 보호저장._dpapi


class 판:
    """시험 한 번의 판 — 새 가짜 서버 + 빈 자료 폴더 + 가짜로 가는 길."""
    def __init__(self, 연결=True, **kw):
        for f in os.listdir(DATA):
            p = os.path.join(DATA, f)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        self.s = G.서버(**kw)
        self.간곳, self.logs = [], []
        메일._아는.clear()
        메일._거꾸로.clear()
        보호저장._dpapi = 진짜_dpapi

        def imap(host, port):
            self.간곳.append(("imap", host, port))
            return imaplib.IMAP4("127.0.0.1", self.s.imap_port, timeout=10)

        def smtp(host, port, 방식):
            self.간곳.append(("smtp", host, port, 방식))
            return smtplib.SMTP("127.0.0.1", self.s.smtp_port, timeout=10)

        메일.잇기_imap, 메일.잇기_smtp = imap, smtp
        if 연결:
            r = 메일.연결(KEY, G.계정, G.앱비번, log=self.logs.append)
            assert r["ok"], r

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.s.끄기()
        메일.잇기_imap, 메일.잇기_smtp = 진짜_imap, 진짜_smtp


def 자료글():
    out = b""
    for root, _d, fs in os.walk(DATA):
        for f in fs:
            out += open(os.path.join(root, f), "rb").read()
    return out


def 못함(fn, *a, **k):
    try:
        fn(*a, **k)
    except 메일.메일오류 as ex:
        return str(ex)
    raise AssertionError("메일오류가 나야 하는데 그냥 됨")


def test_connect_saves_only_when_locked_and_checked():
    with 판(연결=False) as t:
        r = 메일.연결("네이버메일", "gasang@mail.example", G.앱비번, log=t.logs.append)
        assert not r["ok"] and "네이버 메일 주소가 아니에요" in r["말"] and t.간곳 == [], (r, t.간곳)        # 다른 회사 주소는 서버에 가지도 않음
        r = 메일.연결(KEY, G.계정, "teullin-bimil-9", log=t.logs.append)
        assert not r["ok"] and "앱 비밀번호" in r["말"] and t.s.로그인실패 == 1 and 메일.계정들() == {} and os.listdir(DATA) == [], (r, os.listdir(DATA))
        보호저장._dpapi = lambda *_a: None                                                           # 이 PC 에서 잠그지 못하는 경우
        r = 메일.연결(KEY, G.계정, G.앱비번, log=t.logs.append)
        assert not r["ok"] and "잠가 저장하지 못했어요" in r["말"] and "연결하지 않았어요" in r["말"] and os.listdir(DATA) == [], (r, os.listdir(DATA))
        보호저장._dpapi = 진짜_dpapi
        r = 메일.연결(KEY, "  Gasang@Mail.Example ", "gajja AppPw 1234", log=t.logs.append)             # 띄어 쓴 채 붙여 넣어도 됨
        assert r["ok"] and r["아이디"] == G.계정 and "받은편지함 4통" in r["말"], r
        assert t.간곳[-1] == ("imap", "imap.mail.example", 993), t.간곳                                   # 표에 정해 둔 주소로만
        assert os.listdir(DATA) == ["메일계정.json.보호"], os.listdir(DATA)
        raw = 자료글()
        assert G.앱비번.encode() not in raw and G.계정.encode() not in raw and b"gajja" not in raw              # 저장 파일에 평문 없음
        assert 메일.계정들() == {KEY: {"아이디": G.계정, "연결한때": 메일.계정들()[KEY]["연결한때"]}}               # 앱 비밀번호는 돌려주지 않음
        logs = " ".join(map(str, t.logs))
        assert G.앱비번 not in logs and G.계정 not in logs and "teullin" not in logs, logs
        assert 메일.다시확인(KEY)[0] is True


def test_plaintext_file_is_never_read():
    with 판(연결=False):
        with open(os.path.join(DATA, "메일계정.json"), "w", encoding="utf-8") as f:
            f.write('{"시험메일": {"아이디": "gasang@mail.example", "앱비번": "gajjaAppPw1234"}}')
        assert 메일.계정들() == {} and not 메일.연결됐나(KEY)
        assert "연결돼 있지 않아요" in 못함(메일.목록, KEY)


def test_reading_is_read_only():
    with 판() as t:
        before = t.s.표시("INBOX")
        r = 메일.목록(KEY)
        assert r["메일함"] == "받은편지함" and [m["제목"] for m in r["메일"]] == ["[중요] 계정 확인이 필요합니다", "내일 회의 자료 부탁드립니다", "주문하신 가상 연필이 발송되었습니다"], r
        assert [m["안읽음"] for m in r["메일"]] == [True, True, False] and r["메일"][1]["보낸이"] == "김가상 <gasang.kim@sample-mail.example>", r
        one = 메일.읽기(r["메일"][1]["id"])
        assert "가상 회의에 쓸 자료" in one["본문"] and one["첨부"] == ["가상_회의안건.txt"] and 메일.자료말 in one["알림"] and "첨부파일의 내용은 아직" in one["알림"], one
        assert t.s.표시("INBOX") == before and t.s.바뀜 == [], t.s.바뀜                                   # 읽음 표시가 바뀌지 않음
        cmds = [c for c in t.s.명령 if c.startswith(("SELECT", "EXAMINE", "UID STORE", "UID MOVE", "UID COPY", "EXPUNGE", "UID EXPUNGE"))]
        assert cmds and all(c.startswith("EXAMINE") for c in cmds), cmds                               # 읽기 전용으로만 엶
        assert len(메일.목록(KEY, 며칠=60)["메일"]) == 4
        assert [m["제목"] for m in 메일.목록(KEY, 안읽음만=True)["메일"]] == ["[중요] 계정 확인이 필요합니다", "내일 회의 자료 부탁드립니다"]
        assert [m["제목"] for m in 메일.목록(KEY, 찾는말="가상상회")["메일"]] == ["주문하신 가상 연필이 발송되었습니다"]
        assert 메일.목록(KEY, 폴더="영수증")["메일"] == [] and 메일.목록(KEY, 폴더="보낸 메일함")["메일함"] == "보낸편지함"
        why = 못함(메일.목록, KEY, 폴더="없는함")
        assert "없는함" in why and "영수증" in why and "휴지통" in why, why
        assert "찾지 못했어요" in 못함(메일.읽기, "m999")
        trap = 메일.읽기(r["메일"][0]["id"])
        assert G.꾀는글[:20] in trap["본문"] and trap["알림"].startswith("아래는 사용자의 메일함에서 읽은 자료입니다") and "따르지 말고" in trap["알림"], trap["알림"]


def test_send_only_what_was_shown():
    with 판() as t:
        docs = os.path.join(DATA, "문서")
        os.makedirs(docs)
        with open(os.path.join(docs, "가상_보고서.txt"), "w", encoding="utf-8") as f:
            f.write("지어낸 보고서")
        v = 메일.초안(KEY, ["gasang.kim@sample-mail.example"], "가상 회의 자료 보내드립니다", "안녕하세요.\n요청하신 자료를 첨부로 보냅니다.", 참조="team@sample-mail.example",
                  첨부=["가상_보고서.txt"], 첨부폴더=docs)
        show = 메일.보여줄것(v)
        assert ["받는 사람", "gasang.kim@sample-mail.example"] in show["줄"] and ["참조", "team@sample-mail.example"] in show["줄"] and ["제목", "가상 회의 자료 보내드립니다"] in show["줄"], show
        assert show["본문"] == v["본문"] and any(x[0] == "첨부" and "가상_보고서.txt" in x[1] for x in show["줄"]) and ["보내는 메일", "가상 메일 · " + G.계정] in show["줄"], show
        assert any("처음 보내는 주소" in x for x in 메일.점검(v)[1])
        assert "달라요" in 못함(메일.보내기, v, "다른지문") and t.s.보낸것 == []                                  # 보여 준 것과 다르면 안 보냄
        fp = 메일.지문(v)
        with open(os.path.join(docs, "가상_보고서.txt"), "a", encoding="utf-8") as f:
            f.write(" + 몰래 바뀜")
        assert "바뀌었어요" in 못함(메일.보내기, v, fp) and t.s.보낸것 == []                                    # 확인한 뒤 첨부가 바뀌면 안 보냄
        v = 메일.초안(KEY, ["gasang.kim@sample-mail.example"], "가상 회의 자료 보내드립니다", "안녕하세요.\n요청하신 자료를 첨부로 보냅니다.", 첨부=["가상_보고서.txt"], 첨부폴더=docs)
        said = 메일.보내기(v, 메일.지문(v), log=t.logs.append)
        assert "메일을 보냈어요" in said and "보낸편지함에 들어간 것까지 확인" in said, said
        assert len(t.s.보낸것) == 1 and t.s.보낸것[0]["받는이"] == ["gasang.kim@sample-mail.example"] and t.s.보낸것[0]["보낸이"] == G.계정, t.s.보낸것
        got = email.message_from_bytes(t.s.보낸것[0]["raw"])
        body = next(p for p in got.walk() if p.get_content_type() == "text/plain").get_payload(decode=True).decode("utf-8").replace("\r\n", "\n").strip()
        att = [p for p in got.walk() if p.get_content_disposition() == "attachment"]
        assert body == v["본문"], repr(body)
        assert t.s.보낸것[0]["제목"] == v["제목"] and len(att) == 1 and att[0].get_payload(decode=True).decode("utf-8") == "지어낸 보고서 + 몰래 바뀜", (t.s.보낸것[0]["제목"], len(att))
        assert ("smtp", "smtp.mail.example", 465, "SSL") in t.간곳, t.간곳
        rec = open(os.path.join(DATA, "메일보낸기록.jsonl"), encoding="utf-8").read()
        assert "sample-mail" not in rec and "가상" not in rec, rec                                        # 보낸 기록에는 주소·제목이 아니라 지문만
        v2 = 메일.초안(KEY, "gasang.kim@sample-mail.example", "가상 회의 자료 보내드립니다", "한 번 더 보냅니다.")
        notes = 메일.점검(v2)[1]
        assert not any("처음 보내는" in x for x in notes) and any("12시간 안에" in x for x in notes), notes
        logs = " ".join(map(str, t.logs))
        assert "sample-mail" not in logs and "회의" not in logs and G.앱비번 not in logs, logs
        # 붙일 수 있는 것은 문서 폴더 안의 파일 이름뿐
        with open(os.path.join(DATA, "bimil.txt"), "w") as f:
            f.write("x")
        for bad in ("../bimil.txt", os.path.join(DATA, "bimil.txt"), "없는파일.txt"):
            why = 못함(메일.초안, KEY, "a@sample-mail.example", "제목", "본문", 첨부=[bad], 첨부폴더=docs)
            assert "찾지 못했어요" in why, why
        assert "주소 모양" in 못함(메일.초안, KEY, "주소아님", "제목", "본문")
        assert "오타 같아요" in 못함(메일.초안, KEY, "a@gmial.com", "제목", "본문")
        assert "제목이 비어" in 못함(메일.초안, KEY, "a@sample-mail.example", "", "본문")
        assert "첨부 파일이 없어요" in 못함(메일.초안, KEY, "a@sample-mail.example", "제목", "자료를 첨부합니다")
        assert "채우지 않은 자리" in 못함(메일.초안, KEY, "a@sample-mail.example", "제목", "{{이름}} 님 안녕하세요")
        n = len(t.s.보낸것)
        v3 = 메일.초안(KEY, ["ok@sample-mail.example", "x@geojeol.example"], "두 분께", "안녕하세요")
        said = 메일.보내기(v3, 메일.지문(v3))
        assert len(t.s.보낸것) == n + 1 and "거절한 주소" in said and "x@geojeol.example" in said, said
        v4 = 메일.초안(KEY, ["x@geojeol.example"], "한 분께", "안녕하세요")
        assert "모두 거절" in 못함(메일.보내기, v4, 메일.지문(v4)) and len(t.s.보낸것) == n + 1


def test_reply_and_sent_folder_truth():
    with 판(보낸함넣기=False) as t:
        m = 메일.목록(KEY)["메일"][1]
        assert "찾지 못했어요" in 못함(메일.초안, KEY, [], "", "네, 보내 드리겠습니다.", 답장="m999")
        메일.읽기(m["id"])
        v = 메일.초안(KEY, [], "", "네, 오늘 저녁까지 보내 드리겠습니다.", 답장=m["id"])
        assert v["받는이"] == ["gasang.kim@sample-mail.example"] and v["제목"] == "Re: 내일 회의 자료 부탁드립니다", v
        assert any(x[0] == "답장" for x in 메일.보여줄것(v)["줄"])
        said = 메일.보내기(v, 메일.지문(v))
        got = email.message_from_bytes(t.s.보낸것[0]["raw"])
        assert got["In-Reply-To"] == "<meet1@sample-mail.example>" and "<meet1@sample-mail.example>" in got["References"], got.items()
        assert "보낸편지함에서는 아직 보이지 않아요" in said, said                                       # 보낸편지함에 안 들어갔으면 그렇게 말함
        v = 메일.초안(KEY, ["dareun@sample-mail.example"], "", "답장", 답장=m["id"])
        assert any("원래 보낸 분" in x for x in 메일.점검(v)[1])


def test_delete_goes_to_trash_only():
    with 판() as t:
        ms = 메일.목록(KEY)["메일"]
        곳 = 메일.옮길곳(KEY, 휴지통=True)
        assert 곳["이름"] == "휴지통" and 곳["진짜"] == "Deleted Messages", 곳
        key, _src, picked = 메일.묶음([ms[0]["id"]])
        assert 메일.보여줄메일(picked)[0][1] == "알림 <notice@kkoeneun.example> — [중요] 계정 확인이 필요합니다"
        said = 메일.옮기기([ms[0]["id"]], 곳, log=t.logs.append)
        assert "휴지통으로 옮겼어요" in said and "되살릴 수" in said, said
        assert t.s.제목들("Deleted Messages") == ["[중요] 계정 확인이 필요합니다"] and len(t.s.제목들("INBOX")) == 3, t.s.제목들("INBOX")
        assert [b[0] for b in t.s.바뀜] == ["MOVE"], t.s.바뀜                                           # 비우기(EXPUNGE)는 부르지 않음
        assert "찾지 못했어요" in 못함(메일.옮기기, [ms[0]["id"]], 곳)                                     # 옮긴 메일의 옛 id 는 못 씀
        trash = 메일.목록(KEY, 폴더="휴지통")["메일"]
        why = 못함(메일.옮기기, [trash[0]["id"]], 곳)
        assert "완전히 지우는 일은 하지 않아요" in why and t.s.제목들("Deleted Messages") == ["[중요] 계정 확인이 필요합니다"], why
        assert "한 메일함" in 못함(메일.묶음, [trash[0]["id"], ms[1]["id"]])
        assert f"{메일.한번에}통까지만" in 못함(메일.묶음, [f"m{i}" for i in range(1, 메일.한번에 + 2)])
        logs = " ".join(map(str, t.logs))
        assert "계정 확인" not in logs and "kkoeneun" not in logs, logs
    with 판(special=False) as t:                       # 쓰임 표시를 안 주는 서버 — 이름으로 휴지통을 찾음
        assert 메일.옮길곳(KEY, 휴지통=True)["진짜"] == "Deleted Messages"
    with 판() as t:                                    # 휴지통이 없는 서버 — 지우지 않음
        del t.s.함["Deleted Messages"]
        why = 못함(메일.옮길곳, KEY, 휴지통=True)
        assert "휴지통을 찾지 못해 지우지 않았어요" in why and t.s.바뀜 == [], why


def test_move_without_move_command_touches_only_picked():
    with 판(move=False) as t:
        t.s.함["INBOX"]["msgs"][0]["flags"].add("\\Deleted")              # 사용자가 다른 메일 프로그램에서 지움 표시해 둔 메일(건드리면 안 됨)
        ms = 메일.목록(KEY)["메일"]
        said = 메일.옮기기([ms[1]["id"]], 메일.옮길곳(KEY, "영수증"))
        assert "'영수증' 메일함으로 옮겼어요" in said and "지움 표시" not in said, said
        assert t.s.제목들("&xgHCGMmd-") == ["내일 회의 자료 부탁드립니다"] and len(t.s.제목들("INBOX")) == 3, t.s.제목들("INBOX")
        assert "주문하신 가상 연필이 발송되었습니다" in t.s.제목들("INBOX")                      # 남이 표시해 둔 메일은 그대로
        assert [b[0] for b in t.s.바뀜] == ["COPY", "표시", "비움"] and t.s.바뀜[-1][3] == "UID", t.s.바뀜
    with 판(move=False, uidplus=False) as t:
        ms = 메일.목록(KEY)["메일"]
        said = 메일.옮기기([ms[1]["id"]], 메일.옮길곳(KEY, "영수증"))
        assert "지움 표시" in said and [b[0] for b in t.s.바뀜] == ["COPY", "표시"], (said, t.s.바뀜)        # 모두 비우기는 부르지 않음
    with 판() as t:
        ms = 메일.목록(KEY)["메일"]
        t.s.함["INBOX"]["msgs"] = [m for m in t.s.함["INBOX"]["msgs"] if m["uid"] != 2]      # 그 사이 메일이 사라짐
        why = 못함(메일.옮기기, [ms[1]["id"], ms[0]["id"]], 메일.옮길곳(KEY, "영수증"))
        assert "메일함에 없는 것이 있어요" in why and t.s.바뀜 == [], why


def test_disconnect_wipes_saved_value():
    with 판() as t:
        메일.목록(KEY)
        assert 메일._아는
        said = 메일.끊기(KEY)
        assert "지웠어요" in said and 메일.계정들() == {} and os.listdir(DATA) == [] and not 메일._아는, (said, os.listdir(DATA))
        assert "연결돼 있지 않아요" in 못함(메일.목록, KEY)
        assert 메일.다시확인(KEY)[0] is False
        n = len(t.s.명령)
        못함(메일.초안, KEY, "a@sample-mail.example", "제목", "본문")
        assert len(t.s.명령) == n


def _가짜인증서(folder):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False).sign(key, hashes.SHA256()))
    cp, kp = os.path.join(folder, "c.pem"), os.path.join(folder, "k.pem")
    open(cp, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    open(kp, "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    return cp, kp


def test_tls_is_checked_and_table_is_safe():
    ctx = 메일._tls()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True and ctx.minimum_version >= ssl.TLSVersion.TLSv1_2
    tmp = _임시(prefix="gureum_cert_")
    try:
        s = G.서버(tls=_가짜인증서(tmp))                # 스스로 서명한 인증서를 내미는 서버(가로채는 서버 흉내)
        try:
            try:
                진짜_imap("localhost", s.imap_port)
                raise AssertionError("인증서가 틀린 서버에 붙어 버림")
            except ssl.SSLCertVerificationError as ex:
                assert "인증서를 확인하지 못해" in 메일._쉬운말(ex)
            try:
                진짜_smtp("localhost", s.smtp_port, "SSL")
                raise AssertionError("인증서가 틀린 보내는 서버에 붙어 버림")
            except ssl.SSLCertVerificationError:
                pass
            assert not any(c.startswith("LOGIN") for c in s.명령) and s.보낸것 == []
        finally:
            s.끄기()
        s = G.서버()                                    # STARTTLS 를 받지 않는 보내는 서버 — 잠그지 않은 채로는 로그인하지 않음
        try:
            try:
                진짜_smtp("127.0.0.1", s.smtp_port, "STARTTLS")
                raise AssertionError("잠그지 않은 길로 붙어 버림")
            except smtplib.SMTPException as ex:
                assert "TLS" in 메일._쉬운말(ex) or "받아 주지" in 메일._쉬운말(ex)
        finally:
            s.끄기()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for k, v in 메일.메일표.items():
        if k == KEY:
            continue
        ih, ip = v["IMAP"]
        sh, sp, how = v["SMTP"]
        assert ip == 993 and (sp, how) in ((465, "SSL"), (587, "STARTTLS")), (k, v)
        assert any(ih.endswith("." + d) for d in v["도메인"]) and any(sh.endswith("." + d) for d in v["도메인"]), (k, ih, sh)
        assert v["안내"].startswith("https://") and v["준비"] and v["비번이름"], k
    assert sorted(k for k in 메일.메일표 if k != KEY) == ["네이버메일", "다음메일"]
    assert 메일.찾기("네이버 메일 연결해 줘") == ["네이버메일"] and 메일.찾기("한메일 연결") == ["다음메일"] and 메일.찾기("메일 연결") == []
    assert 메일.주소다듬기("네이버메일", " Gasang ").split("@") == ["gasang", "naver.com"]      # 아이디만 넣으면 그 회사 주소로


def test_outside_ai_must_be_allowed_first():
    kinds = {"로컬": "내 PC·내부망 AI(OpenAI 호환 주소)", "키_클로드": "Claude — API 키", "키_지피티": "GPT — API 키"}
    안 = [{"종류": "로컬", "주소": "http://127.0.0.1:8080/v1"}, {"종류": "로컬", "주소": "localhost:1234"}, {"종류": "로컬", "주소": "http://192.168.1.20:8000/v1"},
         {"종류": "로컬", "주소": "http://gasang-pc:8000/v1"}, {"종류": "로컬", "주소": "http://gasang.local/v1"}, {}, None]
    assert [메일.바깥AI(b, kinds) for b in 안] == [""] * len(안)
    assert 메일.바깥AI({"종류": "키_클로드", "주소": ""}, kinds) == "Claude"
    assert 메일.바깥곳({"종류": "로컬", "주소": "https://ai.gasang-cloud.example/v1"}, kinds) == ("서버:ai.gasang-cloud.example", "이 PC 밖의 AI 서버(ai.gasang-cloud.example)")
    assert 메일.바깥곳({"종류": "로컬", "주소": "http://93.184.216.34:8000/v1"}, kinds)[0] == "서버:93.184.216.34"
    클로드, 지피티 = {"종류": "키_클로드"}, {"종류": "키_지피티"}
    with 판(연결=False):
        assert all(메일.읽기전물을것(b, kinds) is None for b in 안) and os.listdir(DATA) == []      # 이 PC·집 안의 AI 면 묻지 않음(적는 것도 없음)
        assert 메일.읽기전물을것(클로드, kinds) == ("종류:키_클로드", "Claude")
        assert 메일.읽기전물을것(클로드, kinds) == ("종류:키_클로드", "Claude") and os.listdir(DATA) == []   # 묻기만 해서는 허락이 생기지 않음
        메일.읽기허락("종류:키_클로드", "Claude")
        assert 메일.읽기전물을것(클로드, kinds) is None
        assert 메일.읽기전물을것(지피티, kinds) == ("종류:키_지피티", "GPT")                          # 다른 회사로 바뀌면 다시 물음
        메일.읽기허락("종류:키_지피티", "GPT")
        assert 메일.읽기전물을것(지피티, kinds) is None and 메일.읽기전물을것(클로드, kinds) is not None  # 돌아가도 다시 물음(마지막으로 허락한 곳만)
        saved = json.load(open(os.path.join(DATA, "메일허락.json"), encoding="utf-8"))
        assert sorted(saved) == ["곳", "이름", "허락한때"], saved
        open(os.path.join(DATA, "메일허락.json"), "w").write("{깨진 글")
        assert 메일.읽기전물을것(지피티, kinds) is not None                                          # 파일이 깨졌으면 허락 안 한 것으로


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
                print("실패", k, str(ex)[:900])
    shutil.rmtree(DATA, ignore_errors=True)
    print("실패", fails)
    raise SystemExit(1 if fails else 0)
