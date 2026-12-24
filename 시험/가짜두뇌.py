"""가짜 AI(OpenAI 호환, 스트리밍) — 시험용. python 가짜두뇌.py <포트> <받은 요청을 적을 파일> [모델 이름] [꼴]
  · 꼴: 열쇠(Bearer gasang-yeolsoe 가 있어야 답함) · 모델없음(올린 모델 0개) · 서버아님(AI 서버가 아닌 웹 서버) · 짧음(/props 대화 길이 4096)
        · 넘침(대화 길이를 알려 주지 않고, 도구 설명이 3개 이상 붙은 큰 요청은 '대화 길이 넘침'으로 거절) · 빠듯(/props 대화 길이 12000)
  · 받은 요청 본문(메시지 전체)을 한 줄 JSON 으로 적음 → '실제로 무엇이 나갔는지' 시험이 읽음
  · 마지막 사용자 말에 따라: '일정' → calendar_list 도구 호출 / '넣어' → calendar_add / '거짓' → 연결했다고 지어냄 / '코드' → 코드 상자 / 그 밖 → 받은 말을 되풀이"""
import datetime
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = sys.argv[2] if len(sys.argv) > 2 else None
MODEL = (sys.argv[3] if len(sys.argv) > 3 else "") or "fake-model"
MODE = sys.argv[4] if len(sys.argv) > 4 else ""
KEY = "gasang-yeolsoe"


def chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": MODEL,
                                  "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}, ensure_ascii=False) + "\n\n"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj, ctype="application/json"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _locked(self):
        return MODE == "열쇠" and self.headers.get("Authorization") != "Bearer " + KEY

    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/")
        if MODE == "서버아님":
            return self._send(404 if path != "" else 200, b"<html><body>hello</body></html>", "text/html")
        if self._locked():
            return self._send(401, {"error": {"message": "Invalid API key"}})
        if path == "/v1/models":
            return self._send(200, {"object": "list", "data": [] if MODE == "모델없음" else [{"id": MODEL, "object": "model", "owned_by": "llamacpp"}, {"id": MODEL + "-b", "object": "model", "owned_by": "llamacpp"}]})
        if path == "/props" and MODE in ("짧음", "빠듯"):
            return self._send(200, {"default_generation_settings": {"n_ctx": 4096 if MODE == "짧음" else 12000}})
        return self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"
        if MODE == "서버아님":
            return self._send(404, b"<html><body>not found</body></html>", "text/html")
        if self._locked():
            return self._send(401, {"error": {"message": "Invalid API key"}})
        body = json.loads(raw)
        if MODE == "넘침" and len(body.get("tools") or []) >= 3:
            return self._send(400, {"error": {"message": "the request exceeds the available context size, try increasing it"}})
        if OUT:
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": datetime.datetime.now().isoformat(), "model": body.get("model"), "tools": [t["function"]["name"] for t in body.get("tools") or []],
                                    "messages": body.get("messages")}, ensure_ascii=False) + "\n")
        msgs = body.get("messages") or []
        last = msgs[-1] if msgs else {}
        user = next((m.get("content") for m in reversed(msgs) if m.get("role") == "user"), "") or ""
        if isinstance(user, list):
            user = " ".join(str(p.get("text") or "") for p in user if isinstance(p, dict))
        out = []
        tools = bool(body.get("tools"))
        if last.get("role") == "tool":
            out.append(chunk({"role": "assistant", "content": "도구 결과: " + str(last.get("content"))[:400]}))
        elif tools and "넣어" in user:
            day = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
            out.append(chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": "call_2", "type": "function",
                              "function": {"name": "calendar_add", "arguments": json.dumps({"제목": "가상 치과", "시작": day + " 14:00"}, ensure_ascii=False)}}]}))
        elif tools and "일정" in user:
            out.append(chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                              "function": {"name": "calendar_list", "arguments": json.dumps({"며칠": 3})}}]}))
        elif "거짓" in user:
            for part in ["네, 알겠습니다. ", "구글 캘린더를 연결해 드렸습니다. ", "이제 일정을 물어보세요."]:
                out.append(chunk({"role": "assistant", "content": part}))
        elif "카드말" in user:
            out.append(chunk({"role": "assistant", "content": "구글 캘린더가 아직 연결 전이에요. 카드에서 직접 로그인해 주세요."}))
        elif "코드" in user:
            for part in ["예시입니다.\n```py", "thon\ndef f(x):\n    if x:\n", "        return 1\n\n    return 0\n```\n끝."]:
                out.append(chunk({"role": "assistant", "content": part}))
        elif "생각" in user:
            for part in ["<thi", "nk>속으로 하는 생각", "입니다</think>", "생각을 뺀 답입니다."]:
                out.append(chunk({"role": "assistant", "content": part}))
        else:
            for part in ["받은 말: ", user[:200], ". ", "두 번째 문장입니다.\n", "- 목록 하나\n", "- 목록 둘"]:
                out.append(chunk({"role": "assistant", "content": part}))
        out.append(chunk({}, "tool_calls" if "tool_calls" in "".join(out) else "stop"))
        out.append("data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for o in out:
            self.wfile.write(o.encode("utf-8"))
            self.wfile.flush()


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
