import asyncio
import collections
import json
import os
import re
import threading
import time

OWNER = "사용자"
KINDS = {"user": "me", "typed": "me", "bot": "bot", "kbs_card": "card", "job": "job", "interrupted": "cut"}
KEEP = 600
BOT_JOIN_S = 45.0
SAVE_GAP_S = 2.0
ORIGIN_S = 15.0
CID_KEEP_S = 600.0
MAX_TEXT = 2000
_LABEL_BAD = re.compile(r"[^\w가-힣 ()·.-]")


def clean_label(s, d="기기"):
    s = _LABEL_BAD.sub("", str(s or "")).strip()[:30]
    return s or d


class 연동허브:
    def __init__(self, folder, mask=None, keep=KEEP, load_days=2, log=None):
        self.folder = folder
        self.mask = mask or (lambda s: s)
        self.keep = int(keep)
        self.log = log or (lambda *a, **k: None)
        self.lock = threading.Lock()
        self.items = collections.OrderedDict()
        self.ver = 0
        self.next_id = 0
        self.last_of = {}
        self.origin = []
        self.cids = {}
        self.seen = {}
        self.loop = None
        self._evt = None
        self.on = True
        self._load(load_days)

    def _path(self, t=None):
        return os.path.join(self.folder, "통합대화_" + time.strftime("%Y%m%d", time.localtime(t or time.time())) + ".jsonl")

    def _load(self, days):
        if not self.folder:
            return
        try:
            names = sorted(f for f in os.listdir(self.folder) if f.startswith("통합대화_") and f.endswith(".jsonl"))[-max(1, days):]
        except OSError:
            return
        rows = collections.OrderedDict()
        for f in names:
            try:
                with open(os.path.join(self.folder, f), encoding="utf-8") as fh:
                    for line in fh:
                        try:
                            e = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(e, dict) and e.get("id") is not None:
                            rows.pop(e["id"], None)
                            rows[e["id"]] = e
            except OSError:
                continue
        for e in list(rows.values())[-self.keep:]:
            e["옛"], e["_sv"] = True, e.get("v")
            self.items[e["id"]] = e
            self.ver = max(self.ver, int(e.get("v") or 0))
            self.next_id = max(self.next_id, int(e["id"]) + 1 if str(e["id"]).isdigit() else self.next_id)

    def _flush(self):
        for e in list(self.items.values())[-20:]:
            if e.get("kind") == "bot" and e.get("_sv") != e.get("v"):
                self._save(e)

    def _save(self, e):
        e["_st"], e["_sv"] = time.time(), e.get("v")
        if not self.folder:
            return
        try:
            os.makedirs(self.folder, exist_ok=True)
            row = {k: v for k, v in e.items() if k not in ("옛", "_st", "_sv")}
            row["text"] = self.mask(str(row.get("text") or ""))
            with open(self._path(e.get("t")), "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception as ex:
            self.log(f"기기연동 저장 실패: {type(ex).__name__}: {ex}")

    def seed_old(self, ctx_msgs, archive_path=None, ctx_time=None, n=60):
        """연동 기록보다 앞 대화도 처음 열 때 보이게 앞쪽에 채움(메모리만, 파일 안 씀)."""
        try:
            def pairs(msgs, t):
                out = []
                for m in msgs or []:
                    if not isinstance(m, dict) or not isinstance(m.get("content"), str):
                        continue
                    role, text = m.get("role"), m["content"].strip()
                    if role not in ("user", "assistant") or not text:
                        continue
                    if role == "user" and (text.startswith(("[", "(", "<", "{")) or "시스템" in text[:20]):
                        continue
                    out.append(("me" if role == "user" else "bot", text[:4000], t))
                return out
            rows = []
            if archive_path and os.path.isfile(archive_path):
                with open(archive_path, encoding="utf-8") as f:
                    lines = f.readlines()[-12:]
                for line in lines:
                    try:
                        d = json.loads(line)
                        t = time.mktime(time.strptime(str(d.get("시각") or "")[:19], "%Y-%m-%d %H:%M:%S"))
                    except (ValueError, OverflowError):
                        continue
                    rows += pairs(d.get("messages"), t)
            ctx = pairs(ctx_msgs, float(ctx_time or time.time()))
            with self.lock:
                live_t = [float(e.get("t") or 0) for e in self.items.values() if e.get("t")]
            top = min([float(ctx_time or time.time())] + live_t) - 1.0
            rows += [(k, x, top - (len(ctx) - i)) for i, (k, x, _t) in enumerate(ctx)]
            norm = lambda x: re.sub(r"\s+", "", x)[:300]
            with self.lock:
                have = {(e.get("kind"), norm(str(e.get("text") or ""))) for e in self.items.values()}
                rows = [r for r in rows if (r[0], norm(r[1])) not in have][-max(0, int(n)):]
                old = list(self.items.items())
                self.items.clear()
                for i, (kind, text, t) in enumerate(rows):
                    eid = i - len(rows)
                    self.items[eid] = {"id": eid, "v": 0, "t": t, "kind": kind, "text": self.mask(text), "dev": "구름", "via": "", "옛": True}
                for k, e in old:
                    self.items[k] = e
            self.log(f"기기연동: 옛 대화 {len(rows)}줄 앞에 채움")
            return len(rows)
        except Exception as ex:
            self.log(f"기기연동 옛 대화 채우기 실패: {type(ex).__name__}: {ex}")
            return 0

    def attach_loop(self, loop=None):
        self.loop = loop or asyncio.get_running_loop()
        self._evt = asyncio.Event()

    def _wake_in_loop(self):
        if self._evt is not None:
            self._evt.set()
            self._evt = asyncio.Event()

    def _wake(self):
        lp = self.loop
        if lp is None or lp.is_closed():
            return
        try:
            if lp.is_running() and _running_loop() is lp:
                self._wake_in_loop()
            else:
                lp.call_soon_threadsafe(self._wake_in_loop)
        except RuntimeError:
            pass

    def note_origin(self, label, sid="*"):
        with self.lock:
            now = time.time()
            self.origin = [o for o in self.origin if o[2] > now] + [(sid, clean_label(label), now + ORIGIN_S)]

    def _take_origin(self, sid):
        now = time.time()
        for i, (s, lab, until) in enumerate(self.origin):
            if until > now and s in (sid, "*"):
                self.origin.pop(i)
                return lab
        return None

    def mirror(self, ckey, sid, dev, msg):
        """사용자 대화 사건 하나 → 줄. 받는 사건만, 나머지는 무시. 본체 대화를 절대 막지 않게 예외는 밖으로 안 냄."""
        try:
            if not self.on or ckey != OWNER or not isinstance(msg, dict):
                return None
            kind = KINDS.get(str(msg.get("type") or ""))
            if not kind:
                return None
            text = str(msg.get("text") or "")
            if kind == "card":
                c = msg.get("card") if isinstance(msg.get("card"), dict) else {}
                text = str(c.get("제목") or c.get("종류") or "확인 카드")
            elif kind == "job":
                text = text or str(msg.get("name") or msg.get("state") or "")
            elif kind == "cut":
                text = "(말이 끊김)"
            text = text[:4000]
            if not text.strip():
                return None
            sid = str(sid or "")
            now = time.time()
            with self.lock:
                if kind == "bot":
                    lid = self.last_of.get(sid)
                    last = self.items.get(lid) if lid is not None else None
                    if last is not None and last.get("kind") == "bot" and now - float(last.get("t2") or last["t"]) < BOT_JOIN_S:
                        sep = "" if (not last["text"] or last["text"].endswith(("\n", " ")) or text.startswith(("\n", " "))) else " "
                        last["text"] = (last["text"] + sep + text)[-8000:]
                        last["t2"] = now
                        self.ver += 1
                        last["v"] = self.ver
                        self.items.move_to_end(lid)
                        e = last
                        if now - float(e.get("_st") or 0) >= SAVE_GAP_S:
                            self._save(e)
                        self._wake()
                        return e
                self._flush()
                dev_label = clean_label(dev, "구름")
                if kind == "me" and msg.get("type") == "typed":
                    o = self._take_origin(sid)
                    if o:
                        dev_label = o
                self.ver += 1
                e = {"id": self.next_id, "v": self.ver, "t": now, "kind": kind, "text": text, "dev": dev_label,
                     "via": "글" if msg.get("type") == "typed" else ("말" if msg.get("type") == "user" else ""), "sid": sid[:12]}
                if kind == "card" and isinstance(msg.get("card"), dict):
                    e["card"] = {k: v for k, v in msg["card"].items() if k in ("id", "종류", "제목")}
                self.next_id += 1
                self.items[e["id"]] = e
                self.last_of[sid] = e["id"]
                while len(self.items) > self.keep:
                    self.items.popitem(last=False)
                self._save(e)
            self._wake()
            return e
        except Exception as ex:
            self.log(f"기기연동 사건 실패: {type(ex).__name__}: {ex}")
            return None

    def _public(self, e):
        return {k: v for k, v in e.items() if k in ("id", "v", "t", "kind", "text", "dev", "via", "card", "옛")}

    def after(self, v, limit=200):
        with self.lock:
            xs = [self._public(e) for e in self.items.values() if int(e.get("v") or 0) > v]
        xs.sort(key=lambda e: e["v"])
        return xs[:limit]

    def history(self, n=80):
        n = max(1, min(int(n or 80), 400))
        with self.lock:
            xs = sorted((self._public(e) for e in self.items.values()), key=lambda e: (float(e.get("t") or 0), e["id"] if isinstance(e["id"], int) else 0))[-n:]
        return {"ok": True, "줄": xs, "v": self.ver}

    async def events_after(self, after, wait=20.0):
        try:
            after = int(after or 0)
        except (TypeError, ValueError):
            after = 0
        wait = max(0.0, min(float(wait or 0), 25.0))
        if after > self.ver:
            return {"ok": True, "다시": True, **self.history(80)}
        xs = self.after(after)
        if not xs and wait > 0:
            if self._evt is None or self.loop is not asyncio.get_running_loop():
                self.attach_loop()
            end = time.time() + wait
            while not xs and time.time() < end:
                evt = self._evt
                try:
                    await asyncio.wait_for(evt.wait(), timeout=max(0.05, end - time.time()))
                except asyncio.TimeoutError:
                    pass
                xs = self.after(after)
        return {"ok": True, "줄": xs, "v": xs[-1]["v"] if xs else self.ver}

    def touch(self, key, label, via):
        with self.lock:
            self.seen[str(key)[:40]] = {"이름": clean_label(label), "길": via, "마지막": time.time()}

    def watchers(self, within=90.0):
        now = time.time()
        with self.lock:
            return [{"이름": v["이름"], "길": v["길"], "초전": round(now - v["마지막"])} for v in self.seen.values() if now - v["마지막"] < within]

    def cid_seen(self, cid):
        if not cid:
            return None
        now = time.time()
        with self.lock:
            for k in [k for k, (t, _r) in self.cids.items() if now - t > CID_KEEP_S]:
                self.cids.pop(k, None)
            got = self.cids.get(cid)
        return got[1] if got else None

    def cid_put(self, cid, r):
        if cid:
            with self.lock:
                self.cids[cid] = (time.time(), r)


def _running_loop():
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def _cid(d):
    return re.sub(r"[^\w-]", "", str(d.get("cid") or ""))[:40] if isinstance(d, dict) else ""


async def send_text(hub, deliver, text, label, cid=""):
    """보는 기기 글 → 본체 대화. deliver(text, label) 는 본체가 줌({"ok", "길", ...})."""
    text = str(text or "").strip()[:MAX_TEXT]
    if not text:
        return {"ok": False, "말": "보낼 글이 없어요."}
    old = hub.cid_seen(cid)
    if old is not None:
        return {**old, "같은글": True}
    hub.note_origin(label)
    try:
        r = await deliver(text, clean_label(label))
    except Exception as ex:
        hub.log(f"기기연동 글 넣기 실패: {type(ex).__name__}: {ex}")
        r = {"ok": False, "말": "구름 본체에 글을 넣지 못했어요. 잠시 뒤 다시 해 주세요."}
    r = r if isinstance(r, dict) else {"ok": bool(r)}
    if r.get("ok"):
        hub.cid_put(cid, r)
    return r


def 붙이기(app, phone_app, hub, deliver, *, sessions_fn=None, device_name=None, from_tunnel=None, local_hosts=(), page_dir=None, log=None):
    """본체 앱·폰 관문에 /sync 길을 붙임. 인증은 각 앱의 문지기가 함."""
    from fastapi import Request
    from fastapi.responses import FileResponse, JSONResponse

    log = log or (lambda *a, **k: None)
    sessions_fn = sessions_fn or (lambda: [])
    device_name = device_name or (lambda did: did)

    def _local_label(request):
        host = request.client.host if request.client else ""
        from urllib.parse import unquote
        lab = unquote(request.headers.get("x-sync-device", "")[:200])
        return clean_label(lab, "구름 PC" if host in local_hosts else "접속 앱 " + host), ("구름 PC" if host in local_hosts else "본체 직접")

    def _bad_main(request):
        if from_tunnel is not None and from_tunnel(request.headers):
            log(f"기기연동 거절(공개 터널로 본체): {request.url.path}")
            return JSONResponse({"ok": False, "오류": "허용되지 않은 길"}, status_code=403)
        return None

    async def _body(request):
        try:
            d = await request.json()
        except Exception:
            d = None
        return d if isinstance(d, dict) else None

    def _devices(me=None):
        return {"ok": True, "말하는_기기": sessions_fn(), "보는_기기": hub.watchers(), "나": me}

    @app.get("/api/sync/events")
    async def sync_events_main(request: Request, after: int = 0, wait: float = 20.0):
        bad = _bad_main(request)
        if bad:
            return bad
        lab, via = _local_label(request)
        hub.touch("main:" + lab, lab, via)
        return await hub.events_after(after, wait)

    @app.get("/api/sync/history")
    async def sync_history_main(request: Request, n: int = 80):
        bad = _bad_main(request)
        return bad or hub.history(n)

    @app.post("/api/sync/send")
    async def sync_send_main(request: Request):
        bad = _bad_main(request)
        if bad:
            return bad
        d = await _body(request)
        if d is None:
            return JSONResponse({"ok": False, "오류": "형식"}, status_code=400)
        lab, _via = _local_label(request)
        return await send_text(hub, deliver, d.get("글") or d.get("text"), lab, _cid(d))

    @app.get("/api/sync/devices")
    async def sync_devices_main(request: Request):
        bad = _bad_main(request)
        return bad or _devices(_local_label(request)[0])

    def _ph_label(request):
        did = getattr(request.state, "did", "") or ""
        return clean_label(device_name(did), "짝지은 기기"), did

    @phone_app.get("/phone/api/sync/events")
    async def sync_events_phone(request: Request, after: int = 0, wait: float = 20.0):
        lab, did = _ph_label(request)
        hub.touch("ph:" + did, lab, "짝 코드(밖에서도)")
        return await hub.events_after(after, wait)

    @phone_app.get("/phone/api/sync/history")
    async def sync_history_phone(request: Request, n: int = 80):
        return hub.history(n)

    @phone_app.post("/phone/api/sync/send")
    async def sync_send_phone(request: Request):
        d = await _body(request)
        if d is None:
            return JSONResponse({"ok": False, "오류": "형식"}, status_code=400)
        lab, _did = _ph_label(request)
        return await send_text(hub, deliver, d.get("글") or d.get("text"), lab, _cid(d))

    @phone_app.get("/phone/api/sync/devices")
    async def sync_devices_phone(request: Request):
        return _devices(_ph_label(request)[0])

    if page_dir:
        @phone_app.get("/연동/보기")
        async def sync_page():
            return FileResponse(os.path.join(page_dir, "연동보기.html"), headers={"Cache-Control": "no-store"})
