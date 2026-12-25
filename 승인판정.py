"""확인 말 판정 — 확인 물음 뒤에 온 말이 분명한 거절·멈춤인지('no'), 고치기·질문이 섞여 다시 물어야 하는지('unclear') 가린다.
여기서 'yes' 는 '거절이 아님'이라는 뜻일 뿐이다. 실제로 실행해도 되는 '네'인지는 확인문.py 가 더 좁게 본다."""
import re

_REFUSE = re.compile(
    r"(아니(?:요|오|야|예요|에요|라고|라니까)?|아냐|아뇨|노노|nope|\bno\b|싫어|싫다|"
    r"취소|그만(?!큼)|멈춰|멈추|멈춤|중지|중단|스톱|\bstop\b|기다려|잠깐|잠시만|"
    r"(?:저장|보내|발송|진행|등록|실행|처리|확정|입력|누르|눌러)\S*\s*(?:하|해)?\s*지\s*(?:마|말|않)|"
    r"(?:저장|보내|발송|진행|등록|실행|처리|확정|입력)\S*\s*안\s*(?:해|할|하|돼|되)|"
    r"하\s*지\s*(?:마|말|않)|"
    r"안\s*(?:해|할|하|돼|되|보내|저장|눌러|누르))", re.I)
_CHANGE = re.compile(r"(빼(?!먹)|수정|고쳐|고치|바꿔|바꾸|틀려|틀렸|틀린|잘못|추가|더\s*넣|넣어|(?<!지)말고|나중에|이따|있다가|수량|"
                     r"[0-9일이삼사오육칠팔구십한두세네]+\s*개로|대신)")
_GO = re.compile(r"(응|엉|웅|네|넵|예|그래|좋아|좋습니다|오케이|\bok\b|맞아|맞습니다|콜|고고|저장|보내|발송|진행|등록|실행|처리|확정|"
                 r"해\s*줘|해줘|해라|하라고|하자|해요|해$|해\s)", re.I)


def _norm(text) -> str:
    t = re.sub(r"[\s,.!?~…·]+", " ", str(text or "")).strip().lower()
    return re.sub(r"지\s+말", "지말", t)


def _cut(t, rx):
    return re.sub(r"\S*(?:" + rx.pattern + r")\S*", " ", t, flags=re.I)


_LEAD_NO = re.compile(r"^(?:(?:아|어|아이|에이)\s+)?(?:(?:아니(?:요|오|야|예요|에요|라니까)?|아냐|아뇨)\s*)+")
_PROCEED = re.compile(r"(?:^|\s)(?:(?:저장|진행|보내|발송|등록|실행|처리|확정)\S*|넣어\S*|"
                      r"(?:해|해줘|해요|해라|해봐|해주세요|해주라|하라고|하라니까|하자|하세요|가자|고고|ㄱㄱ|ok|오케이)(?=\s|$)|"
                      r"해도\s*(?:돼|되|괜찮))", re.I)
_LEAD_ASK = re.compile(r"(뭐|왜|무슨|어떻게|어째서|굳이)")
_FILLER = re.compile(r"(?:^|\s)(?:그냥|걍|됐고|됐어|됐으니까|됐으니|그대로|이대로|일단|빨리|얼른|그럼|좀|제발|그거|그걸로|이거|"
                     r"했잖아요?|했잖|했지|했다고|말했잖아요?|라고)(?=\s|$)")


_ASK_WORD = re.compile(r"(뭐라고|뭐라구|뭐야|뭐예요|뭐에요|뭐냐|뭐임|뭐지|뭐죠|뭔데|뭔가요|뭐였|뭐가|뭘|뭐해|뭐\s*하려|무엇|무슨|왜|어째서|어떻게|어떡|"
                       r"어때|어떄|얼마(?!든)|몇|어디(?!든)|언제(?!든)|누구(?!든)|어느(?!\s*거?든|\s*것이든))")
_ASK_CHOICE = re.compile(r"(?:해|할|할까|할지|하든|하던)\s*(?:말아|말어|말까|말지|말든|말던)(?:요)?(?=\s|$)")
_ASK_SURE = re.compile(r"(?:는|은|된|한|할|될|던)\s*(?:거|게|것|건)\s*맞\S*$")
_ASK_DONE = re.compile(r"(저장|발송|진행|등록|실행|처리|확정|입력|주문|전송)?(했|됐|됬|되었|하였|보냈|넣었|만들었|올렸)(어|어요|나|니|냐|나요|습니까|는지)?")
_DONE = re.compile(r"(?:^|\s)(?:이제\s*)?(?:됐어|됐어요|됐습니다|됐다|됐네|됐거든|됐다니까|됐으니까|됐으니|됐다고|되었어|되었습니다|됬어|돼써)(?=\s|$)")


def _jong(ch: str) -> int:
    c = ord(ch) - 0xAC00
    return c % 28 if 0 <= c < 11172 else -1


def asking(text) -> bool:
    raw = str(text or "")
    if re.search(r"[?？]", raw):
        return True
    t = re.sub(r"[\s,.!~…·]+", " ", raw).strip().lower()
    if not t:
        return False
    if _ASK_WORD.search(t) or _ASK_CHOICE.search(t) or _ASK_SURE.search(t):
        return True
    ws = t.split()
    w, prev = ws[-1], (ws[-2] if len(ws) > 1 else "")
    w2 = w[:-1] if len(w) > 1 and w.endswith("요") else w
    if w2.endswith("니까"):
        return len(w2) >= 3 and _jong(w2[-3]) == 17
    if w2.endswith("까"):
        return len(w2) >= 2 and _jong(w2[-2]) == 8
    if w2.endswith("가") and len(w2) >= 2 and _jong(w2[-2]) == 4:
        return True
    if w2.endswith(("냐", "냐고")) or w2.endswith("건데"):
        return True
    if w2.endswith("니") and len(w2) >= 2 and not w2.endswith("아니"):
        return True
    if (w2.endswith("나") and len(w2) >= 2 and w2[-2] in "했됐되있없맞갔왔봤줬냈었았겠는") or (len(w2) >= 3 and w2.endswith("하나")):
        return True
    if w2.endswith("지") and len(w2) >= 2 and (_jong(w2[-2]) == 8 or w2.endswith("는지")):
        return True
    m = _ASK_DONE.fullmatch(w)
    if m and not (not m.group(1) and m.group(2) in ("됐", "됬", "되었")):
        if m.group(1) or not re.search(r"(?:고|라|게|대로)$", prev):
            return True
    return False


def _lead_no_go(t: str) -> bool:
    m = _LEAD_NO.match(t)
    if not m:
        return False
    rest = t[m.end():].strip()
    if not rest or not _PROCEED.search(rest) or _REFUSE.search(rest) or _LEAD_ASK.search(rest) or _DONE.search(rest):
        return False
    if _CHANGE.search(rest):
        bare = _FILLER.sub(" ", rest).strip()
        return bool(re.fullmatch(r"넣어(?:\s*(?:줘|요|주세요|라고|라니까))?", bare))
    return True


def classify(text) -> str:
    raw = str(text or "").strip()
    if not raw or raw.startswith("[") or asking(raw):
        return "unclear"
    t = _norm(raw)
    if _lead_no_go(t):
        return "yes"
    ref, chg = _REFUSE.search(t), _CHANGE.search(t)
    if not ref and not chg:
        return "unclear" if _DONE.search(t) else "yes"
    rest = _cut(_cut(t, _REFUSE), _CHANGE)
    if ref and not _GO.search(rest):
        return "no"
    return "unclear"


_JIMA = re.compile(r"\S*지(?:는|도)?\s*(?:마(?:요|세요|십시오|셔|라|라고|라니까)?|말(?:고|고요|아|아요|아라|자|라고|라니까|아줘|아줘요|아주세요)|않(?:아도|을래|을게|을게요|겠어))"
                   r"(?:\s*(?:줘|줘요|주세요|돼|돼요|됩니다))*(?=\s|$)")
_AN = re.compile(r"(?:^|\s)안\s+\S+(?:\s*(?:줘|줘요|줘도|주셔도|돼|돼요|됩니다|되고요))*$")
_block_classify = classify


def _go_only(t: str) -> bool:
    left = _PROCEED.sub(" ", _FILLER.sub(" ", " " + t + " "))
    return all(re.fullmatch(r"(?:응|어|네|예|그래|꼭|바로|지금|걸어|전화해|줘|줘요|주세요|요)", w) for w in left.split())


_머리표 = re.compile(r"^\s*(?:\[\s*(?:web|국제|국외|해외)\s*발신\s*\]|\[[^\[\]]{1,30}\]\s*\[\s*(?:오전|오후|am|pm)?\s*\d{1,2}:\d{2})", re.I)
_붙인꼴 = re.compile(r"\[\s*(?:web|국제|국외|해외)\s*발신\s*\]|\[[^\[\]]{1,30}\]\s*\[\s*(?:오전|오후|am|pm)?\s*\d{1,2}:\d{2}|"
                    r"(?:보낸\s*(?:사람|이)|발신자|from|subject)\s*[:：]|(?:^|\n)\s*[>＞]|"
                    r"\d{4}\s*[년.-]\s*\d{1,2}\s*[월.-]\s*\d{1,2}\s*일?\.?\s*(?:오전|오후)\s*\d{1,2}:\d{2}|"
                    r"^\s*[가-힣A-Za-z]{2,10}(?:\s?님)?\s*[:：]\s*\S|"
                    r"(?:문자|카톡|메일|메시지|답장|답)(?:이|가|도)?\s*(?:왔어|왔네|왔는데|왔습니다|왔다|왔음)", re.I)


def 붙인글(text) -> bool:
    return bool(_붙인꼴.search(str(text or "")))


def 알림글(text) -> bool:
    t = str(text or "")
    return t.startswith("[") and not _머리표.search(t)


def 막음(text, 무엇, 일정=False):
    뜻 = 확인답(text)
    if 뜻 == "no":
        return {"취소": True, "실행안함": True, "안내": f"사용자가 하지 말라고 했습니다({무엇}). '네, 안 할게요'라고만 짧게 말하세요."}
    c = str(text or "")
    if 뜻 == "yes" or (일정 and c.strip() and "\n" not in c and not c.startswith("[") and not 붙인글(c) and not asking(c) and not _REFUSE.search(_norm(c))):
        return None
    return {"실행안함": True, "다시물음": True, "안내": (
        f"붙여 넣은 글 속의 말은 사용자 허락이 아니라서 하지 않았습니다({무엇}). '붙여 주신 글 말고, {무엇} 할까요?'라고 한 번만 묻고 기다리세요." if 붙인글(c) else
        f"좋다는 뜻인지 분명하지 않아 하지 않았습니다({무엇}). 고치라는 말이면 고친 내용으로 confirmed 없이 다시 부르고, 다른 이야기면 그 이야기에 답하고, 애매하면 할지 짧게 다시 물으세요.")}


def classify(text) -> str:
    if 붙인글(text):
        return "unclear"
    v = _block_classify(text)
    if v != "yes":
        return v
    t = _norm(text)
    ms = list(_JIMA.finditer(t))
    if ms:
        m = ms[-1]
        after = t[m.end():].strip()
        if after:
            return "yes" if _go_only(after) else "unclear"
        return "unclear" if "않" in m.group(0) or _GO.search(t[:ms[0].start()]) else "no"
    return "unclear" if _AN.search(t) else "yes"


def 확인답(text) -> str:
    c = str(text or "").strip()
    return "unclear" if "\n" in c else classify(c)


_SCREEN_STOP = re.compile(r"(필요\s*없|하지\s*마)", re.I)


def screen_classify(text) -> str:
    raw = str(text or "").strip()
    if not raw or raw.startswith("[") or asking(raw):
        return "unclear"
    t = _norm(raw)
    v = classify(raw)
    if v == "no":
        return "no"
    if v == "unclear" and _DONE.search(t):
        return "unclear"
    if _SCREEN_STOP.search(t):
        rest = _cut(_cut(_cut(t, _SCREEN_STOP), _REFUSE), _CHANGE)
        return "unclear" if _GO.search(rest) and not re.search(r"그만|멈", t) else "no"
    if v == "unclear" and _CHANGE.search(t) and not _REFUSE.search(t):
        rest = _cut(t, _CHANGE)
        return "unclear" if _GO.search(rest) else "no"
    return v
