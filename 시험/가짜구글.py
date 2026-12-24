"""가짜 구글(로그인·토큰·캘린더) — 시험용. python 가짜구글.py <포트> <사건을 적을 파일>
  /auth → 바로 돌아가기(code) · /token → 토큰 · /revoke · /calendar/v3/calendars/primary/events (GET·POST·DELETE)
  내일 10시에 '가상비밀검진' 일정이 하나 들어 있음(지어낸 것)."""
import base64
import datetime
import hashlib
import json
import re
import sys
import urllib.parse as U
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = sys.argv[2]
EV, CODES, N = {}, {}, [0]
_now = datetime.datetime.now().astimezone()
_t = (_now + datetime.timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
EV["old1"] = {"id": "old1", "status": "confirmed", "summary": "가상비밀검진", "location": "가상병원",
              "start": {"dateTime": _t.isoformat()}, "end": {"dateTime": (_t + datetime.timedelta(hours=1)).isoformat()}}


def log(*a):
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(" ".join(map(str, a)) + "\n")


def b64(o):
    return base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")


class S(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, j=None, headers=None):
        b = b"" if j is None else json.dumps(j).encode()
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def go(self):
        u = U.urlparse(self.path)
        q = {k: v[0] for k, v in U.parse_qs(u.query).items()}
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        f = {k: v[0] for k, v in U.parse_qs(body).items()}
        if u.path == "/auth":
            log("AUTH", q.get("scope"), q.get("code_challenge_method"))
            CODES["C"] = (q["code_challenge"], q["client_id"])
            return self.out(302, None, {"Location": q["redirect_uri"] + "?" + U.urlencode({"state": q["state"], "code": "C"})})
        if u.path == "/revoke":
            log("REVOKE")
            return self.out(200, {})
        if u.path == "/token":
            log("TOKEN", f.get("grant_type"))
            if not f.get("client_secret"):
                return self.out(400, {"error": "invalid_request", "error_description": "client_secret is missing."})
            if f.get("grant_type") == "refresh_token":
                return self.out(200, {"access_token": "T", "expires_in": 3600})
            ch, cid = CODES.pop(f.get("code"), ("", ""))
            if ch != base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).decode().rstrip("="):
                return self.out(400, {"error": "invalid_grant"})
            return self.out(200, {"access_token": "T", "expires_in": 3600, "refresh_token": "R",
                                  "scope": "openid email https://www.googleapis.com/auth/calendar.events.owned",
                                  "id_token": "h." + b64({"aud": cid, "email": "tester@example.com"}) + ".s"})
        if self.headers.get("Authorization") != "Bearer T":
            return self.out(401, {})
        m = re.fullmatch(r"/calendar/v3/calendars/primary/events(?:/(.+))?", u.path)
        if not m:
            return self.out(404, {})
        eid = m[1]
        iso = lambda s: datetime.datetime.fromisoformat(s if "T" in s else s + "T00:00").astimezone()   # noqa: E731
        at = lambda x, k: iso(x[k].get("dateTime") or x[k]["date"])   # noqa: E731
        if self.command == "GET":
            xs = [x for x in EV.values() if "timeMin" not in q or (at(x, "start") < iso(q["timeMax"]) and at(x, "end") > iso(q["timeMin"]))]
            log("GET", len(xs))
            return self.out(200, {"summary": "tester@example.com", "items": sorted(xs, key=lambda x: at(x, "start"))})
        if self.command == "POST":
            N[0] += 1
            j = json.loads(body)
            EV[f"g{N[0]}"] = dict(j, id=f"g{N[0]}", status="confirmed")
            log("넣음", j.get("summary"))
            return self.out(200, {"id": f"g{N[0]}"})
        if eid not in EV:
            return self.out(410, {})
        if self.command == "DELETE":
            log("지움", EV[eid]["summary"])
            del EV[eid]
            return self.out(204)
        return self.out(405, {})

    do_GET = do_POST = do_DELETE = go


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), S).serve_forever()
