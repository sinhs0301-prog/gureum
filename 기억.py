import datetime
import json
import os
import re
import threading
import time

import 가림

KST = datetime.timezone(datetime.timedelta(hours=9))


class 기억:
    def __init__(self, folder, max_facts=200):
        self.folder = folder
        self.diary_dir = os.path.join(folder, "일기")
        self.facts_path = os.path.join(folder, "지식.json")
        self.max_facts = max_facts
        self._lock = threading.Lock()
        os.makedirs(self.diary_dir, exist_ok=True)
        self.facts = self._load()

    def _load(self):
        try:
            d = json.load(open(self.facts_path, encoding="utf-8"))
            return [f for f in d.get("지식", []) if isinstance(f, dict) and f.get("내용")]
        except (OSError, ValueError):
            return []

    def _save(self):
        tmp = self.facts_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"설명": "구름이 기억하는 사용자 정보. 대화창 '기억'에서 보고 지울 수 있음. 비밀값은 가려서 저장.",
                       "지식": self.facts}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.facts_path)

    def add(self, text, source="말"):
        raw = re.sub(r"\s+", " ", str(text or "")).strip()[:300]
        if len(raw) < 2:
            return {"오류": "기억할 내용이 비어 있어요."}
        masked = 가림.mask(raw)
        with self._lock:
            for f in self.facts:
                if f["내용"] == masked:
                    return {"이미있음": True, "내용": masked}
            fid = "m" + str(int(time.time() * 1000))[-9:]
            self.facts.append({"id": fid, "내용": masked, "만든때": time.strftime("%Y-%m-%d %H:%M"), "출처": source})
            self.facts = self.facts[-self.max_facts:]
            self._save()
        out = {"저장": True, "id": fid, "내용": masked}
        if masked != raw:
            out["가림"] = "비밀번호·카드번호 같은 값은 가리고 저장했어요."
        return out

    def find(self, query):
        ws = [w for w in re.findall(r"[0-9A-Za-z가-힣]{2,}", str(query or "")) if w not in ("기억", "잊어", "지워", "그거", "내용")]
        if not ws:
            return []
        scored = []
        for f in self.facts:
            n = sum(1 for w in ws if w in f["내용"] or w[:-1] in f["내용"] and len(w) > 2)
            if n:
                scored.append((n, f))
        scored.sort(key=lambda x: -x[0])
        if not scored:
            return []
        best = scored[0][0]
        return [f for n, f in scored if n == best]

    def delete(self, fid):
        with self._lock:
            n = len(self.facts)
            self.facts = [f for f in self.facts if f["id"] != fid]
            if len(self.facts) != n:
                self._save()
                return True
        return False

    def forget(self, query, all_matches=False):
        hits = self.find(query)
        if not hits:
            return {"못찾음": True, "안내": "그런 기억은 없어요."}
        if len(hits) > 1 and not all_matches:
            return {"여럿": [h["내용"] for h in hits[:5]], "안내": "여러 개가 맞아요. 어느 것을 잊을지 물어보세요(전부면 all=true)."}
        for h in hits:
            self.delete(h["id"])
        return {"지움": [h["내용"] for h in hits]}

    def prompt_block(self, n=40):
        if not self.facts:
            return ""
        lines = [f"- {f['내용']}" for f in self.facts[-n:]]
        return "사용자에 대해 기억하는 것(사용자가 기억하라고 한 것. 관련 있을 때만 자연스럽게 쓰세요):\n" + "\n".join(lines)

    def diary_path(self, day):
        return os.path.join(self.diary_dir, f"{day}.md")

    def diary_add(self, summary, when=None):
        s = 가림.mask(str(summary or "").strip())
        if not s:
            return False
        d = datetime.datetime.fromtimestamp(when or time.time(), KST)
        p = self.diary_path(d.strftime("%Y-%m-%d"))
        with self._lock:
            new = not os.path.exists(p)
            with open(p, "a", encoding="utf-8") as f:
                if new:
                    f.write(f"# {d.year}년 {d.month}월 {d.day}일 구름 대화 일기\n")
                f.write(f"\n## {d.strftime('%H:%M')}\n{s}\n")
        return True

    def diary_list(self, days=14):
        out = []
        try:
            names = sorted((x for x in os.listdir(self.diary_dir) if re.match(r"\d{4}-\d{2}-\d{2}\.md$", x)), reverse=True)
        except OSError:
            names = []
        for x in names[:days]:
            try:
                out.append({"날짜": x[:-3], "내용": open(os.path.join(self.diary_dir, x), encoding="utf-8").read()[-6000:]})
            except OSError:
                pass
        return out

    def diary_delete(self, day):
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(day or "")):
            return False
        try:
            os.remove(self.diary_path(day))
            return True
        except OSError:
            return False

    def recall(self, query=None, day=None):
        """두뇌용: 지식 + 일기에서 찾기. day = 'YYYY-MM-DD' 또는 '어제'/'오늘'/'그제'."""
        res = {}
        today = datetime.datetime.now(KST).date()
        rel = {"오늘": 0, "어제": 1, "그제": 2, "그저께": 2}
        if day in rel:
            day = (today - datetime.timedelta(days=rel[day])).isoformat()
        if day and re.match(r"^\d{4}-\d{2}-\d{2}$", str(day)):
            try:
                res["일기"] = {"날짜": day, "내용": open(self.diary_path(day), encoding="utf-8").read()[-3000:]}
            except OSError:
                res["일기"] = {"날짜": day, "내용": "그날 일기가 없어요."}
        if query:
            res["지식"] = [f["내용"] for f in self.find(query)][:8]
            ws = [w for w in re.findall(r"[0-9A-Za-z가-힣]{2,}", str(query))][:4]
            hits = []
            for e in self.diary_list(30):
                for blk in e["내용"].split("\n## ")[1:]:
                    if ws and all(w in blk for w in ws):
                        hits.append({"날짜": e["날짜"], "내용": blk[:500]})
            if hits:
                res["일기_찾음"] = hits[:5]
        if not res:
            res["지식"] = [f["내용"] for f in self.facts[-20:]]
            res["최근일기"] = [{"날짜": e["날짜"], "내용": e["내용"][-800:]} for e in self.diary_list(3)]
        return res
