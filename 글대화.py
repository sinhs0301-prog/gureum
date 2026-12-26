import asyncio
import secrets
import time

from loguru import logger
from pipecat.frames.frames import (
    FunctionCallCancelFrame,
    FunctionCallResultFrame,
    FunctionCallsStartedFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    StartFrame,
    TTSTextFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams

PREFIX = "text-"
MAX_TEXT = 2000
PASS = {"typed", "bot", "status", "search", "helper", "pc", "brain", "brain_error", "job", "memory", "interrupted",
        "kicked", "standby", "voice_fail", "device_refuse", "kbs_card", "media_card", "lead_end"}


class _글입력(BaseInputTransport):
    def __init__(self, params, owner):
        super().__init__(params)
        self._owner = owner

    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)
        self._owner._ready()


class _글출력(BaseOutputTransport):
    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)


class 글전송(BaseTransport):
    """마이크·스피커 없는 전송. 본체 대화 코드가 쓰는 사건(on_client_connected·on_client_disconnected·on_app_message)만."""

    def __init__(self):
        super().__init__(name="글전송")
        self._params = TransportParams(audio_in_enabled=False, audio_out_enabled=False)
        self._in = _글입력(self._params, self)
        self._out = _글출력(self._params)
        for ev in ("on_client_connected", "on_client_disconnected", "on_app_message"):
            self._register_event_handler(ev)
        self.connected = asyncio.Event()

    def input(self):
        return self._in

    def output(self):
        return self._out

    def _ready(self):
        if not self.connected.is_set():
            self.connected.set()
            asyncio.get_running_loop().create_task(self._call_event_handler("on_client_connected", None))

    def app_message(self, msg):
        asyncio.get_running_loop().create_task(self._call_event_handler("on_app_message", msg, None))

    async def end(self):
        await self._call_event_handler("on_client_disconnected", None)


class 글연결:
    """SmallWebRTCConnection 대신 — 본체가 부르는 pc_id·send_app_message·disconnect 만. 보내는 사건은 관리자 버퍼로."""

    def __init__(self, mgr):
        self.mgr = mgr
        self.pc_id = PREFIX + secrets.token_hex(4)
        self.transport = None

    def send_app_message(self, msg):
        try:
            self.mgr._from_session(self, msg)
        except Exception as ex:
            logger.debug(f"글 대화 사건 넘기기 실패: {ex}")

    async def disconnect(self):
        t = self.transport
        if t is not None:
            await t.end()


class 글관찰자(BaseObserver):
    """두뇌 답 시작·끝, 도구 호출 시작·결과를 세어 '지금 답 만드는 중인지'를 관리자에게 알림(같은 프레임은 한 번만)."""

    def __init__(self, mgr, conn):
        super().__init__(observe_every_push=True)
        self.mgr = mgr
        self.conn = conn
        self._seen = set()
        self._order = []

    def _once(self, f):
        keys = [f.id] + ([f.broadcast_sibling_id] if getattr(f, "broadcast_sibling_id", None) is not None else [])
        if any(k in self._seen for k in keys):
            return False
        self._seen.add(f.id)
        self._order.append(f.id)
        if len(self._order) > 4000:
            self._seen.discard(self._order.pop(0))
        return True

    async def on_push_frame(self, data: FramePushed):
        f = data.frame
        if not isinstance(f, (LLMFullResponseStartFrame, LLMFullResponseEndFrame, FunctionCallsStartedFrame,
                              FunctionCallResultFrame, FunctionCallCancelFrame, LLMTextFrame, TTSTextFrame)):
            return
        if not self._once(f):
            return
        self.mgr._frame(self.conn, f)


class 글대화관리:
    def __init__(self, *, run_session, sessions, store=None, owner_key="사용자", cfg=None, log=None, lane="기본"):
        c = dict(cfg or {})
        self.on = bool(c.get("켜기", True))
        self.lane = str(lane or "기본")
        self.test_only = bool(c.get("시험만", False))
        self.key_prefix = str(c.get("열쇠앞", "") or "")
        self.run_session = run_session
        self.sessions = sessions
        self.store = store
        self.owner_key = owner_key
        self.idle_s = float(c.get("쉬면끝_초", 600))
        self.unwatched_s = float(c.get("화면닫힘_초", 90))
        self.quiet_s = float(c.get("조용함_초", 1.5))
        self.first_s = float(c.get("첫답_기다림_초", 120))
        self.tool_s = float(c.get("도구_기다림_초", 900))
        self.log = log or logger.info
        self.events = []
        self.seq = 0
        self.cond = asyncio.Condition()
        self.conn = None
        self.task = None
        self.mode = None
        self.queue = []
        self.queue_files = []
        self.turn = None
        self.last_poll = 0.0
        self.last_user = 0.0
        self.watch = None

    def _push(self, ev):
        self.seq += 1
        ev = {**ev, "번호": self.seq, "t": ev.get("t") or time.time()}
        self.events.append(ev)
        if len(self.events) > 600:
            del self.events[:len(self.events) - 600]
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        loop.create_task(self._notify())

    async def _notify(self):
        async with self.cond:
            self.cond.notify_all()

    async def events_after(self, after, wait=20.0):
        self.last_poll = time.time()
        end = time.time() + max(0.0, min(float(wait or 0), 30.0))
        while True:
            out = [e for e in self.events if e["번호"] > after]
            if out or time.time() >= end:
                self.last_poll = time.time()
                if not out and self.events and after > self.seq:
                    return {"ok": True, "사건": [], "번호": self.seq, "다시": True}
                return {"ok": True, "사건": out, "번호": self.seq}
            try:
                async with self.cond:
                    await asyncio.wait_for(self.cond.wait(), timeout=max(0.05, end - time.time()))
            except asyncio.TimeoutError:
                pass

    def _from_session(self, conn, msg):
        if conn is not self.conn or not isinstance(msg, dict):
            return
        kind = msg.get("type")
        if kind not in PASS:
            return
        ev = {k: v for k, v in msg.items() if k != "jarvis" and (isinstance(v, (str, int, float, bool)) or v is None or k in ("job",))}
        if kind == "job" and isinstance(msg.get("job"), dict):
            j = msg["job"]
            ev["job"] = {k: j.get(k) for k in ("id", "제목", "상태", "종류") if k in j}
        if kind == "media_card" and isinstance(msg.get("card"), dict):
            c = msg["card"]
            ev["card"] = {k: c.get(k) for k in ("id", "이름", "종류", "mime", "크기", "크기글", "스트림", "다운로드") if k in c}
        if kind == "bot" and self.turn is not None:
            self.turn["act"] = time.time()
            self.turn["saw"] = True
        self._push(ev)
        if kind == "kicked":
            self._push({"type": "error", "종류": "음성", "말": "폰이나 노트북에서 음성 대화를 시작해서 글 대화는 잠시 멈췄어요. 음성 대화가 끝나면 여기서 이어서 쓸 수 있어요."})

    def _frame(self, conn, f):
        if conn is not self.conn or self.turn is None:
            return
        t = self.turn
        now = time.time()
        t["act"] = now
        if isinstance(f, LLMFullResponseStartFrame):
            t["llm"] += 1
            t["started"] = True
        elif isinstance(f, LLMFullResponseEndFrame):
            t["llm"] = max(0, t["llm"] - 1)
            t["saw"] = True
        elif isinstance(f, FunctionCallsStartedFrame):
            for fc in getattr(f, "function_calls", None) or []:
                t["calls"].add(getattr(fc, "tool_call_id", None) or id(fc))
            t["started"] = True
        elif isinstance(f, (FunctionCallResultFrame, FunctionCallCancelFrame)):
            t["calls"].discard(getattr(f, "tool_call_id", None))
        elif isinstance(f, (LLMTextFrame, TTSTextFrame)):
            t["saw"] = True

    def voice_busy(self):
        return any(not str(sid).startswith(PREFIX) for sid in list(self.sessions.keys()))

    def alive(self):
        return self.task is not None and not self.task.done() and self.conn is not None

    def busy(self):
        return self.turn is not None

    def history(self, n=30, key=None):
        if self.store is None:
            return []
        try:
            rec = self.store.load(key or self.owner_key) or {}
        except Exception:
            return []
        out = []
        for m in rec.get("messages") or []:
            if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
                continue
            c = m.get("content")
            if isinstance(c, list):
                c = " ".join(str(p.get("text") or "") for p in c if isinstance(p, dict) and p.get("type") == "text")
            c = str(c or "").strip()
            if not c or c.startswith("[") or m.get("tool_calls") and not c:
                continue
            out.append({"누구": "나" if m["role"] == "user" else "비서", "글": c[:4000]})
        return out[-max(1, min(int(n or 30), 100)):]

    def test_key_of(self, test_key):
        """화면·일꾼이 준 시험키 → 이 통로에서 쓰는 시험키(일꾼 통로는 앞에 '일꾼-')."""
        tk = str(test_key or "").strip()
        if not tk:
            return None
        if self.key_prefix and not tk.startswith(self.key_prefix):
            tk = self.key_prefix + tk
        return tk[:40]

    def status(self):
        key = self.owner_key if (self.mode in (None, "운영")) else self.mode
        return {"ok": True, "켜짐": self.on, "세션": self.alive(), "답만드는중": self.busy(), "대기": len(self.queue),
                "음성대화중": self.voice_busy(), "번호": self.seq, "열쇠": key, "통로": self.lane, "시험만": self.test_only}

    async def send(self, text, test_key=None, files=None):
        if not self.on:
            return {"ok": False, "말": "글 대화가 꺼져 있어요(설정 글대화.켜기)."}
        if self.test_only and not str(test_key or "").strip():
            return {"ok": False, "말": f"'{self.lane}' 통로는 시험키가 있어야 해요(사용자 대화는 기본 통로로)."}
        test_key = self.test_key_of(test_key)
        text = str(text or "").strip()[:MAX_TEXT]
        files = [str(x)[:40] for x in (files or []) if isinstance(x, str) and x.strip()][:5]
        if not text and not files:
            return {"ok": False, "말": "보낼 글이 없어요."}
        mode = ("시험-" + test_key) if test_key else "운영"
        if self.voice_busy() and not test_key:
            return {"ok": False, "음성대화중": True,
                    "말": "지금 폰이나 노트북에서 음성 대화 중이에요. 그 대화가 끝나면 여기서 글로 이어서 할 수 있어요."}
        self.last_user = time.time()
        self.last_poll = time.time()
        if self.alive() and self.mode != mode:
            await self.stop("다른 모드")
        if not self.alive():
            ok = await self._start(mode, test_key)
            if not ok:
                return {"ok": False, "말": "구름 대화를 시작하지 못했어요. 잠시 뒤 다시 해 주세요."}
        if self.turn is not None:
            if text:
                self.queue.append(text)
            self.queue_files.extend(x for x in files if x not in self.queue_files)
            self._push({"type": "queued", "text": text or f"📎 파일 {len(files)}개", "대기": len(self.queue) + (1 if files and not text else 0)})
            return {"ok": True, "대기": len(self.queue) + (1 if files and not text else 0), "번호": self.seq}
        self._deliver(text, files)
        return {"ok": True, "대기": 0, "번호": self.seq}

    def _deliver(self, text, files=None):
        self.turn = {"t0": time.time(), "act": time.time(), "llm": 0, "calls": set(), "started": False, "saw": False, "files": bool(files)}
        self._push({"type": "turn_start"})
        msg = {"type": "text", "text": text}
        if files:
            msg["files"] = list(files)[:5]
        self.conn.transport.app_message(msg)

    async def _start(self, mode, test_key):
        conn = 글연결(self)
        tr = 글전송()
        conn.transport = tr
        opts = {"device": "이 PC 화면(글 대화)", "greeting": False, "글전용": True}
        if test_key:
            opts.update({"시험": True, "대화키": test_key})
        self.conn, self.mode, self.turn, self.queue, self.queue_files = conn, mode, None, [], []
        self.task = asyncio.get_running_loop().create_task(self._run(conn, tr, opts))
        try:
            await asyncio.wait_for(tr.connected.wait(), timeout=30)
        except asyncio.TimeoutError:
            logger.warning("글 대화 연결 준비가 30초 안에 안 됨")
            await self.stop("준비 안 됨")
            return False
        await asyncio.sleep(0.05)
        self._push({"type": "session", "on": True})
        if self.watch is None or self.watch.done():
            self.watch = asyncio.get_running_loop().create_task(self._watch())
        self.log(f"글 대화 시작({mode}{'' if self.lane == '기본' else ', 통로 ' + self.lane}) {conn.pc_id}")
        return True

    async def _run(self, conn, tr, opts):
        try:
            await self.run_session(conn, opts, who="127.0.0.1", text_transport=tr)
        except Exception as ex:
            logger.warning(f"글 대화 세션 오류: {type(ex).__name__}: {ex}")
        finally:
            if self.conn is conn:
                self.conn = None
                if self.turn is not None or self.queue:
                    self._push({"type": "error", "종류": "끊김", "말": "구름 대화가 끊겨서 마지막 답을 못 받았어요. 다시 보내 주세요."})
                self.turn, self.queue, self.queue_files = None, [], []
                self._push({"type": "session", "on": False})
            self.log(f"글 대화 끝 {conn.pc_id}")

    async def stop(self, why="멈춤"):
        conn, task = self.conn, self.task
        if conn is None:
            return {"ok": True, "말": "글 대화가 열려 있지 않아요."}
        self.log(f"글 대화 끝내기({why}) {conn.pc_id}")
        try:
            await conn.disconnect()
        except Exception as ex:
            logger.warning(f"글 대화 끝내기 실패: {ex}")
        if task is not None:
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=10)
            except (asyncio.TimeoutError, Exception):
                pass
        return {"ok": True}

    async def _watch(self):
        while True:
            await asyncio.sleep(0.4)
            if not self.alive():
                if self.conn is None:
                    return
                continue
            now = time.time()
            t = self.turn
            if t is not None:
                quiet = now - t["act"]
                pending = t["llm"] > 0 or bool(t["calls"])
                if not pending and t["saw"] and quiet >= self.quiet_s:
                    self._end_turn()
                elif not t["saw"] and not t["calls"] and now - t["t0"] > (max(self.first_s, 300.0) if t.get("files") else self.first_s):
                    self._push({"type": "error", "종류": "두뇌", "말": "두뇌가 응답하지 않아요. 잠시 뒤 다시 보내 주세요."})
                    self._end_turn(error=True)
                elif pending and quiet > self.tool_s:
                    self._push({"type": "error", "종류": "두뇌", "말": "답이 너무 오래 걸려서 기다리기를 멈췄어요."})
                    self._end_turn(error=True)
                continue
            if self.queue or self.queue_files:
                text = "\n".join(self.queue)
                files, self.queue, self.queue_files = self.queue_files[:5], [], []
                self._deliver(text, files)
                continue
            if now - self.last_poll > self.unwatched_s or now - self.last_user > self.idle_s:
                await self.stop("화면 닫힘" if now - self.last_poll > self.unwatched_s else "오래 쉼")

    def _end_turn(self, error=False):
        self.turn = None
        self._push({"type": "turn_end", "오류": bool(error)})
