import json
import os
import re
import secrets
import threading
import time
import urllib.parse

import 자리

FILE = os.path.join(자리.데이터(), "내두뇌.json")
KEYFILE = os.path.join(자리.데이터(), "비밀", "내두뇌_열쇠.json")
_LOCK = threading.Lock()
KINDS = {
    "로컬": "내 PC·내부망 AI(OpenAI 호환 주소)",
    "키_클로드": "Claude — API 키",
    "키_지피티": "OpenAI GPT — API 키",
    "키_제미나이": "Google Gemini — API 키",
}
SUB = {}
KEYBASE = {"키_클로드": "https://api.anthropic.com/v1", "키_지피티": "https://api.openai.com/v1",
           "키_제미나이": "https://generativelanguage.googleapis.com/v1beta/openai"}
THINK_TRY = {
    "로컬": [{"chat_template_kwargs": {"enable_thinking": True, "thinking": True, "reasoning_effort": "xhigh"}},
             {"chat_template_kwargs": {"enable_thinking": True, "thinking": True}}, {}],
    "키_클로드": [{"thinking": {"type": "adaptive"}, "output_config": {"effort": "max"}}, {"thinking": {"type": "adaptive"}}, {}],
    "키_지피티": [{"reasoning_effort": "xhigh"}, {"reasoning_effort": "high"}, {}],
    "키_제미나이": [{"reasoning_effort": "high"}, {}],
}
THINK_OFF = {"로컬": {"chat_template_kwargs": {"enable_thinking": False, "thinking": False}}}
TEST_Q = [{"role": "system", "content": "짧게 한국어로 답하세요."}, {"role": "user", "content": "연결 시험이에요. '안녕하세요'라고 한 문장으로 인사해 주세요."}]
TEST_TOOL = [{"type": "function", "function": {"name": "get_time", "description": "지금 시각", "parameters": {"type": "object", "properties": {}}}}]
본체포트 = {"값": 0}
공개판 = {"막기": []}
약관끔 = {}
공개판_기본막기 = []
공개판_까닭 = "이 판에서는 쓸 수 없는 연결이에요."


def _read():
    try:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {"목록": []}
    except FileNotFoundError:
        return {"목록": []}
    except ValueError:
        return {"목록": [], "깨짐": True}


def _write(d):
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, FILE)


_CACHE = {"mt": None, "d": None}


def 목록():
    """(상태 화면이 자주 부르므로 파일이 바뀌었을 때만 다시 읽음)"""
    try:
        mt = os.path.getmtime(FILE)
    except OSError:
        mt = None
    if mt is None or _CACHE["mt"] != mt or _CACHE["d"] is None:
        _CACHE["d"] = [e for e in (_read().get("목록") or []) if isinstance(e, dict) and e.get("id") and e.get("이름")]
        _CACHE["mt"] = mt
    return [dict(e) for e in _CACHE["d"]]


def 찾기(eid):
    return next((e for e in 목록() if e["id"] == eid), None)


def _keys():
    try:
        import 보호저장
        d = 보호저장.읽기(KEYFILE)
        return d if isinstance(d, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception:
        return {}


def _keys_write(d):
    import 보호저장
    os.makedirs(os.path.dirname(KEYFILE), exist_ok=True)
    return 보호저장.쓰기(KEYFILE, d)


def 열쇠(eid):
    return str(_keys().get(str(eid or "")) or "")


def 가림(k):
    k = str(k or "")
    return "" if not k else ("••••" + k[-4:] if len(k) > 8 else "••••")


def 이름확인(name, builtin, eid=None):
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:24]
    if not name:
        return None, "이름을 넣어 주세요."
    if re.search(r"[<>\"'`\\]", name):
        return None, "이름에 < > 따옴표 \\ 는 못 써요."
    if name in builtin:
        return None, f"'{name}' 은 기본 모델 이름이라 못 써요. 다른 이름을 지어 주세요."
    if any(e["이름"] == name and e["id"] != eid for e in 목록()):
        return None, f"'{name}' 이름이 이미 있어요."
    return name, ""


def 저장(ent, key=None, builtin=()):
    """ent = 시험을 거친 항목(dict). key: None=그대로 · ''=지움 · 값=새 열쇠. → (항목, 오류)"""
    with _LOCK:
        d = _read()
        xs = [e for e in (d.get("목록") or []) if isinstance(e, dict)]
        eid = ent.get("id") or secrets.token_hex(4)
        name, err = 이름확인(ent.get("이름"), builtin, eid)
        if err:
            return None, err
        kind = ent.get("종류")
        if kind not in KINDS:
            return None, "모르는 종류"
        keep = ("주소", "모델", "생각", "추가", "생각표시", "도구", "온도빼기", "최대토큰칸", "문맥", "시험", "스트리밍")
        new = {"id": eid, "이름": name, "종류": kind, **{k: ent.get(k) for k in keep if k in ent},
               "만듦": next((e.get("만듦") for e in xs if e.get("id") == eid), None) or time.strftime("%Y-%m-%d %H:%M"),
               "고침": time.strftime("%Y-%m-%d %H:%M")}
        old = next((e for e in xs if e.get("id") == eid), None) or {}
        xs = [e for e in xs if e.get("id") != eid] + [new]
        d["목록"] = xs
        if key is not None:
            ks = _keys()
            if key:
                ks[eid] = str(key)
            else:
                ks.pop(eid, None)
            how = _keys_write(ks)
            if how != "보호":
                return None, "열쇠를 잠가 저장하지 못했어요(평문 저장은 안 함)."
            new["열쇠있음"] = bool(key)
        else:
            new["열쇠있음"] = bool(old.get("열쇠있음"))
        _write(d)
        _CACHE["mt"] = None
        return new, ""


def 지우기(eid):
    with _LOCK:
        d = _read()
        xs = [e for e in (d.get("목록") or []) if isinstance(e, dict)]
        hit = [e for e in xs if e.get("id") == eid]
        d["목록"] = [e for e in xs if e.get("id") != eid]
        _write(d)
        _CACHE["mt"] = None
        ks = _keys()
        if eid in ks:
            ks.pop(eid)
            _keys_write(ks)
        return hit[0] if hit else None


def 주소맞추기(addr):
    """'localhost:8080' · 'http://x:1234' · '…/v1/chat/completions' → 'http://…/v1'. 경로가 따로 있으면(…/v1beta/openai) 그대로."""
    s = str(addr or "").strip().strip('"').strip()
    if not s:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", s):
        s = "http://" + s
    u = urllib.parse.urlsplit(s)
    if u.scheme not in ("http", "https") or not u.hostname:
        return ""
    path = re.sub(r"/+$", "", u.path or "")
    path = re.sub(r"/(chat/completions|completions|models)$", "", path)
    if path in ("", "/", "/api"):
        path = "/v1"
    return urllib.parse.urlunsplit((u.scheme, u.netloc, path, "", ""))


def 주소(ent):
    k = ent.get("종류")
    if k in SUB:
        return f"http://127.0.0.1:{int(본체포트['값'])}/api/subbrain/{SUB[k]}/v1"
    if k in KEYBASE:
        return KEYBASE[k]
    return 주소맞추기(ent.get("주소"))


def 머리글(kind, key):
    h = {}
    if key:
        h["Authorization"] = "Bearer " + key
        if kind == "키_클로드":
            h["x-api-key"] = key
            h["anthropic-version"] = "2023-06-01"
    return h


def _httpx():
    import httpx
    return httpx


def _쉬운오류(kind, code=None, text="", ex=None):
    t = str(text or "").lower()
    if ex is not None:
        n = type(ex).__name__
        if "Timeout" in n:
            return "응답이 없어요(시간 초과). 서버가 켜져 있는지, 주소·포트가 맞는지 봐 주세요."
        if "Connect" in n:
            return "연결이 안 돼요. 그 PC 가 켜져 있는지, 서버 프로그램이 이 주소·포트로 열려 있는지(다른 PC 면 0.0.0.0 으로 열기·방화벽) 봐 주세요."
        return f"연결 중 오류({n})."
    if code in (401, 403):
        if kind in SUB:
            return "구독 로그인이 안 돼 있어요. [로그인 창 열기]로 본인 계정에 로그인해 주세요."
        return f"열쇠(API 키)가 틀렸거나 권한이 없어요({code})."
    if code == 404:
        return "그 주소에 OpenAI 호환 길(/v1/models·/v1/chat/completions)이 없어요. 주소 끝을 확인해 주세요(보통 …:포트/v1)."
    if code == 429:
        return "요청이 너무 많거나 사용 한도에 걸렸어요(429). 잠시 뒤 다시 해 주세요."
    if code == 400 and any(w in t for w in ("api key not valid", "api_key_invalid", "invalid api key", "invalid x-api-key", "valid api key")):
        return f"열쇠(API 키)가 틀렸어요({code})."
    if code == 400 and ("credit" in t or "billing" in t or "balance" in t):
        return "그 계정에 쓸 수 있는 크레딧·결제가 없어요(400)."
    if code and code >= 500:
        return f"서버 쪽 오류({code})."
    return f"오류({code}): {str(text or '')[:120]}"


def 모델목록(kind, addr="", key=""):
    """→ {"ok", "주소", "모델": [..], "문맥": {모델: n}, "오류"}"""
    httpx = _httpx()
    ent = {"종류": kind, "주소": addr}
    base = 주소(ent)
    if not base:
        return {"ok": False, "오류": "주소를 알아볼 수 없어요. 예: localhost:8080 또는 http://localhost:8080/v1"}
    tries = [base]
    if kind == "로컬" and not base.endswith("/v1"):
        tries.append(base.rstrip("/") + "/v1")
    last = None
    for b in tries:
        try:
            with httpx.Client(timeout=httpx.Timeout(10.0, connect=4.0), trust_env=False) as cl:
                r = cl.get(b + "/models", headers=머리글(kind, key))
        except Exception as ex:
            last = {"ok": False, "주소": b, "오류": _쉬운오류(kind, ex=ex)}
            continue
        if r.status_code != 200:
            try:
                msg = ((r.json() or {}).get("error") or {}).get("message") if r.headers.get("content-type", "").startswith("application/json") else r.text
            except Exception:
                msg = r.text
            last = {"ok": False, "주소": b, "코드": r.status_code, "오류": _쉬운오류(kind, r.status_code, msg) if kind not in SUB or r.status_code != 404 else str(msg)}
            if r.status_code == 404:
                continue
            return last
        try:
            j = r.json()
        except ValueError:
            return {"ok": False, "주소": b, "오류": "모델 목록이 JSON 이 아니에요(OpenAI 호환 서버가 맞나요?)"}
        data = j.get("data") if isinstance(j, dict) else j
        ids, ctx = [], {}
        for m in data or []:
            if not isinstance(m, dict) or not m.get("id"):
                continue
            mid = str(m["id"])
            if kind == "키_제미나이" and mid.startswith("models/"):
                mid = mid[len("models/"):]
            ids.append(mid)
            n = m.get("max_model_len") or ((m.get("meta") or {}).get("n_ctx_train") if isinstance(m.get("meta"), dict) else None) \
                or m.get("context_length") or m.get("max_input_tokens")
            if isinstance(n, (int, float)) and n > 0:
                ctx[mid] = int(n)
        if kind == "키_지피티":
            ids = [i for i in ids if re.match(r"^(gpt|o\d|chatgpt)", i) and not re.search(r"(audio|realtime|transcribe|tts|image|search|embedding)", i)]
        if kind == "키_제미나이":
            ids = [i for i in ids if i.startswith("gemini") and "embedding" not in i]
        return {"ok": True, "주소": b, "모델": ids[:200], "문맥": ctx}
    return last or {"ok": False, "오류": "모델 목록을 못 받았어요."}


def _한번(base, kind, key, model, extra, tools=None, max_tok=1500, drop_temp=False, mct=False, timeout=90.0, 안내=None):
    """스트림 요청 한 번 → {"코드", "오류글", "첫글자", "전체", "글", "생각글", "조각", "sse", "도구호출"}"""
    httpx = _httpx()
    body = {"model": model, "messages": TEST_Q if not 안내 else [{"role": "system", "content": str(안내)}, TEST_Q[-1]], "stream": True, "stream_options": {"include_usage": True}}
    body["max_completion_tokens" if mct else "max_tokens"] = max_tok
    if not drop_temp:
        body["temperature"] = 0.6
    if tools:
        body["tools"] = tools
    body.update(json.loads(json.dumps(extra or {})))
    out = {"코드": None, "오류글": "", "첫글자": None, "전체": None, "글": "", "생각글": 0, "조각": 0, "sse": False, "도구호출": False, "받은토큰": None}
    t0 = time.time()
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=4.0), trust_env=False) as cl:
        with cl.stream("POST", base + "/chat/completions", json=body, headers={**머리글(kind, key), "Content-Type": "application/json"}) as r:
            out["코드"] = r.status_code
            if r.status_code != 200:
                raw = r.read().decode("utf-8", "replace")
                try:
                    j = json.loads(raw)
                    e = j.get("error") if isinstance(j, dict) else None
                    out["오류글"] = (e.get("message") if isinstance(e, dict) else str(e or j))[:400]
                except ValueError:
                    out["오류글"] = raw[:400]
                return out
            ctype = r.headers.get("content-type", "")
            out["sse"] = "event-stream" in ctype
            for line in r.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                s = line[5:].strip()
                if s == "[DONE]":
                    break
                try:
                    o = json.loads(s)
                except ValueError:
                    continue
                out["조각"] += 1
                if isinstance(o.get("usage"), dict) and o["usage"].get("prompt_tokens"):
                    out["받은토큰"] = int(o["usage"]["prompt_tokens"])
                for ch in o.get("choices") or []:
                    d = ch.get("delta") or {}
                    rc = d.get("reasoning_content") or d.get("reasoning") or ""
                    if rc:
                        out["생각글"] += len(str(rc))
                        if out["첫글자"] is None:
                            out["첫글자"] = time.time() - t0
                    c = d.get("content") or ""
                    if c:
                        if out["첫글자"] is None:
                            out["첫글자"] = time.time() - t0
                        out["글"] += c
                    if d.get("tool_calls"):
                        out["도구호출"] = True
    out["전체"] = time.time() - t0
    m = re.search(r"<think>(.*?)(</think>|$)", out["글"], re.S)
    if m:
        out["생각글"] += len(m.group(1))
        out["글"] = re.sub(r"<think>.*?(</think>|$)", "", out["글"], flags=re.S).strip()
    if out["조각"] and not out["sse"]:
        out["sse"] = True
    return out


def 연결시험(ent, key=""):
    """ent = {"종류","주소","모델","생각"} → 시험 결과 + 저장할 값(추가·생각표시·도구·온도빼기·최대토큰칸).
    짧은 질문 1개(스트리밍) — 생각 세기 후보를 차례로 시도(서버가 거절하면 다음, 끝까지 가면 생각 끔) → 도구 1개 붙여 한 번 더."""
    kind = ent.get("종류")
    base = 주소(ent)
    res = {"ok": False, "주소": base, "알림": []}
    if kind not in KINDS:
        res["오류"] = "모르는 종류"
        return res
    if kind in 공개판["막기"]:
        res["오류"] = 약관끔.get(kind) or 공개판_까닭
        return res
    if not base:
        res["오류"] = "주소를 알아볼 수 없어요. 예: localhost:8080"
        return res
    if kind.startswith("키_") and not key:
        res["오류"] = "API 키를 넣어 주세요."
        return res
    model = str(ent.get("모델") or "").strip()
    ml = {}
    if kind not in SUB:
        ml = 모델목록(kind, ent.get("주소") if kind == "로컬" else "", key)
        if ml.get("ok"):
            base = res["주소"] = ml["주소"]
        elif ml.get("코드") in (401, 403) or not model:
            res["오류"] = ml.get("오류")
            return res
    if not model:
        if kind in SUB:
            model = "기본"
        else:
            if not ml.get("모델"):
                res["오류"] = "서버가 모델을 하나도 알려 주지 않았어요. 모델 이름을 직접 넣어 주세요."
                return res
            model = ml["모델"][0]
            res["알림"].append(f"모델을 고르지 않아 첫 모델 '{model}' 로 시험했어요.")
    res["모델"] = model
    drop_temp = kind in ("키_클로드", "키_지피티")
    mct = kind == "키_지피티"
    want = ent.get("생각", True) is not False
    cands = (THINK_TRY.get(kind) or [{}]) if want else [THINK_OFF.get(kind) or {}]
    if kind in SUB:
        cands = [{"chat_template_kwargs": {"enable_thinking": want}}]
    chosen, r1, i = None, None, 0
    try:
        for i, ex in enumerate(cands):
            r1 = _한번(base, kind, key, model, ex, drop_temp=drop_temp, mct=mct, timeout=180.0 if kind in SUB else 90.0)
            if r1["코드"] == 200:
                chosen = ex
                break
            if r1["코드"] in (400, 422) and i < len(cands) - 1 and not re.search(r"credit|billing|balance|not found|does not exist|no such model|invalid model|unknown model", r1["오류글"], re.I):
                continue
            break
    except Exception as ex:
        res["오류"] = _쉬운오류(kind, ex=ex)
        return res
    if chosen is None:
        res["코드"] = r1["코드"] if r1 else None
        res["오류"] = _쉬운오류(kind, r1["코드"], r1["오류글"]) if r1 else "응답 없음"
        if kind in SUB and r1 and r1["오류글"]:
            res["오류"] = r1["오류글"][:300]
        return res
    if not r1["sse"]:
        res["오류"] = "답은 왔지만 스트리밍(SSE)이 아니에요. 구름은 글이 오는 대로 읽어야 해서 스트리밍이 필요해요(서버 설정 확인)."
        return res
    if not (r1["글"] or r1["생각글"]):
        res["오류"] = "답이 비어 있어요(모델이 아직 안 올라왔거나 생각만 하다 끝났을 수 있어요)."
        return res
    think_label = "끔"
    if want:
        if kind == "로컬":
            if chosen and r1["생각글"] > 0:
                think_label = "켬 — 최대 세기로 보냄" if i == 0 else "켬(세기 조절은 이 서버가 안 받음)"
            else:
                chosen = {}
                think_label = "끔 — 이 서버·모델은 생각을 지원하지 않아요(자동으로 끔)"
        elif kind in SUB:
            think_label = "켬 — 그 구독 프로그램 기본(최대 쪽)"
        else:
            think_label = ("켬 — " + json.dumps(chosen, ensure_ascii=False)) if chosen else "모델 기본 — 이 모델은 생각 세기를 안 받아요(자동으로 끔)"
            if kind == "키_클로드" and chosen:
                think_label = "켬 — adaptive" + (" · effort max" if "output_config" in chosen else "")
            elif kind in ("키_지피티", "키_제미나이") and chosen:
                think_label = "켬 — reasoning_effort " + str(chosen.get("reasoning_effort"))
    res.update({"첫글자_초": round(r1["첫글자"] or r1["전체"] or 0, 2), "전체_초": round(r1["전체"] or 0, 2), "답": r1["글"][:300],
                "생각글자": r1["생각글"], "스트리밍": True, "생각표시": think_label})
    tools_ok = False
    if kind not in SUB:
        try:
            r2 = _한번(base, kind, key, model, chosen, tools=TEST_TOOL, max_tok=600, drop_temp=drop_temp, mct=mct)
            tools_ok = r2["코드"] == 200
            if not tools_ok:
                res["알림"].append("도구(날씨·검색·계산 같은 구름 기능)를 이 서버가 못 받아요 — 글 답만 해요.")
        except Exception as ex:
            res["알림"].append(f"도구 시험 실패({type(ex).__name__}) — 글 답만 해요.")
    else:
        res["알림"].append("구독 연결은 1단계라 구름 도구(날씨·검색 등)는 못 써요 — 글 답만 해요.")
    n_ctx = (ml.get("문맥") or {}).get(model) if ml.get("ok") else None
    if n_ctx and n_ctx < 65536:
        res["알림"].append(f"이 모델의 문맥이 {n_ctx:,} 토큰이에요. 지금 대화가 길면 이 모델이 못 받아 예비 모델로 답할 수 있어요.")
    res.update({"ok": True, "저장값": {"주소": base if kind == "로컬" else "", "모델": model, "생각": want, "추가": chosen or {},
                                     "생각표시": think_label, "도구": tools_ok, "온도빼기": drop_temp, "최대토큰칸": "max_completion_tokens" if mct else None,
                                     "문맥": n_ctx, "스트리밍": True,
                                     "시험": {"때": time.strftime("%Y-%m-%d %H:%M"), "첫글자_초": res["첫글자_초"], "전체_초": res["전체_초"]}}})
    return res


def 두뇌설정(ent):
    """저장 항목 → 본체 두뇌 목록 칸(두뇌LLM 이 읽는 꼴). 열쇠는 넣지 않음(_client_for 가 내두뇌.열쇠 로 따로)."""
    kind = ent.get("종류")
    b = {"주소": 주소(ent), "모델": str(ent.get("모델") or "기본"), "추가": dict(ent.get("추가") or {}), "최대토큰": 16000,
         "내AI": ent["id"], "종류": kind, "설명": KINDS.get(kind, "")}
    if kind == "로컬":
        b["동시요청"] = 1
    if kind in SUB:
        b["동시요청"] = 2
        b["도구없음"] = True
    if ent.get("도구") is False:
        b["도구없음"] = True
    if ent.get("온도빼기"):
        b["온도빼기"] = True
    if ent.get("최대토큰칸"):
        b["최대토큰칸"] = ent["최대토큰칸"]
    if ent.get("문맥"):
        b["컨텍스트_토큰"] = int(ent["문맥"])
    return b


def 합치기(cfg):
    """CFG 두뇌.목록에 내 AI 들을 넣음(옛 내 AI 칸은 지움). 기본 모델 이름과 겹치면 건너뜀. → 넣은 이름 목록"""
    b = cfg["두뇌"]
    lst = b.setdefault("목록", {})
    for n in [n for n, v in lst.items() if isinstance(v, dict) and v.get("내AI")]:
        lst.pop(n)
    na = b.get("내AI") or {}
    blocked = set(약관끔) - set(na.get("약관끔_풀기") or [])
    if na.get("공개판"):
        blocked |= set(na.get("공개판_막기") or 공개판_기본막기)
    blocked |= set(na.get("끔") or [])
    공개판["막기"] = sorted(blocked)
    out = []
    for e in 목록():
        if e["이름"] in lst or e.get("종류") in blocked:
            continue
        lst[e["이름"]] = 두뇌설정(e)
        out.append(e["이름"])
    return out


def 종류목록():
    """추가 화면의 종류 고르기 — 못 쓰는 종류도 보여 주되 까닭을 붙임(고를 수 없음)."""
    out = []
    for k, v in KINDS.items():
        off = k in 공개판["막기"]
        out.append({"값": k, "이름": v, "구독": k in SUB, "키": k.startswith("키_"), "끔": off,
                    "까닭": (약관끔.get(k) or 공개판_까닭) if off else ""})
    return out


기본표시 = {}


def 표시이름(cfg, n):
    m = ((cfg.get("두뇌") or {}).get("표시") or {}).get(n) or 기본표시.get(n) or {}
    return m.get("이름") or n


def 화면목록(cfg):
    """설정 화면용: 기본 모델 + 내 AI. 열쇠는 가린 것만."""
    b = cfg["두뇌"]
    meta = {**기본표시, **(b.get("표시") or {})}
    out = []
    for n, v in (b.get("목록") or {}).items():
        if not isinstance(v, dict) or v.get("내AI"):
            continue
        m = meta.get(n) or {}
        out.append({"값": n, "이름": m.get("이름") or n, "설명": m.get("설명") or "", "숨김": bool(m.get("숨김")), "내AI": False,
                    "순서": int(m.get("순서") or 50)})
    out.sort(key=lambda x: x["순서"])
    for e in 목록():
        on = e["이름"] in (b.get("목록") or {})
        out.append({"값": e["이름"], "이름": e["이름"], "설명": KINDS.get(e.get("종류"), ""), "숨김": False, "내AI": True, "id": e["id"],
                    "종류": e.get("종류"), "주소": e.get("주소") or "", "모델": e.get("모델") or "", "생각": e.get("생각", True),
                    "생각표시": e.get("생각표시") or "", "도구": e.get("도구"), "시험": e.get("시험") or {}, "열쇠": "•••• 저장됨" if e.get("열쇠있음") else "",
                    "쓸수있음": on})
    return out
