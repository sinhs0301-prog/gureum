"""작업 센터 — 오래 걸리는 일의 목록·진행률·끝남 알림."""
import contextvars
import json
import os
import threading
import time
from collections import OrderedDict

import 가림

DONE = ("완료", "실패", "취소", "중단됨")
시험대화 = contextvars.ContextVar("시험대화", default=False)
시험외부 = {}


def 시험외부_적기(일id):
    if 일id and 시험대화.get():
        시험외부[str(일id)] = time.time()
        while len(시험외부) > 500:
            시험외부.pop(next(iter(시험외부)))
        return True
    return False


class 작업센터:
    def __init__(self, path, keep=60):
        self.path = path
        self.keep = keep
        self.jobs = OrderedDict()
        self.listeners = []
        self.tasks = {}
        self._lock = threading.Lock()
        self._seq = int(time.time()) % 100000 * 10
        try:
            data = json.load(open(path, encoding="utf-8"))
            for j in data.get("작업", []):
                if j.get("상태") in ("대기", "진행중"):
                    j["상태"] = "중단됨"
                    j["메시지"] = "구름이 다시 켜지면서 멈췄어요."
                    j["끝"] = j.get("끝") or time.time()
                    if time.time() - float(j.get("시작") or 0) < 6 * 3600 and not j.get("시험"):
                        j["알림"] = "대기"
                        if j.get("중단보고"):
                            j["보고"] = j["중단보고"]
                self.jobs[j["id"]] = j
        except (OSError, ValueError, KeyError):
            pass

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"작업": list(self.jobs.values())[-self.keep:]}, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _emit(self, j):
        for fn in list(self.listeners):
            try:
                fn(dict(j))
            except Exception:
                pass

    def new(self, kind, title, **meta):
        with self._lock:
            self._seq += 1
            jid = f"j{self._seq}"
            j = {"id": jid, "종류": kind, "제목": 가림.mask(str(title))[:120], "상태": "진행중", "진행률": None, "메시지": "",
                 "시작": time.time(), "끝": None, "결과": None, "파일": [], "알림": None, **meta}
            if 시험대화.get():
                j["시험"] = True
            self.jobs[jid] = j
            while len(self.jobs) > self.keep:
                self.jobs.popitem(last=False)
            self._save()
        self._emit(j)
        return j

    def update(self, jid, **kw):
        j = self.jobs.get(jid)
        if not j or j["상태"] in DONE:
            return j
        for k, v in kw.items():
            j[k] = 가림.mask(v)[:500] if isinstance(v, str) and k in ("메시지", "제목") else v
        self._save()
        self._emit(j)
        return j

    def finish(self, jid, state="완료", result=None, msg=None, **kw):
        j = self.jobs.get(jid)
        if not j or j["상태"] in DONE:
            return j
        j.update(kw)
        j["상태"] = state
        j["끝"] = time.time()
        if state == "완료":
            j["진행률"] = 100 if j.get("진행률") is not None else None
        if result is not None:
            j["결과"] = 가림.mask(str(result))[:4000]
        if msg is not None:
            j["메시지"] = 가림.mask(str(msg))[:500]
        j["알림"] = "시험(안 알림)" if j.get("시험") else "대기"
        self.tasks.pop(jid, None)
        self._save()
        self._emit(j)
        return j

    def mark(self, jid, **kw):
        j = self.jobs.get(jid)
        if j:
            j.update(kw)
            self._save()
        return j

    def cancel(self, jid):
        t = self.tasks.get(jid)
        j = self.jobs.get(jid)
        if not j or j["상태"] in DONE:
            return False
        if j.get("부드러운취소") and t and not t.done():
            j["취소요청"] = True
            j["메시지"] = "취소 요청 — 지금 하던 것만 마치고 멈춰요."
            self._save()
            self._emit(j)
            return True
        if t and not t.done():
            t.cancel()
        self.finish(jid, "취소", msg="취소했어요.")
        return True

    def cancel_requested(self, jid):
        j = self.jobs.get(jid)
        return bool(j and j.get("취소요청"))

    def get(self, jid):
        return self.jobs.get(jid)

    def list(self, n=30):
        return [dict(j) for j in list(self.jobs.values())[-n:]][::-1]

    def pending_notice(self):
        return [j for j in self.jobs.values() if j.get("알림") == "대기"]

    @staticmethod
    def brief(j):
        el = (j.get("끝") or time.time()) - j["시작"]
        b = {"제목": j["제목"], "종류": j["종류"], "상태": j["상태"], "걸린시간_분": round(el / 60, 1)}
        if j.get("진행률") is not None:
            b["진행률"] = j["진행률"]
        if j.get("메시지"):
            b["메시지"] = j["메시지"]
        if j.get("결과") and j["상태"] in DONE:
            b["결과"] = j["결과"][:1200]
        if j.get("파일"):
            b["파일"] = [os.path.basename(p) for p in j["파일"]]
        return b
