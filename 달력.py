"""달력 — 구름의 일정 도구가 부르는 '자리'. 붙이는 곳을 갈아끼울 수 있게 한 겹을 둔다.
  지금: 구글REST(구글 캘린더 API). 2027-02-01 부터 구글이 AI 프로그램의 캘린더 사용을 구글 MCP 로만 받으면
  같은 세 함수(목록·넣기·지우기)를 가진 자리를 하나 더 만들어 등록부에 넣고 설정 달력.자리 만 바꾸면 된다.
일정 한 건의 꼴: {"id", "제목", "장소", "종일", "시작", "끝"} — 시작·끝은 'YYYY-MM-DD' 또는 'YYYY-MM-DD HH:MM'(이 PC 시각)."""
import datetime

import 구글연결

FIELDS = "id,status,summary,location,start,end"


class 달력오류(Exception):
    """사용자에게 그대로 보여 줄 쉬운 말."""


class 구글REST:
    이름 = "구글 캘린더"

    def 연결됨(self):
        return bool(구글연결.상태()["연결"])

    async def _call(self, method, path, **kw):
        import asyncio
        import httpx
        try:
            tok = await asyncio.to_thread(구글연결.토큰)
        except PermissionError as ex:
            raise 달력오류(str(ex)) from ex
        except ConnectionError as ex:
            raise 달력오류(str(ex)) from ex
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0), headers={"Authorization": "Bearer " + tok},
                                         trust_env=not 구글연결._가짜()) as cl:
                r = await cl.request(method, 구글연결.달력주소() + path, **kw)
        except httpx.HTTPError as ex:
            raise 달력오류("구글에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.") from ex
        if r.status_code == 401:
            raise 달력오류("구글 로그인이 풀렸어요. 연결 카드에서 다시 로그인해 주세요.")
        if r.status_code in (403, 429):
            raise 달력오류("구글이 지금 달력 요청을 받아 주지 않아요. 조금 뒤에 다시 해 주세요.")
        if r.status_code >= 500:
            raise 달력오류("구글 캘린더가 잠시 답하지 않아요. 조금 뒤에 다시 해 주세요.")
        return r

    @staticmethod
    def _한건(x):
        s, e = x.get("start") or {}, x.get("end") or {}
        out = {"id": x.get("id"), "제목": x.get("summary") or "(제목 없음)", "장소": x.get("location") or ""}
        if s.get("date"):
            last = datetime.date.fromisoformat(e.get("date") or s["date"]) - datetime.timedelta(days=1)
            out.update(종일=True, 시작=s["date"], 끝=max(last, datetime.date.fromisoformat(s["date"])).isoformat())
        else:
            loc = lambda t: datetime.datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone()   # noqa: E731
            a, b = loc(s["dateTime"]), loc(e.get("dateTime") or s["dateTime"])
            out.update(종일=False, 시작=a.strftime("%Y-%m-%d %H:%M"), 끝=b.strftime("%Y-%m-%d %H:%M"))
        return out

    async def 목록(self, a, b):
        got, page = [], None
        for _ in range(5):
            q = {"fields": f"items({FIELDS}),nextPageToken", "timeMin": a.astimezone().isoformat(), "timeMax": b.astimezone().isoformat(),
                 "singleEvents": "true", "orderBy": "startTime", "maxResults": "100"}
            if page:
                q["pageToken"] = page
            r = (await self._call("GET", "/calendars/primary/events", params=q)).json()
            got += [x for x in r.get("items") or [] if x.get("status") != "cancelled" and x.get("start")]
            page = r.get("nextPageToken")
            if not page:
                break
        return [self._한건(x) for x in got]

    async def 넣기(self, 제목, 시작, 끝=None, 종일=False, 장소=""):
        if 종일:
            d0 = 시작.date() if isinstance(시작, datetime.datetime) else 시작
            d1 = (끝.date() if isinstance(끝, datetime.datetime) else 끝) or d0
            body = {"summary": 제목, "start": {"date": d0.isoformat()}, "end": {"date": (d1 + datetime.timedelta(days=1)).isoformat()}}
        else:
            끝 = 끝 or (시작 + datetime.timedelta(hours=1))
            body = {"summary": 제목, "start": {"dateTime": 시작.astimezone().isoformat()}, "end": {"dateTime": 끝.astimezone().isoformat()}}
        if 장소:
            body["location"] = 장소
        r = await self._call("POST", "/calendars/primary/events", json=body, params={"fields": "id"})
        j = r.json() if r.status_code < 400 else {}
        if not j.get("id"):
            raise 달력오류("구글이 일정을 저장했다는 답을 주지 않았어요. 구글 캘린더에서 확인해 주세요.")
        return {"id": j["id"]}

    async def 지우기(self, eid):
        r = await self._call("DELETE", "/calendars/primary/events/" + str(eid))
        return {"지움": r.status_code < 400 or r.status_code in (404, 410)}


등록부 = {"구글": 구글REST}


def 자리(cfg=None):
    name = str(((cfg or {}).get("달력") or {}).get("자리") or "구글")
    return 등록부.get(name, 구글REST)()


def 때읽기(s):
    """'2026-12-25' → (날짜, None) · '2026-12-25 14:30'(또는 T) → (날짜, 시각). 못 읽으면 달력오류."""
    s = str(s or "").strip().replace("T", " ")
    try:
        if len(s) <= 10:
            return datetime.date.fromisoformat(s), None
        d = datetime.datetime.fromisoformat(s[:16])
        return d.date(), d.time()
    except ValueError as ex:
        raise 달력오류(f"날짜·시각을 알아볼 수 없어요: {s!r} (예: 2026-12-25 또는 2026-12-25 14:30)") from ex
