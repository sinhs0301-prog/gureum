"""구름 본체(공개판) — 이 PC 안에서만 도는 대화 서버.
  · 127.0.0.1 에만 열고, 만든 곳의 서버에 기대지 않는다. AI 는 사용자가 연결한 것(내 그래픽카드 AI 또는 클라우드 AI 열쇠)만 쓴다.
  · 대화 뼈대는 운영 구름과 같은 구조(pipecat 파이프라인 + 글대화 + 기기연동). 지금 판은 글 대화 길만 붙어 있다.
  · AI 로 나가는 길은 구름LLM.get_chat_completions 하나 — 보내기 직전에 구글 일정 막기 문(일정막기.gate)을 지난다.
    길을 더 붙일 때(예비 AI 자동 전환·하청 AI·전화 AI·목소리)는 그 길에도 같은 문을 달고 일정막기.길 에 이름을 넣을 것.
  켜기: python 구름_본체.py [--열기]   (--열기 = 켜지면 기본 브라우저로 화면을 엶 · 포트 = 환경변수 GUREUM_PORT 또는 설정 포트.본체 · 사용자 자료 = 환경변수 GUREUM_DATA 또는 %LOCALAPPDATA%\\Gureum)"""
import asyncio
import contextlib
import datetime
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import 자리  # noqa: E402

from loguru import logger  # noqa: E402

logger.remove()
logger.add(sys.stderr, level=os.environ.get("GUREUM_LOG", "INFO"))
logger.add(자리.안("기록", "본체_{time:YYYYMMDD}.log"), level="INFO", encoding="utf-8", retention=14)

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402
from pipecat.adapters.schemas.function_schema import FunctionSchema  # noqa: E402
from pipecat.adapters.schemas.tools_schema import ToolsSchema  # noqa: E402
from pipecat.frames.frames import (  # noqa: E402
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    LLMTextFrame,
)
from pipecat.pipeline.pipeline import Pipeline  # noqa: E402
from pipecat.pipeline.worker import PipelineParams, PipelineWorker  # noqa: E402
from pipecat.processors.aggregators.llm_context import LLMContext  # noqa: E402
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair  # noqa: E402
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor  # noqa: E402
from pipecat.services.llm_service import FunctionCallParams  # noqa: E402
from pipecat.services.openai.llm import OpenAILLMService  # noqa: E402
from pipecat.workers.runner import WorkerRunner  # noqa: E402

import 가림  # noqa: E402
import 구글연결  # noqa: E402
import 글대화  # noqa: E402
import 기기연동  # noqa: E402
import 기억 as 기억모듈  # noqa: E402
import 내두뇌  # noqa: E402
import 달력  # noqa: E402
import 사양  # noqa: E402
import 연결카드  # noqa: E402
import 일정막기  # noqa: E402
import 접속검사  # noqa: E402
import 주소찾기  # noqa: E402

판 = "0.2.0-시험"
OWNER = 기기연동.OWNER
MAIN = {"loop": None, "server": None}

# ---------------------------------------------------------------- 아직 안 붙인 기능(빼는 것이 아님 — 단계마다 붙임)
#   준비중 = 화면에 보이되 누르면 '아직 준비 중' 안내 · 숨김 = 지금은 화면에 안 보임
기능 = {
    "글대화": "켬", "AI모델": "켬", "기억": "켬", "구글캘린더": "켬", "같은대화": "켬", "작업센터": "켬",
    "단톡방": "준비중", "목소리": "준비중", "첨부": "준비중",
    "폰연결": "숨김", "화면조작": "숨김", "전화": "숨김", "앱연결목록": "숨김", "저장된로그인": "숨김",
    "소셜계정": "숨김", "간편인증": "숨김", "얼굴창": "숨김", "일기": "숨김",
}


# ---------------------------------------------------------------- 설정
def _읽기(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _합치기(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = _합치기(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


USER_CFG = 자리.안("설정.json")
CFG = _합치기(_읽기(os.path.join(ROOT, "설정_기본.json")), _읽기(USER_CFG))
CFG.setdefault("두뇌", {}).setdefault("목록", {})
PORT = int(os.environ.get("GUREUM_PORT") or (CFG.get("포트") or {}).get("본체") or 29100)
os.environ["GUREUM_PORT"] = str(PORT)
내두뇌.합치기(CFG)


def 설정저장(**두뇌칸):
    cur = _읽기(USER_CFG)
    cur.setdefault("두뇌", {}).update(두뇌칸)
    CFG["두뇌"].update(두뇌칸)
    tmp = USER_CFG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=2)
    os.replace(tmp, USER_CFG)


def 지금두뇌():
    """→ (이름, 두뇌 칸) 또는 (None, None). 고른 것이 없거나 지워졌으면 연결된 것 중 첫째."""
    lst = CFG["두뇌"].get("목록") or {}
    sel = CFG["두뇌"].get("선택")
    if sel in lst:
        return sel, lst[sel]
    for n, v in lst.items():
        return n, v
    return None, None


def ui_settings():
    name, _b = 지금두뇌()
    b = CFG["두뇌"]
    return {"스타일": "얼굴", "스타일목록": ["얼굴"], "두뇌": name, "두뇌목록": list((b.get("목록") or {}).keys()), "지금두뇌": name,
            "두뇌표시": 내두뇌.화면목록(CFG), "예비두뇌": "", "내AI종류": 내두뇌.종류목록(),
            "이름부르기": False, "비서이름": "구름", "목소리인증": "끄기", "목소리인증_준비": False, "내목소리만": False,
            "말속도": 1.0, "말속도목록": [1.0], "끼어들기감도": 0.3, "끼어들기감도목록": [0.3]}


# ---------------------------------------------------------------- 기억·같은 대화
MEM = 기억모듈.기억(os.path.join(자리.데이터(), "기억"))
SYNC_HUB = 기기연동.연동허브(os.path.join(자리.데이터(), "대화"), mask=lambda s: 일정막기.가리기(가림.mask(s)), log=logger.info)
SESSIONS = {}
문맥 = {}            # 대화 열쇠 → {"messages": [...], "google": 참/거짓} — 이 실행 동안 메모리에만


def 문맥꺼내기(ckey):
    rec = 문맥.get(ckey)
    if rec is not None:
        return list(rec["messages"]), bool(rec.get("google"))
    if ckey != OWNER:
        return [], False
    out = []
    for e in SYNC_HUB.history(12).get("줄") or []:      # 다시 켠 뒤 첫 대화: 화면에 보이는 앞 대화 몇 줄을 문맥으로
        if e.get("kind") in ("me", "bot") and e.get("text") and 일정막기.가리기(e["text"]) == e["text"] != 일정막기.지움자리:
            out.append({"role": "user" if e["kind"] == "me" else "assistant", "content": str(e["text"])[:2000]})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out, False


def 문맥넣기(ckey, messages, google):
    keep = [m for m in messages if isinstance(m, dict) and m.get("role") != "system"][-60:]
    while keep and keep[0].get("role") not in ("user",):
        keep.pop(0)
    문맥[ckey] = {"messages": keep, "google": bool(google)}


# ---------------------------------------------------------------- AI 에게 주는 글
기본지시 = """당신은 '구름'입니다. 사용자의 PC 안에서 도는 개인 AI 비서입니다.
- 사용자가 쓴 말과 같은 언어로, 짧고 정확하게 답하세요. 인사말로 시작하지 말고 바로 답하세요.
- 모르는 것은 모른다고 하세요. 하지 않은 일을 했다고 말하지 마세요.
- 도구가 돌려준 결과만 사실로 말하세요. 도구가 없는 일(인터넷 검색·파일 열기·메시지 보내기 등)은 '이 판에서는 아직 못 해요'라고 하세요.
- 연결(구글 캘린더 등)과 로그인은 당신이 할 수 없습니다. 화면의 연결 카드에서 사용자가 직접 합니다. 연결 상태는 아래 [사실]에 적힌 대로만 말하세요.
- 구글 캘린더가 연결 안 됐을 때 일정을 물으면, 그래도 calendar_list 도구를 부르세요(도구가 화면에 연결 카드를 띄웁니다).
- 일정을 넣는 도구는 확인 카드를 띄울 뿐입니다. 사용자가 카드에서 '네'를 누르기 전에는 '넣었다'고 말하지 마세요.
- 날짜·시각 계산이 필요하면 아래 [사실]의 지금 시각을 기준으로 하세요.
- 상대를 '사용자'라고 부르지 마세요. 주어를 빼고 말하세요(예: '카드에서 직접 로그인해 주세요').
- 묻지 않은 것(할 수 있는 일 목록, 지금 시각, 연결 상태)을 덧붙이지 마세요."""
요일 = "월화수목금토일"


def 시스템글():
    now = datetime.datetime.now().astimezone()
    st = 구글연결.상태()
    name, _b = 지금두뇌()
    facts = [f"지금 시각: {now.strftime('%Y-%m-%d %H:%M')} ({요일[now.weekday()]}요일)",
             "구글 캘린더: " + (f"연결됨(계정 {st['계정']})" if st["연결"] else "연결 안 됨"),
             f"지금 AI 모델 이름: {name or '없음'}"]
    out = 기본지시 + "\n\n[사실]\n" + "\n".join("- " + x for x in facts)
    mem = MEM.prompt_block()
    if mem:
        out += "\n\n[기억]\n" + mem
    return out


class 대화상태:
    def __init__(self, sid, ckey, send_ui, is_test=False):
        self.sid, self.ckey, self.send_ui, self.is_test = sid, ckey, send_ui, is_test
        self.google_seen = False
        self.context = None
        self.worker = None
        self.text_only = True
        self.user_texts = []
        self.cut = False

    def event(self, kind, **kw):
        self.send_ui({"type": kind, **kw})

    def start_over(self):
        """일정 막기 문이 부름 — 구글 일정이 섞인 대화를 여기서 끊고 새로 시작(다음 차례부터 문맥에 일정이 없음)."""
        self.cut = True


class _빈스트림:
    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for _ in ():
            yield _

    async def close(self):
        pass


class 구름LLM(OpenAILLMService):
    """사용자가 연결한 AI(OpenAI 호환) 하나로 보내는 길. 요청마다 지금 고른 AI 를 읽는다(설정에서 바꾸면 다음 말부터)."""

    supports_developer_role = False

    def __init__(self, state, **kw):
        self._state = state
        self._clients = {}
        self.last_sent = None          # 시험용: 마지막으로 실제 보낸 것(주소·모델·메시지 수·잘랐는지)
        super().__init__(api_key="none", base_url="http://127.0.0.1:9/v1", **kw)

    def _client_for(self, b):
        key = 내두뇌.열쇠(b.get("내AI")) if b.get("내AI") else ""
        sig = (b["주소"], key)
        cl = self._clients.get(sig)
        if cl is None:
            cl = AsyncOpenAI(api_key=key or "none", base_url=b["주소"], default_headers=내두뇌.머리글(b.get("종류"), key) or None, max_retries=0,
                             http_client=httpx.AsyncClient(trust_env=False, timeout=httpx.Timeout(600.0, connect=6.0)))
            self._clients[sig] = cl
        return cl

    def _fail(self, name, why):
        logger.warning(f"AI 연결 실패: {name} — {why}")
        st = self._state
        st.event("brain_error", name=name or "AI 모델", n=1, total=1, reason=why)
        st.event("bot", text=(f"'{name}' AI 에 연결이 안 돼요({why}). 설정 → AI 모델에서 연결 시험을 해 보시거나 다른 AI 를 골라 주세요." if name
                              else "아직 AI 모델이 연결되지 않았어요. 설정 → AI 모델에서 내 그래픽카드 AI 나 클라우드 AI 열쇠를 연결해 주세요."))
        return _빈스트림()

    async def get_chat_completions(self, context):
        name, b = 지금두뇌()
        if b is None:
            return self._fail(None, "")
        adapter = self.get_llm_adapter()
        pc = await adapter.get_llm_invocation_params(context, system_instruction=시스템글(), convert_developer_to_user=True)
        msgs = list(pc["messages"])
        # ---- 보내기 직전의 문: 구글 일정이 섞인 대화를 막아야 하는 AI 로 보내지 않음
        msgs, cut = 일정막기.gate(self._state, msgs, b.get("주소"), b.get("모델"), 길이름="대화")
        params = {"model": b.get("모델") or "기본", "stream": True, "stream_options": {"include_usage": True}, "messages": msgs}
        if not b.get("온도빼기"):
            params["temperature"] = float(CFG["두뇌"].get("온도", 0.6))
        params[b.get("최대토큰칸") or "max_tokens"] = int(CFG["두뇌"].get("최대토큰", 4000))
        tools = pc.get("tools")
        if isinstance(tools, list) and tools and not b.get("도구없음"):
            params["tools"] = tools
        if b.get("추가"):
            params["extra_body"] = json.loads(json.dumps(b["추가"]))
        self.last_sent = {"주소": b.get("주소"), "모델": params["model"], "메시지": len(msgs), "잘랐음": cut, "도구": len(params.get("tools") or [])}
        self._state.event("brain", name=name, prev=None, reason="")
        try:
            wait = float(CFG["두뇌"].get("첫응답_제한_초", 120))
            return await asyncio.wait_for(self._client_for(b).chat.completions.create(**params), timeout=wait)
        except asyncio.TimeoutError:
            return self._fail(name, "응답이 없어요")
        except Exception as ex:  # noqa: BLE001
            code = getattr(ex, "status_code", None)
            return self._fail(name, f"오류 {code}" if code else type(ex).__name__)

    async def _process_context(self, context):
        await super()._process_context(context)
        st = self._state
        if st.cut:           # 문이 대화를 끊었으면 문맥도 여기서 새로 시작(지금 사용자 말부터)
            st.cut = False
            st.google_seen = False
            ms = list(context.messages)
            last = max((i for i, m in enumerate(ms) if isinstance(m, dict) and m.get("role") == "user"), default=None)
            context.set_messages(ms[last:] if last is not None else [])
            logger.info("일정 막기: 구글 일정이 섞인 대화를 끊고 새로 시작")


일정막기.길.append("대화")

_끊는곳 = re.compile(r"\n+|(?<=[^\d\s][.!?])[ \t]+|(?<=[。！？])")
_생각앞 = "<think>"
_생각뒤 = "</think>"


class 글내보내기(FrameProcessor):
    """AI 가 내는 글을 문장·줄 단위로 화면에 보냄(운영 구름에서 목소리가 하던 자리). 생각 글(<think>)은 버리고,
    '구글을 연결했다'는 지어낸 말은 저장된 사실로 바로잡는다."""

    def __init__(self, state):
        super().__init__(name="글내보내기")
        self._st = state
        self._buf = ""
        self._think = False
        self._nl = ""
        self._first = True
        self._fixed = False
        self._pend = ""
        self._code = False
        self._said = ""

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if direction != FrameDirection.DOWNSTREAM:
            await self.push_frame(frame, direction)
            return
        if isinstance(frame, LLMFullResponseStartFrame):
            self._buf, self._pend, self._think, self._nl, self._first, self._fixed, self._code, self._said = "", "", False, "", True, False, False, ""
            await self.push_frame(frame, direction)
        elif isinstance(frame, LLMTextFrame):
            self._buf += frame.text or ""
            await self._release(False)
        elif isinstance(frame, LLMFullResponseEndFrame):
            await self._release(True)
            self._card_promised()
            self._st.event("status", state="듣는 중")
            await self.push_frame(frame, direction)
        else:
            await self.push_frame(frame, direction)

    def _card_promised(self):
        """AI 가 '연결 카드에서 로그인하세요'라고 했는데 화면에 카드가 없으면 카드를 띄운다(말과 화면이 어긋나지 않게)."""
        said, self._said = self._said, ""
        if "카드" in said and re.search(r"구글|캘린더|일정", said) and re.search(r"로그인|연결", said):
            if not 구글연결.상태()["연결"] and 연결카드.열린카드("구글 캘린더") is None:
                c = 연결카드.구글카드()
                self._st.event("kbs_card", card={"id": c["id"], "종류": c["종류"], "제목": c["제목"]})

    def _strip_think(self, final):
        out = ""
        while True:
            if self._think:
                i = self._buf.find(_생각뒤)
                if i < 0:
                    self._buf = "" if final else self._buf[-(len(_생각뒤) - 1):]
                    return out
                self._buf = self._buf[i + len(_생각뒤):]
                self._think = False
                continue
            i = self._buf.find(_생각앞)
            if i < 0:
                hold = 0
                if not final:
                    for k in range(len(_생각앞) - 1, 0, -1):
                        if self._buf.endswith(_생각앞[:k]):
                            hold = k
                            break
                out += self._buf[:len(self._buf) - hold]
                self._buf = self._buf[len(self._buf) - hold:]
                return out
            out += self._buf[:i]
            self._buf = self._buf[i + len(_생각앞):]
            self._think = True

    async def _release(self, final):
        self._pend += self._strip_think(final)
        while True:
            if self._code:                      # 코드 상자 안: 줄 단위로만 끊고 들여쓰기를 그대로 둠
                i = self._pend.find("\n")
                if i < 0:
                    break
                piece, sep, self._pend = self._pend[:i], "\n", self._pend[i + 1:]
            else:
                m = _끊는곳.search(self._pend)
                if not m:
                    break
                piece, sep, self._pend = self._pend[:m.start()], m.group(), self._pend[m.end():]
            await self._emit(piece, sep)
        if final:
            if self._pend.strip():
                piece, self._pend = self._pend, ""
                await self._emit(piece, "")
            self._pend = ""

    async def _emit(self, piece, sep):
        if self._fixed:             # 지어낸 '연결했다' 뒤에 이어지는 말은 그 거짓 위에 선 말이라 버림
            return
        fence = piece.strip().startswith("```")
        line_start = bool(self._nl)
        shown = piece.rstrip() if (line_start or self._code) and not self._first else piece.strip()
        if not shown.strip():
            shown = ""
        if shown and not self._code and 연결카드.거짓완료(shown):
            self._fixed = True
            shown = piece = 연결카드.바로잡는말
            c = 연결카드.구글카드()
            self._st.event("kbs_card", card={"id": c["id"], "종류": c["종류"], "제목": c["제목"]})
            logger.info("거짓 완료 막기: AI 가 '구글을 연결했다'고 한 문장을 사실로 바꿈")
        if shown:
            if self._first:
                self._first = False
                self._st.event("status", state="말하는 중")
            self._st.event("bot", text=self._nl + shown)
            self._said += shown + " "
            self._nl = ""
        if shown or sep:
            await self.push_frame(LLMTextFrame(piece + sep))
        if fence:
            self._code = not self._code
        if "\n" in sep:
            n = sep.count("\n")
            self._nl = (self._nl + "\n" * n) if (self._code and not shown) else ("\n\n" if n > 1 else "\n")


# ---------------------------------------------------------------- 도구(이 판: 시각·기억·일정)
def 도구붙이기(llm, state, std_tools):
    def reg(name, desc, props, required, fn):
        llm.register_function(name, fn)
        std_tools.append(FunctionSchema(name=name, description=desc, properties=props, required=required))

    async def get_time(params: FunctionCallParams):
        now = datetime.datetime.now().astimezone()
        await params.result_callback({"지금": now.strftime("%Y-%m-%d %H:%M"), "요일": 요일[now.weekday()] + "요일"})

    reg("get_time", "지금 날짜·시각·요일을 알려 준다.", {}, [], get_time)

    async def remember(params: FunctionCallParams):
        text = str(params.arguments.get("내용") or "")
        if state.google_seen and 일정막기.has_title(text):
            await params.result_callback({"오류": "구글 캘린더에서 읽은 일정 내용은 기억에 저장하지 않아요."})
            return
        r = MEM.add(text, source="말")
        if r.get("저장"):
            state.event("memory", op="add", text=r.get("내용"))
        await params.result_callback(r)

    reg("remember", "사용자가 '기억해'라고 한 내용을 오래 기억해 둔다. 사용자가 시킬 때만 부른다.",
        {"내용": {"type": "string", "description": "기억할 내용 한 문장"}}, ["내용"], remember)

    async def forget(params: FunctionCallParams):
        r = MEM.forget(params.arguments.get("찾을말"), all_matches=bool(params.arguments.get("전부")))
        if r.get("지움"):
            state.event("memory", op="forget", text=", ".join(r["지움"])[:200])
        await params.result_callback(r)

    reg("forget", "기억해 둔 것 가운데 사용자가 '잊어'라고 한 것을 지운다.",
        {"찾을말": {"type": "string", "description": "지울 기억을 찾는 말"}, "전부": {"type": "boolean", "description": "여러 개가 맞을 때 전부 지울지"}},
        ["찾을말"], forget)

    async def recall(params: FunctionCallParams):
        await params.result_callback(MEM.recall(params.arguments.get("찾을말") or None))

    reg("recall", "기억해 둔 것에서 찾는다. 찾을말이 없으면 최근 기억을 돌려준다.",
        {"찾을말": {"type": "string", "description": "찾을 낱말"}}, [], recall)

    async def _달력준비(params):
        _n, b = 지금두뇌()
        why = 일정막기.blocked(b)
        if why:
            await params.result_callback({"ok": False, "말": why})
            return None
        cal = 달력.자리(CFG)
        if not cal.연결됨():
            c = 연결카드.구글카드()
            state.event("kbs_card", card={"id": c["id"], "종류": c["종류"], "제목": c["제목"]})
            await params.result_callback({"ok": False, "말": "구글 캘린더가 연결돼 있지 않습니다. 화면에 연결 카드를 띄웠습니다. 사용자가 카드에서 직접 로그인해야 합니다."})
            return None
        return cal

    async def calendar_list(params: FunctionCallParams):
        cal = await _달력준비(params)
        if cal is None:
            return
        state.event("search", state="start", tool="calendar", text="일정 보는 중")
        try:
            d0, _t = 달력.때읽기(params.arguments.get("시작날짜") or datetime.date.today().isoformat())
            days = max(1, min(int(params.arguments.get("며칠") or 1), 62))
            a = datetime.datetime.combine(d0, datetime.time(0, 0))
            xs = await cal.목록(a, a + datetime.timedelta(days=days))
        except 달력.달력오류 as ex:
            state.event("search", state="error", tool="calendar", text=str(ex)[:80])
            await params.result_callback({"ok": False, "말": str(ex)})
            return
        일정막기.mark(state, [x.get("제목") for x in xs])
        state.event("search", state="done", tool="calendar")
        why = 일정막기.blocked(지금두뇌()[1])       # 구글을 기다리는 사이에 AI 를 바꿨으면 받은 일정을 넘기지 않음
        if why:
            await params.result_callback({"ok": False, "말": why})
            return
        await params.result_callback({"ok": True, "달력": cal.이름, "시작날짜": d0.isoformat(), "며칠": days, "일정": xs,
                                      "알림": "일정이 없으면 없다고 말하세요." if not xs else ""})

    reg("calendar_list", "사용자의 구글 캘린더에서 일정을 읽는다. 오늘·내일·이번 주 일정을 물을 때 부른다.",
        {"시작날짜": {"type": "string", "description": "YYYY-MM-DD. 비우면 오늘"}, "며칠": {"type": "integer", "description": "며칠 치(기본 1, 일주일이면 7)"}},
        [], calendar_list)

    async def calendar_add(params: FunctionCallParams):
        cal = await _달력준비(params)
        if cal is None:
            return
        a = params.arguments
        title = str(a.get("제목") or "").strip()[:200]
        try:
            d0, t0 = 달력.때읽기(a.get("시작"))
            d1, t1 = 달력.때읽기(a.get("끝")) if a.get("끝") else (d0, None)
        except 달력.달력오류 as ex:
            await params.result_callback({"ok": False, "말": str(ex)})
            return
        if not title:
            await params.result_callback({"ok": False, "말": "일정 제목이 필요해요."})
            return
        whole = bool(a.get("종일")) or t0 is None
        place = str(a.get("장소") or "").strip()[:200]
        if whole:
            start, end, when = d0, d1, f"{d0.month}월 {d0.day}일(종일)"
        else:
            start = datetime.datetime.combine(d0, t0)
            end = datetime.datetime.combine(d1, t1) if t1 is not None else None
            when = f"{d0.month}월 {d0.day}일 {t0.strftime('%H:%M')}"

        async def run():
            await cal.넣기(title, start, end, 종일=whole, 장소=place)
            일정막기.mark(None, [title])
            return f"'{title}' 일정을 {cal.이름}에 넣었어요({when})."

        c = 연결카드.확인카드("일정 넣기 확인", f"{when} '{title}'" + (f" · {place}" if place else "") + f" — {cal.이름}에 넣을까요?", run)
        state.event("kbs_card", card={"id": c["id"], "종류": c["종류"], "제목": c["제목"]})
        await params.result_callback({"ok": False, "확인대기": True,
                                      "말": "확인 카드를 띄웠습니다. 아직 넣지 않았습니다. 사용자가 카드에서 '네'를 누르면 들어갑니다. 그렇게만 알려 주세요."})

    reg("calendar_add", "사용자의 구글 캘린더에 새 일정을 넣는다. 바로 넣지 않고 확인 카드를 띄운다.",
        {"제목": {"type": "string"}, "시작": {"type": "string", "description": "YYYY-MM-DD HH:MM (종일이면 YYYY-MM-DD)"},
         "끝": {"type": "string", "description": "YYYY-MM-DD HH:MM. 비우면 1시간"}, "종일": {"type": "boolean"}, "장소": {"type": "string"}},
        ["제목", "시작"], calendar_add)


# ---------------------------------------------------------------- 대화 한 번(운영 구름의 run_session 과 같은 서명)
async def run_session(conn, request_data, who="?", phone_transport=None, text_transport=None):
    opts = dict(request_data or {})
    transport = text_transport
    if transport is None:
        raise RuntimeError("이 판은 글 대화 길만 붙어 있어요(목소리·폰은 다음 단계).")
    sid = conn.pc_id
    is_test = bool(opts.get("시험"))
    ckey = str(opts.get("대화키") or OWNER)
    dev = str(opts.get("device") or "이 PC")

    def send_ui(msg):
        if not is_test and ckey == OWNER:
            SYNC_HUB.mirror(OWNER, sid, dev, msg)
        conn.send_app_message({"jarvis": True, **msg})

    state = 대화상태(sid, ckey, send_ui, is_test)
    restored, state.google_seen = 문맥꺼내기(ckey)
    std_tools = []
    llm = 구름LLM(state, settings=구름LLM.Settings(model="기본", system_instruction=""))
    도구붙이기(llm, state, std_tools)
    context = LLMContext(messages=restored, tools=ToolsSchema(standard_tools=std_tools))
    state.context = context
    pair = LLMContextAggregatorPair(context)
    pipeline = Pipeline([transport.input(), pair.user(), llm, 글내보내기(state), transport.output(), pair.assistant()])
    worker = PipelineWorker(pipeline, params=PipelineParams(enable_metrics=False),
                            observers=[글대화.글관찰자(getattr(conn, "mgr", None) or TEXTCHAT, conn)], enable_rtvi=False, idle_timeout_secs=None)
    state.worker = worker
    SESSIONS[sid] = state

    async def say(text, user_text=None, card=None):
        """코드가 아는 사실로 답함(AI 를 거치지 않음) — 화면에 보내고 문맥에 남김."""
        state.event("status", state="말하는 중")
        state.event("bot", text=text)
        if card is not None:
            state.event("kbs_card", card={"id": card["id"], "종류": card["종류"], "제목": card["제목"]})
        ms = ([{"role": "user", "content": user_text}] if user_text else []) + [{"role": "assistant", "content": text}]
        await worker.queue_frame(LLMMessagesAppendFrame(messages=ms, run_llm=False))
        state.event("status", state="듣는 중")

    state.say = say

    @transport.event_handler("on_client_connected")
    async def on_connected(_t, _c):
        state.event("status", state="듣는 중")
        name, _b = 지금두뇌()
        if name:
            state.event("brain", name=name, prev=None, reason="연결")
        # 글로 시작한 대화는 인사하지 않음(답이 인사 뒤에 붙거나 앞서 나오는 일이 없게)

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(_t, _c):
        await worker.cancel()

    @transport.event_handler("on_app_message")
    async def on_msg(_t, message, _sender):
        if not isinstance(message, dict) or message.get("type") != "text":
            return
        text = str(message.get("text") or "").strip()[:글대화.MAX_TEXT]
        if not text:
            return
        state.event("typed", text=text)
        state.user_texts.append(text)
        intent = 연결카드.알아듣기(text)
        if intent is not None:
            said, card = await asyncio.to_thread(연결카드.구글말, intent)
            logger.info(f"연결 부탁을 코드가 처리: {intent.get('동작')} → 카드 {'띄움' if card else '없음'}")
            await say(said, user_text=text, card=card)
            return
        if 지금두뇌()[0] is None:
            await say("아직 AI 모델이 연결되지 않았어요. 설정 → AI 모델에서 내 그래픽카드 AI 나 클라우드 AI 열쇠를 연결해 주세요.", user_text=text)
            return
        state.event("status", state="생각 중")
        await worker.queue_frame(LLMMessagesAppendFrame(messages=[{"role": "user", "content": text}], run_llm=True))

    state.app_msg = on_msg
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    logger.info(f"대화 시작 {sid} ({dev}{', 시험' if is_test else ''}) 앞 문맥 {len(restored)}개")
    try:
        await runner.run()
    finally:
        SESSIONS.pop(sid, None)
        try:
            문맥넣기(ckey, list(context.messages), state.google_seen)
        except Exception as ex:  # noqa: BLE001
            logger.warning(f"문맥 넣기 실패: {type(ex).__name__}")
        for cl in llm._clients.values():
            try:
                await cl.close()
            except Exception:  # noqa: BLE001
                pass
        logger.info(f"대화 끝 {sid}")


TEXTCHAT = 글대화.글대화관리(run_session=run_session, sessions=SESSIONS, store=None, owner_key=OWNER, cfg=CFG.get("글대화") or {}, log=logger.info)


def _카드말(text):
    """연결 카드에서 끝난 일(로그인 됨·일정 넣음)을 대화에 한 줄로 — 일꾼 스레드에서도 불림."""
    async def go():
        st = next((s for s in SESSIONS.values() if s.ckey == OWNER and not s.is_test), None)
        if st is not None:
            await st.say(text, user_text="[연결 카드에서 사용자가 직접 한 일의 결과입니다]")
            return
        SYNC_HUB.mirror(OWNER, "card", "이 PC", {"type": "bot", "text": text})
        ms, g = 문맥꺼내기(OWNER)
        문맥넣기(OWNER, ms + [{"role": "user", "content": "[연결 카드에서 사용자가 직접 한 일의 결과입니다]"}, {"role": "assistant", "content": text}], g)
    lp = MAIN["loop"]
    if lp is not None:
        asyncio.run_coroutine_threadsafe(go(), lp)


연결카드.말하기["fn"] = _카드말
구글연결.끊을때.append(일정막기.reset)


# ---------------------------------------------------------------- 웹 길
@contextlib.asynccontextmanager
async def _lifespan(_app):
    MAIN["loop"] = asyncio.get_running_loop()
    SYNC_HUB.attach_loop(MAIN["loop"])
    name, _b = 지금두뇌()
    logger.info(f"구름 {판} 켜짐 — http://127.0.0.1:{PORT}/ · AI 모델 {'연결됨' if name else '아직 없음(처음 설정 필요)'} · 자료 폴더 {자리.데이터()}")
    if "--열기" in sys.argv and not os.environ.get("GUREUM_NO_OPEN"):
        import webbrowser
        MAIN["loop"].call_later(0.8, webbrowser.open, f"http://127.0.0.1:{PORT}/")
    yield
    await TEXTCHAT.stop("본체 꺼짐")


app = FastAPI(title="구름", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)
NO_STORE = {"Cache-Control": "no-store"}
UI_DIR = os.path.join(ROOT, "화면")


@app.middleware("http")
async def guard(request: Request, call_next):
    host = request.client.host if request.client else ""
    if host not in ("127.0.0.1", "::1"):
        return JSONResponse({"ok": False, "오류": "이 PC 에서만 쓸 수 있어요"}, status_code=403)
    bad = 접속검사.check(request.method, request.url.path, request.headers, 접속검사.LOOP_NAMES, PORT)
    if bad:
        logger.warning(f"요청 거절 {request.method} {request.url.path}: {bad[1]}")
        return JSONResponse({"ok": False, "오류": "허용되지 않은 요청"}, status_code=bad[0])
    resp = await call_next(request)
    p = request.url.path
    if p == "/" or p.startswith("/ui/") or p.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


async def _body(request):
    try:
        b = await request.json()
        return b if isinstance(b, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


@app.get("/")
async def index():
    return FileResponse(os.path.join(UI_DIR, "index.html"), headers=NO_STORE)


@app.get("/api/pan.js")
async def pan_js():
    off = " ".join(k for k, v in 기능.items() if v == "숨김")
    soon = " ".join(k for k, v in 기능.items() if v == "준비중")
    js = (f"window.GUREUM_PAN = {json.dumps({'판': 판, '기능': 기능}, ensure_ascii=False)};"
          f"document.documentElement.setAttribute('data-off', {json.dumps(off, ensure_ascii=False)});"
          f"document.documentElement.setAttribute('data-soon', {json.dumps(soon, ensure_ascii=False)});")
    return Response(js, media_type="text/javascript; charset=utf-8", headers=NO_STORE)


@app.get("/api/status")
async def status():
    return {"본체": True, "입": False, "귀": False, "글길": True, "판": 판, "세션": len(SESSIONS), "화면": ui_settings(), "기능": 기능}


@app.get("/api/hello")
async def hello():
    return {"구름": True, "판": 판}


@app.get("/api/ui")
async def ui_get():
    return {"ok": True, **ui_settings()}


@app.post("/api/ui")
async def ui_post(request: Request):
    d = await _body(request)
    brain = d.get("두뇌")
    if brain is not None:
        if brain not in (CFG["두뇌"].get("목록") or {}):
            return JSONResponse({"ok": False, "오류": "그 AI 모델이 없어요"}, status_code=400)
        설정저장(선택=brain)
        logger.info("대화 AI 바꿈")
    return {"ok": True, **ui_settings()}


@app.get("/api/face/state")
async def face_state():
    return {"ok": True, "버전": "logo-1", "이름": "구름 로고", "키": "로고", "로고": True}


@app.get("/api/face.png")
async def face_png():
    return FileResponse(os.path.join(UI_DIR, "구름_로고.png"), media_type="image/png")


@app.post("/api/clientlog")
async def client_log():
    return {"ok": True}


# ---- AI 모델(내 AI 넣기·시험·지우기)
def _다시합치기():
    내두뇌.합치기(CFG)
    if CFG["두뇌"].get("선택") not in (CFG["두뇌"].get("목록") or {}):
        설정저장(선택=지금두뇌()[0] or "")


@app.get("/api/brains")
async def brains_list():
    return {"ok": True, **ui_settings()}


@app.get("/api/brains/roles")
async def brains_roles():
    return {"ok": False, "오류": "이 판에는 아직 없어요"}


@app.post("/api/brains/sub/status")
async def brains_sub():
    return {"ok": False, "끔": True, "안내": "이 판에서는 쓸 수 없는 연결이에요."}


# ---- AI 주소(IP 만 넣어도 그 주소 한 곳에서 찾음) · 연결 시험(실제 짧은 대화가 흘러나오는지까지)
_주소기억 = {}        # 사용자가 넣은 글 → (때, 찾은 주소)
_시험기억 = {}        # (종류, 주소, 모델, 생각, 열쇠 지문) → (때, 시험 결과) — 방금 통과한 시험은 저장할 때 다시 하지 않음
_도구기억 = []


def _주소정하기(d, key=""):
    """내 PC·집 안 AI: 사용자가 넣은 주소(IP 만 · IP:포트 · http://…/v1)를 실제 주소로 → (주소, 실패 답 또는 None)"""
    raw = str(d.get("주소") or "").strip()
    if str(d.get("종류")) != "로컬":
        return raw, None
    p = 주소찾기.풀기(raw)
    if not p["ok"]:
        return raw, {"ok": False, "까닭": p["까닭"], "오류": 주소찾기.말[p["까닭"]]}
    if not p["찾아봄"]:
        return raw, None
    hit = _주소기억.get(raw)
    if hit and time.time() - hit[0] < 300:
        return hit[1], None
    r = 주소찾기.찾기(raw, key)
    if not r["ok"]:
        return raw, {"ok": False, "까닭": r["까닭"], "오류": r["말"]}
    want = str(d.get("모델") or "")
    pick = next((c for c in r["후보"] if want and want in c["모델"]), r["후보"][0])
    _주소기억[raw] = (time.time(), pick["주소"])
    return pick["주소"], None


def _실제도구():
    """구름이 대화에 실제로 붙이는 도구 설명 — 연결 시험에서 '이만큼이 들어가는지' 보려고."""
    if not _도구기억:
        class _그릇:
            def register_function(self, *_a, **_k):
                pass
        std = []
        도구붙이기(_그릇(), None, std)
        _도구기억.extend({"type": "function", "function": {"name": t.name, "description": t.description,
                                                         "parameters": {"type": "object", "properties": t.properties, "required": t.required}}} for t in std)
    return _도구기억


def _시험열쇠(ent, key):
    import hashlib
    return (ent["종류"], ent["주소"], ent["모델"], bool(ent["생각"]), hashlib.sha256(str(key or "").encode()).hexdigest()[:16])


def _연결시험(ent, key):
    """실제 짧은 대화가 흘러나오는지 시험 + 안 되면 까닭 한 줄 + (내 PC·집 안 AI) 대화 길이가 구름에 모자라지 않은지."""
    r = 내두뇌.연결시험(ent, key)
    if not r.get("ok"):
        if ent["종류"] == "로컬":
            why, line = 주소찾기.시험까닭(ent.get("주소"), r)
            if why:
                r["까닭"], r["오류"] = why, line
        return r
    if ent["종류"] == "로컬":
        base, model = r["주소"], r["모델"]
        n = 주소찾기.설정된_문맥(base, model, key) or r["저장값"].get("문맥")      # 서버가 알려 주는 '지금 설정된' 길이 → 없으면 모델 목록의 값(vLLM 등)
        r["알림"] = [x for x in r["알림"] if "이 모델의 문맥이" not in x]              # 같은 내용을 아래에서 이 판 말로 알림
        short = bool(n and n < 주소찾기.필요_문맥)
        if not short and r["저장값"].get("도구"):
            try:          # 구름의 실제 도구 설명을 붙인 요청이 들어가는지
                r3 = 내두뇌._한번(base, "로컬", key, model, r["저장값"].get("추가") or {}, tools=_실제도구(), max_tok=300)
            except Exception:  # noqa: BLE001
                r3 = None
            if r3 and r3["코드"] != 200:
                if 주소찾기.문맥글인가(r3["오류글"]):
                    short = True
                else:
                    r["알림"].append(f"도구 설명을 모두 붙인 요청을 이 서버가 거절했어요({r3['코드']}). 검색·날씨 같은 기능이 안 될 수 있어요.")
        if short:
            return {"ok": False, "주소": base, "모델": model, "까닭": "대화길이", "답": r.get("답"),
                    "오류": 주소찾기.말["대화길이"].format(지금=f"(지금 {n:,})" if n else "")}
        if n:
            r["문맥"] = r["저장값"]["문맥"] = n
            if n < 주소찾기.권하는_문맥:
                r["알림"].append(f"대화 길이가 {n:,} 로 설정돼 있어요. 긴 대화나 검색 결과가 잘릴 수 있어 16000 이상을 권해요.")
        else:             # 길이를 알려 주지 않는 서버(Ollama 등)는 넘치는 앞부분을 말없이 자르기도 해서, 시험으로는 알 수 없음
            r["알림"].append("이 서버는 설정된 대화 길이를 알려 주지 않아요. AI 프로그램에서 대화 길이(Context Length)를 16000 이상으로 넉넉히 설정해 주세요"
                           "(짧으면 대화 앞부분이 말없이 잘릴 수 있어요).")
    for k in [k for k, v in _시험기억.items() if time.time() - v[0] > 300]:
        _시험기억.pop(k, None)
    _시험기억[_시험열쇠({**ent, "주소": ent.get("주소") or ""}, key)] = (time.time(), r)
    return r


async def _시험준비(d):
    """요청 글 → (ent, key, 실패 답 또는 None). 주소는 찾아서 실제 주소로 바꿈."""
    eid = str(d.get("id") or "") or None
    key = str(d.get("열쇠") or "") or (내두뇌.열쇠(eid) if eid else "")
    addr, fail = await asyncio.to_thread(_주소정하기, d, key)
    ent = {"종류": d["종류"], "주소": addr, "모델": str(d.get("모델") or ""), "생각": d.get("생각", True) is not False}
    return ent, key, fail


@app.post("/api/setup/find")
async def setup_find(request: Request):
    """사용자가 넣은 주소 한 곳에서 켜져 있는 AI 찾기(포트가 없으면 흔한 포트만). 다른 기기를 훑지 않음."""
    d = await _body(request)
    r = await asyncio.to_thread(주소찾기.찾기, str(d.get("주소") or ""), str(d.get("열쇠") or ""))
    logger.info("AI 주소 찾기: " + (f"후보 {len(r['후보'])}개" if r["ok"] else str(r["까닭"])))
    return r


@app.post("/api/brains/models")
async def brains_models(request: Request):
    d = await _body(request)
    kind = str(d.get("종류") or "")
    if kind not in 내두뇌.KINDS:
        return JSONResponse({"ok": False, "오류": "모르는 종류"}, status_code=400)
    ent, key, fail = await _시험준비(d)
    if fail:
        return fail
    r = await asyncio.to_thread(내두뇌.모델목록, kind, ent["주소"], key)
    if not r.get("ok") and kind == "로컬":
        f = await asyncio.to_thread(주소찾기.찾기, ent["주소"], key)
        if not f["ok"]:
            r["까닭"], r["오류"] = f["까닭"], f["말"]
    return r


@app.post("/api/brains/test")
async def brains_test(request: Request):
    d = await _body(request)
    if str(d.get("종류") or "") not in 내두뇌.KINDS:
        return JSONResponse({"ok": False, "오류": "모르는 종류"}, status_code=400)
    ent, key, fail = await _시험준비(d)
    if fail:
        return fail
    r = await asyncio.to_thread(_연결시험, ent, key)
    logger.info(f"내 AI 연결 시험: {ent['종류']} → {'됨' if r.get('ok') else '안 됨 ' + str(r.get('까닭') or '')}")
    return r


@app.post("/api/brains/save")
async def brains_save(request: Request):
    d = await _body(request)
    if str(d.get("종류") or "") not in 내두뇌.KINDS:
        return JSONResponse({"ok": False, "오류": "모르는 종류"}, status_code=400)
    eid = str(d.get("id") or "") or None
    old = 내두뇌.찾기(eid) if eid else None
    if eid and not old:
        return JSONResponse({"ok": False, "오류": "그 내 AI 가 없어요"}, status_code=404)
    newkey = d.get("열쇠")
    ent, key, fail = await _시험준비(d)
    if fail:
        return JSONResponse(fail, status_code=400)
    name, err = 내두뇌.이름확인(d.get("이름"), [], eid)
    if err:
        return JSONResponse({"ok": False, "오류": err}, status_code=400)
    hit = _시험기억.get(_시험열쇠(ent, key))
    r = hit[1] if hit and time.time() - hit[0] < 180 else await asyncio.to_thread(_연결시험, ent, key)
    if not r.get("ok"):
        return JSONResponse({"ok": False, "까닭": r.get("까닭"), "오류": "연결 시험을 통과해야 저장돼요: " + str(r.get("오류") or ""), "시험": r}, status_code=400)
    saved, err = 내두뇌.저장({"id": eid, "이름": name, "종류": ent["종류"], **r["저장값"]}, key=(str(newkey) if newkey else None), builtin=[])
    if err:
        return JSONResponse({"ok": False, "오류": err}, status_code=400)
    was = CFG["두뇌"].get("선택")
    내두뇌.합치기(CFG)
    if not was or was not in CFG["두뇌"]["목록"] or (old and old.get("이름") == was):
        설정저장(선택=saved["이름"])          # 처음 연결한 AI 는 바로 대화 AI 로
    logger.info(f"내 AI 저장: {saved['종류']}")
    return {"ok": True, "항목": saved, "시험": r, **ui_settings()}


@app.post("/api/brains/delete")
async def brains_delete(request: Request):
    d = await _body(request)
    hit = 내두뇌.지우기(str(d.get("id") or ""))
    if not hit:
        return JSONResponse({"ok": False, "오류": "그 내 AI 가 없어요"}, status_code=404)
    _다시합치기()
    return {"ok": True, **ui_settings()}


# ---- 처음 설정(그래픽카드 보기 · 켜져 있는 AI 서버 찾기)
@app.get("/api/setup/state")
async def setup_state(scan: int = 1):
    spec = await asyncio.to_thread(사양.보기)
    found = await asyncio.to_thread(사양.켜진서버) if scan else []
    return {"ok": True, "필요": 지금두뇌()[0] is None, "사양": spec, "서버": found, "판": 판}


# ---- 기억
@app.get("/api/memory")
async def memory_get():
    return {"지식": list(reversed(MEM.facts)), "일기": MEM.diary_list(14), "켜짐": True}


@app.post("/api/memory/{op}")
async def memory_op(op: str, request: Request):
    body = await _body(request)
    if op == "add":
        r = MEM.add(body.get("내용"), source="화면")
        return {"ok": "오류" not in r, **r}
    if op == "delete":
        return {"ok": MEM.delete(str(body.get("id") or ""))}
    if op == "diary_delete":
        return {"ok": MEM.diary_delete(body.get("날짜"))}
    return JSONResponse({"ok": False, "오류": "모르는 요청"}, status_code=404)


# ---- 작업 센터(오래 걸리는 일은 다음 단계에서 붙음 — 지금은 빈 목록)
@app.get("/api/jobs")
async def jobs_list():
    return {"작업": []}


@app.post("/api/jobs/cancel")
async def jobs_cancel():
    return {"ok": False}


# ---- 글 대화(화면 ↔ 본체)
@app.get("/api/textchat/status")
async def tc_status():
    return TEXTCHAT.status()


@app.get("/api/textchat/events")
async def tc_events(after: int = 0, wait: float = 20.0):
    return await TEXTCHAT.events_after(after, wait)


@app.post("/api/textchat/send")
async def tc_send(request: Request):
    d = await _body(request)
    return await TEXTCHAT.send(d.get("text") or d.get("글"), test_key=d.get("시험키"))


@app.post("/api/textchat/stop")
async def tc_stop():
    return await TEXTCHAT.stop("화면에서 멈춤")


async def _sync_deliver(text, label):
    r = await TEXTCHAT.send(text)
    return {**r, "길": "글 대화"}


기기연동.붙이기(app, FastAPI(), SYNC_HUB, _sync_deliver,
              sessions_fn=lambda: [{"이름": "이 PC", "초전": 0} for s in SESSIONS.values() if not s.is_test],
              local_hosts=("127.0.0.1", "::1"), log=logger.info)
연결카드.붙이기(app)


@app.post("/api/shutdown")
async def shutdown():
    logger.info("화면에서 끄기 요청")
    srv = MAIN["server"]
    if srv is not None:
        asyncio.get_running_loop().call_later(0.3, lambda: setattr(srv, "should_exit", True))
    return {"ok": True}


# ---- 아직 안 붙인 기능의 목록 길: 화면이 빈 목록으로 받게(그 설정 줄은 화면에서 숨김)
_빈답 = {"kbs/sites": {"ok": True, "사이트": []}, "kbs/logins": {"ok": True, "목록": []}, "kbs/socials": {"ok": True, "목록": []},
        "kbs/profile": {"ok": True}, "phone/devices": {"ok": True, "기기": []}, "voice/detail": {"ok": False}}


@app.get("/api/{path:path}")
async def not_yet_get(path: str):
    if path in _빈답:
        return _빈답[path]
    return JSONResponse({"ok": False, "오류": "이 판에 아직 없는 기능이에요", "길": path[:60]}, status_code=404)


@app.api_route("/api/{path:path}", methods=["POST", "PATCH", "DELETE"])
async def not_yet(path: str):
    return JSONResponse({"ok": False, "오류": "이 판에 아직 없는 기능이에요", "길": path[:60]}, status_code=404)


app.mount("/ui", StaticFiles(directory=UI_DIR), name="ui")


def main():
    cfg = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning", access_log=False)
    srv = uvicorn.Server(cfg)
    MAIN["server"] = srv
    srv.run()


if __name__ == "__main__":
    main()
