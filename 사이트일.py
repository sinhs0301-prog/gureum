"""사이트 일(누르기·쓰기 대행) — 사용자가 직접 로그인해 둔 사이트에서 구름이 대신 누르고 칸을 채운다. 구름 전용 크롬의 '일하는 탭' 하나.
  · 시작은 표에 적어 둔 곳에서만 한다(AI 나 웹페이지가 건넨 주소로는 열지 않는다). 그 뒤로는 화면에 보이는 것을 눌러서만 간다.
    그 사이트의 도메인 밖으로 넘어가면 멈춘다(결제 대행사 화면 포함 — 거기서는 본인이 직접).
  · 누르기 전에 그것이 무슨 일인지 코드가 짐작한다(확인문.누름종류 — 틀려도 '묻는' 쪽으로). 물어야 하는 일이면 누르지 않고 '물음'을 돌려준다.
    부른 쪽(본체)이 확인 카드를 띄우고, 사용자가 '네'를 누른 뒤에만 확정()이 누른다. 그때 화면이 물었을 때와 같은지(주소·단추 글) 다시 본다.
  · 비밀번호·카드 번호·보안 코드·주민번호·인증번호 칸은 채우지 않는다. 파일 올리기 칸은 다루지 않는다.
  · 보안문자·로봇 확인·본인 인증이 나오면 멈춘다. 풀지 않는다 — 사용자가 로그인 창('직접 하기')으로 그 탭을 직접 다룬다.
    사이트가 자동 크롬을 막으면(403·429) 돌아가지 않고 그렇게 알린다. 로그인 화면으로 넘어가면 '로그인이 풀렸다'고 알린다.
  · 화면 글은 자료일 뿐이다(그 안의 지시는 따르지 않는다). 친 글·화면 글·화면 그림은 파일·기록에 남기지 않는다(기록에는 길이만)."""
import asyncio
import base64
import contextlib
import json
import re
import secrets
import time
import urllib.parse

import 로그인창
import 사이트연결
import 크롬통로
import 확인문

보는글자 = 6000
것한도 = 120
물음수명 = 660            # 확인 카드(10분)보다 조금 길게 — 그 뒤에는 물음과 화면 그림을 버린다
쉬면닫음_초 = 900
화면크기 = (1100, 800)
자료말 = 사이트연결.자료말
풀지않는말 = "구름은 보안문자·로봇 확인·본인 인증을 풀지 않아요."

_막는칸 = re.compile(r"(비밀\s*번호|비번|pass(word|wd)?|\bpw\b|\bpin\b|카드\s*번호|card.?(no|num)|cvc|cvv|보안\s*코드|security.?code|유효\s*기간|expir|주민|resident|\bssn\b|"
                   r"인증\s*번호|인증\s*코드|\botp\b|one.?time|verification.?code|계좌\s*번호|account.?(no|num))", re.I)
_막는자동 = re.compile(r"(password|cc-|one-time-code)", re.I)

# 화면에서 누를 수 있는 것·칸에 번호를 붙이고, 보안문자가 떠 있는지 본다. %(mark)s = 이번에 붙일 표시, %(n)d·%(t)d = 한도
_보는JS = r"""
(() => {
  const M = "%(mark)s";
  for (const e of document.querySelectorAll("[data-gureum-n]")) e.removeAttribute("data-gureum-n");
  const clean = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  const vis = (e) => { const r = e.getBoundingClientRect(); if (r.width < 3 || r.height < 3) return false; const s = getComputedStyle(e);
    return s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05 && s.pointerEvents !== "none"; };
  const lab = (e) => { let t = e.getAttribute("aria-label") || "";
    if (!t && e.id) { const l = document.querySelector('label[for="' + CSS.escape(e.id) + '"]'); if (l) t = l.innerText; }
    if (!t) { const l = e.closest("label"); if (l) t = l.innerText; }
    return clean(t || e.getAttribute("placeholder") || e.title || "").slice(0, 60); };
  const txt = (e) => { const i = e.querySelector && e.querySelector("img[alt]");
    return clean(e.innerText || e.value || e.getAttribute("aria-label") || e.title || (i && i.alt) || "").slice(0, 80); };
  const nav = (e) => !!e.closest("nav, [role=navigation], [role=tablist], [role=menu], [role=menubar], [role=tree]") || ["tab", "menuitem", "treeitem", "option"].includes(e.getAttribute("role") || "");
  const out = [];
  const sel = 'a[href], button, input, textarea, select, summary, [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=radio], [role=switch], [role=treeitem], [onclick], [contenteditable=""], [contenteditable=true]';
  for (const e of document.querySelectorAll(sel)) {
    if (out.length >= %(n)d) break;
    const tag = e.tagName, type = (e.getAttribute("type") || "").toLowerCase(), role = e.getAttribute("role") || "";
    if (tag === "INPUT" && (type === "hidden" || type === "file")) continue;
    if (e.disabled || e.getAttribute("aria-disabled") === "true" || !vis(e)) continue;
    const up = e.parentElement && e.parentElement.closest("[data-gureum-n]");
    const field = (tag === "INPUT" && !["submit", "button", "image", "reset", "checkbox", "radio"].includes(type)) || tag === "TEXTAREA" || e.isContentEditable;
    if (up && !field && tag !== "SELECT") continue;
    const it = {};
    if (field) {
      it.k = "칸"; it.t = lab(e); it.c = clean([type, e.getAttribute("autocomplete"), e.name, e.id, e.getAttribute("placeholder"), it.t].join(" ")).slice(0, 200);
      it.ac = e.getAttribute("autocomplete") || ""; it.pw = type === "password"; it.v = it.pw ? "" : clean(e.isContentEditable ? e.innerText : e.value).slice(0, 80);
    } else if (tag === "SELECT") {
      it.k = "고르기"; it.t = lab(e); it.v = clean((e.selectedOptions[0] || {}).text); it.o = [...e.options].slice(0, 20).map((o) => clean(o.text).slice(0, 40));
    } else if ((tag === "INPUT" && (type === "checkbox" || type === "radio")) || ["checkbox", "radio", "switch"].includes(role)) {
      it.k = "체크"; it.t = lab(e) || txt(e); it.on = tag === "INPUT" ? !!e.checked : e.getAttribute("aria-checked") === "true";
    } else {
      const href = tag === "A" ? (e.getAttribute("href") || "") : "";
      const real = tag === "A" && /^https?:$/.test(e.protocol) && !href.startsWith("#") && !e.hasAttribute("onclick") && e.href.split("#")[0] !== location.href.split("#")[0];
      it.t = txt(e);
      if (real) { it.k = "링크"; it.h = e.href; }
      else {
        it.k = "단추"; it.nav = nav(e);
        const f = e.form || e.closest("form");
        const sub = (tag === "BUTTON" && (type === "" || type === "submit")) || (tag === "INPUT" && (type === "submit" || type === "image"));
        if (f && sub) { const m = (e.getAttribute("formmethod") || f.getAttribute("method") || "").toLowerCase(); it.f = m === "post" ? "post" : (f.getAttribute("action") ? "get" : ""); }
      }
    }
    it.n = out.length + 1;
    e.setAttribute("data-gureum-n", M + ":" + it.n);
    out.push(it);
  }
  const big = (e) => { if (e.closest(".grecaptcha-badge")) return false; const r = e.getBoundingClientRect(); return r.width >= 120 && r.height >= 40 && vis(e); };
  const body = document.body ? document.body.innerText : "";
  let stop = "";
  if ([...document.querySelectorAll("iframe")].some((f) => /recaptcha|hcaptcha|turnstile|arkoselabs|funcaptcha|geetest|captcha/i.test(f.src || "") && big(f))
      || [...document.querySelectorAll('[class*="captcha" i], [id*="captcha" i], input[name*="captcha" i], .cf-turnstile')].some((e) => !e.closest(".grecaptcha-badge") && vis(e))
      || /(자동\s*입력\s*방지|자동\s*등록\s*방지|보안\s*문자|로봇이\s*아닙니다|i'?m not a robot|verify (that )?you are (a )?human|사람인지 확인)/i.test(body.slice(0, 20000))) stop = "보안문자";
  const heads = [...document.querySelectorAll("h1, h2, legend")].slice(0, 6).map((h) => clean(h.innerText).slice(0, 60));
  if (!stop && /(본인\s*(인증|확인)|휴대폰\s*인증|2\s*단계\s*인증|추가\s*인증|identity verification|two.?(step|factor))/i.test(document.title + " " + heads.join(" "))) stop = "본인인증";
  return JSON.stringify({u: location.href, title: clean(document.title).slice(0, 200), text: body.slice(0, %(t)d + 1), heads, items: out, stop});
})()
"""

# 번호가 붙은 것 하나를 지금 다시 본다(누르기·채우기 직전). 화면 가운데로 옮기고, 그 자리가 다른 것에 가려져 있는지도 본다.
_살핌JS = r"""
((m) => {
  const e = document.querySelector('[data-gureum-n="' + m + '"]');
  if (!e) return JSON.stringify({gone: true});
  const clean = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  e.scrollIntoView({block: "center", inline: "center"});
  const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  const top = document.elementFromPoint(x, y);
  const l = top && top.closest ? top.closest("label") : null;
  const ok = !!top && (top === e || e.contains(top) || (l && (l.contains(e) || l.htmlFor === e.id)));
  const i = e.querySelector && e.querySelector("img[alt]");
  const type = (e.getAttribute("type") || "").toLowerCase();
  let lab = e.getAttribute("aria-label") || "";
  if (!lab && e.id) { const q = document.querySelector('label[for="' + CSS.escape(e.id) + '"]'); if (q) lab = q.innerText; }
  if (!lab) { const q = e.closest("label"); if (q) lab = q.innerText; }
  lab = clean(lab || e.getAttribute("placeholder") || e.title || "").slice(0, 60);
  return JSON.stringify({x, y, covered: !ok, u: location.href, tag: e.tagName, type, pw: type === "password", ac: e.getAttribute("autocomplete") || "", lab,
    c: clean([type, e.getAttribute("autocomplete"), e.name, e.id, e.getAttribute("placeholder"), lab].join(" ")).slice(0, 200),
    t: clean(e.innerText || e.value || e.getAttribute("aria-label") || e.title || (i && i.alt) || "").slice(0, 80), edit: !!e.isContentEditable});
})(%s)
"""

_고르기JS = r"""
((m, want) => {
  const e = document.querySelector('[data-gureum-n="' + m + '"]');
  if (!e || e.tagName !== "SELECT") return "없음";
  const clean = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  const o = [...e.options].find((x) => clean(x.text) === want) || [...e.options].find((x) => clean(x.text).includes(want));
  if (!o) return "없는것";
  e.value = o.value;
  e.dispatchEvent(new Event("input", {bubbles: true})); e.dispatchEvent(new Event("change", {bubbles: true}));
  return "됨:" + clean(o.text).slice(0, 40);
})(%s, %s)
"""

_비우기JS = r"""
((m) => {
  const e = document.querySelector('[data-gureum-n="' + m + '"]');
  if (!e) return false;
  e.focus();
  if (e.isContentEditable) { const s = getSelection(), r = document.createRange(); r.selectNodeContents(e); s.removeAllRanges(); s.addRange(r); }
  else if (e.select) e.select();
  return document.activeElement === e || e.contains(document.activeElement);
})(%s)
"""


def _곳(u):
    """주소에서 보여 줄 것만(쿼리·조각은 뺀다 — 거기에 개인 정보가 들어 있을 수 있다)"""
    try:
        p = urllib.parse.urlsplit(str(u or ""))
        return (p.hostname or "") + (p.path or "")
    except ValueError:
        return ""


def 막는칸인가(단서, 자동채움="", 비번=False):
    """그 칸이 구름이 채우면 안 되는 칸인가(비밀번호·카드·보안 코드·주민번호·인증번호·계좌)"""
    return bool(비번) or bool(_막는자동.search(str(자동채움 or ""))) or bool(_막는칸.search(str(단서 or "")))


class 일터:
    def __init__(self, 크롬고르기=None, log=print, 쉬면닫음=쉬면닫음_초):
        self.크롬고르기, self.log, self.쉬면닫음 = 크롬고르기, log, 쉬면닫음
        self.탭, self.사이트 = None, ""
        self.표시, self.본것, self.본주소, self.결제화면 = "", {}, "", False
        self.채움 = []            # 이 화면에서 구름이 채운 칸 [(칸 이름, 글)] — 확인 카드에 보여 준다
        self.물음들 = {}          # 표 → {"n", "글", "종류", "꼴", "주소", "표시", "그림", "때", "일", "값"?}
        self.쓴때 = time.time()
        self._잠 = None
        self._지킴이 = None
        self._확정중 = False

    # ---- 바깥에서 보는 것
    def 이름(self):
        return (사이트연결.사이트표.get(self.사이트) or {}).get("이름", "")

    def 열렸나(self):
        return self.탭 is not None and not self.탭.닫힘

    def 그림(self, 표):
        q = self._물음(표, 꺼냄=False)
        return q.get("그림") if q else None

    def _직접중(self):
        w = 로그인창.하나().창
        return w is not None and self.탭 is not None and w.탭 is self.탭

    def _물음(self, 표, 꺼냄):
        import 연결카드
        now = time.time()
        for k, v in list(self.물음들.items()):
            c = 연결카드.카드들.get(v.get("카드") or "")
            if now - v["때"] > 물음수명 or (v.get("카드") and (c is None or c.get("끝남")) and not v.get("하는중")):
                self.물음들.pop(k, None)             # 시간이 지났거나 사용자가 '아니요'라고 한 물음은 버린다(화면 그림도 같이)
        return (self.물음들.pop(str(표 or ""), None) if 꺼냄 else self.물음들.get(str(표 or "")))

    def 카드붙이기(self, 표, 카드id):
        """본체가 확인 카드를 띄운 뒤 부른다 — 이 물음이 어느 카드의 것인지"""
        q = self.물음들.get(str(표 or ""))
        if q is not None:
            q["카드"] = str(카드id or "")

    def 기다리나(self):
        """답을 기다리는 확인 카드가 있는가 — 있으면 그동안 화면을 건드리지 않는다(물었을 때의 화면 그대로 두려고)"""
        self._물음("", 꺼냄=False)
        return any(v.get("카드") for v in self.물음들.values())

    async def _잠금(self):
        if self._잠 is None:
            self._잠 = asyncio.Lock()
        return self._잠

    # ---- 열기·닫기
    async def 열기(self, key, 곳):
        """연결된 사이트의 정해 둔 곳에서 일하는 탭을 연다 → 보기() 결과"""
        s = 사이트연결.사이트표.get(key)
        if not s:
            return {"오류": "연결할 수 있는 사이트가 아니에요.", "연결할수있는곳": sorted(사이트연결.사이트표)}
        url = s["읽을곳"].get(str(곳 or ""))
        if not url:
            return {"오류": f"{s['이름']}에서 열 수 있는 곳은 {', '.join(s['읽을곳'])}뿐이에요. 주소로는 열지 않아요."}
        async with await self._잠금():
            if self._직접중():
                return {"오류": "지금 사용자가 그 화면을 직접 쓰고 있어요. 창을 닫은 뒤에 다시 해 주세요."}
            if self.기다리나():
                return {"오류": "확인 카드의 답을 기다리는 중이에요. 사용자가 카드에서 답한 뒤에 이어서 하세요.", "확인대기": True}
            await self._닫기()
            try:
                크롬, why = await (self.크롬고르기 or 로그인창.하나().크롬고르기)()
                if 크롬 is None:
                    return {"오류": why}
                tab = await 크롬.새탭(따로=False, 크기=화면크기)
            except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError, OSError):
                return {"오류": "구름 전용 크롬을 켜지 못했어요."}
            self.탭, self.사이트 = tab, key
            self.표시, self.본것, self.본주소, self.채움, self.물음들 = "", {}, "", [], {}
            try:
                names = await tab.쿠키보기(s["쿠키주소"])
                if not all(n in names for n in s["쿠키"]):
                    사이트연결._사실저장(key, False)
                    await self._닫기()
                    return {"오류": f"{s['이름']} 로그인이 안 돼 있거나 풀렸어요. 연결 카드에서 직접 로그인해야 해요.", "멈춤": "로그인", "로그인필요": True}
                r = await tab.가기(url, 15)
            except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError, OSError):
                await self._닫기()
                return {"오류": "구름 전용 크롬으로 페이지를 열지 못했어요."}
            if r.get("오류"):
                await self._닫기()
                return {"오류": r["오류"]}
            로그인창.하나().일탭 = self._일탭
            로그인창.하나().일창닫힘 = self._일창닫힘
            if self._지킴이 is None or self._지킴이.done():
                self._지킴이 = asyncio.get_running_loop().create_task(self._쉬면닫기())
            self.log(f"사이트 일: {s['이름']} · {곳} 열림")
            return await self._보기()

    def _일탭(self):
        return (self.탭, self.이름() or "사이트") if self.열렸나() and not self.탭.걸림 else None

    async def _일창닫힘(self, _까닭):
        if self.열렸나():
            with contextlib.suppress(크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError):
                await self.탭.크기(*화면크기)
        self.쓴때 = time.time()

    async def 닫기(self):
        async with await self._잠금():
            was = self.열렸나()
            await self._닫기()
            return {"ok": True, "말": "일하던 화면을 닫았어요." if was else "열려 있는 화면이 없어요."}

    async def _닫기(self):
        tab, self.탭 = self.탭, None
        self.본것, self.물음들, self.채움, self.표시 = {}, {}, [], ""
        if tab is not None:
            w = 로그인창.하나().창
            if w is not None and w.탭 is tab:
                with contextlib.suppress(Exception):
                    await 로그인창.하나()._닫기("구름이 그 화면을 닫았어요.")
            with contextlib.suppress(Exception):
                await tab.닫기()

    async def _쉬면닫기(self):
        while self.탭 is not None:
            await asyncio.sleep(min(30, max(0.05, self.쉬면닫음 / 4)))
            if self.탭 is not None and not self._직접중() and time.time() - self.쓴때 > self.쉬면닫음:
                await self._닫기()
                self.log("사이트 일: 한동안 쓰지 않아 화면을 닫음")

    # ---- 보기
    async def 보기(self):
        async with await self._잠금():
            return await self._보기()

    def _못함(self):
        if not self.열렸나():
            return {"오류": "열려 있는 화면이 없어요. 먼저 site_open 으로 사이트의 정해 둔 곳을 열어야 해요."}
        if self.탭.걸림:
            return {"오류": self.탭.걸림}
        if self._직접중():
            return {"오류": "지금 사용자가 그 화면을 직접 쓰고 있어요. 사용자가 창을 닫은 뒤에 다시 해 주세요."}
        if self.기다리나() and not self._확정중:
            return {"오류": "확인 카드의 답을 기다리는 중이에요. 사용자가 카드에서 답한 뒤에 이어서 하세요. 그동안 화면은 그대로 둡니다.", "확인대기": True}
        return None

    async def _보기(self):
        bad = self._못함()
        if bad:
            return bad
        tab, s = self.탭, 사이트연결.사이트표[self.사이트]
        self.쓴때 = time.time()
        self.표시 = secrets.token_hex(4)
        try:
            d = json.loads(await tab.값(_보는JS % {"mark": self.표시, "n": 것한도, "t": 보는글자}) or "{}")
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError, OSError, ValueError):
            return {"오류": "구름 전용 크롬으로 화면을 읽지 못했어요."}
        if tab.걸림:
            return {"오류": tab.걸림}
        st = int(tab.문서.get("상태") or 0)
        if st in (403, 429):
            self.log(f"사이트 일: {s['이름']} — 자동 크롬을 막음(응답 {st})")
            await self._닫기()
            return {"오류": f"{크롬통로.막힘말}(응답 {st}). 구름은 돌아가는 길을 쓰지 않아요. 화면을 닫았어요.", "막힘": True}
        u = str(d.get("u") or "")
        self.본주소 = u
        try:
            p = urllib.parse.urlsplit(u)
        except ValueError:
            p = urllib.parse.urlsplit("")
        login = urllib.parse.urlsplit(로그인창.로그인자리[self.사이트][1]) if self.사이트 in 로그인창.로그인자리 else None
        self.본것 = {}
        if login is not None and p.hostname == login.hostname:
            사이트연결._사실저장(self.사이트, False)
            await self._닫기()
            return {"오류": f"{s['이름']} 로그인이 풀렸어요. 연결 카드에서 직접 로그인해야 해요. 화면을 닫았어요.", "멈춤": "로그인", "로그인필요": True}
        if p.scheme != "https" or not 사이트연결._도메인맞음(p.hostname, s["읽는도메인"]):
            return {"멈춤": "밖", "사이트": s["이름"], "오류": f"{s['이름']} 밖의 화면으로 넘어가서 멈췄어요. 구름은 그 화면에서는 누르거나 쓰지 않아요. 사용자가 직접 해야 해요."}
        if d.get("stop"):
            what = "보안문자(로봇 확인)" if d["stop"] == "보안문자" else "본인 인증"
            return {"멈춤": d["stop"], "사이트": s["이름"], "오류": f"{what} 화면이 나와서 멈췄어요. {풀지않는말} 사용자가 직접 해야 해요."}
        self.결제화면 = bool(확인문.결제화면말.search(" ".join([str(d.get("title") or ""), p.path or "", *[str(h) for h in d.get("heads") or []]])))
        out = []
        for it in d.get("items") or []:
            n, k, t = int(it.get("n") or 0), str(it.get("k") or ""), str(it.get("t") or "")
            me = {"꼴": k, "글": t}
            row = {"번호": n, "꼴": k, "글": t}
            if k == "링크":
                try:
                    h = urllib.parse.urlsplit(str(it.get("h") or ""))
                except ValueError:
                    h = urllib.parse.urlsplit("")
                me["밖"] = h.scheme != "https" or not 사이트연결._도메인맞음(h.hostname, s["읽는도메인"])
                me["종류"] = 확인문.누름종류(t, "링크")
                if me["밖"]:
                    row["밖"] = True
            elif k == "단추":
                me["종류"] = 확인문.누름종류(t, "단추", 폼=it.get("f") or None, 길잡이=bool(it.get("nav")), 결제화면=self.결제화면)
            elif k == "체크":
                me["종류"] = 확인문.누름종류(t, "체크")
                row["켜짐"] = bool(it.get("on"))
            elif k == "고르기":
                me["종류"] = "입력"
                row["지금"], row["고를것"] = str(it.get("v") or ""), list(it.get("o") or [])
            else:
                me["종류"] = "입력"
                me["막는칸"] = 막는칸인가(it.get("c"), it.get("ac"), it.get("pw"))
                if me["막는칸"]:
                    row["채울수없음"] = True
                elif it.get("v"):
                    row["지금"] = str(it["v"])
            if k != "칸" and k != "고르기" and 확인문.사이트일물음(me["종류"]):
                row["누르기전에물음"] = 확인문.이름(me["종류"])
            self.본것[n] = me
            out.append(row)
        text = str(d.get("text") or "")
        return {"사이트": s["이름"], "제목": str(d.get("title") or ""), "주소": _곳(u), "글": text[:보는글자], "잘림": len(text) > 보는글자, "것들": out,
                **({"결제화면": True} if self.결제화면 else {}), "알림": 자료말}

    # ---- 누르기
    async def _살핌(self, n):
        """번호가 붙은 것을 지금 다시 본다 → (그것, 지금 정보) 또는 (None, 못 하는 까닭)"""
        me = self.본것.get(int(n)) if str(n).lstrip("-").isdigit() else None
        if me is None:
            return None, {"오류": "그 번호는 지금 화면에 없어요. site_look 으로 화면을 다시 봐야 해요."}
        try:
            now = json.loads(await self.탭.값(_살핌JS % json.dumps(f"{self.표시}:{int(n)}")) or "{}")
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError, OSError, ValueError):
            return None, {"오류": "구름 전용 크롬이 답하지 않았어요."}
        if now.get("gone") or str(now.get("u") or "") != self.본주소 or (me["꼴"] not in ("칸", "고르기") and str(now.get("t") or "") != me["글"]):
            return None, {"오류": "화면이 바뀌어서 하지 않았어요. site_look 으로 화면을 다시 봐야 해요.", "화면바뀜": True}
        return me, now

    async def _찍기(self):
        try:
            r = await self.탭.부름("Page.captureScreenshot", {"format": "jpeg", "quality": 60}, timeout=15)
            return base64.b64decode(r.get("data") or "")
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError, ValueError):
            return b""

    async def _묻기(self, n, me, 일, 값=None):
        q = {"n": int(n), "일": 일, "글": me["글"], "꼴": me["꼴"], "종류": me["종류"], "주소": self.본주소, "표시": self.표시, "때": time.time(),
             "그림": await self._찍기(), "값": 값}
        표 = secrets.token_urlsafe(12)
        self.물음들[표] = q
        while len(self.물음들) > 4:
            self.물음들.pop(next(iter(self.물음들)))
        return {"물음": {"표": 표, "일": 일, "종류": me["종류"], "글": me["글"], "꼴": me["꼴"], "사이트": self.이름(), "제목주소": _곳(self.본주소),
                       "채운칸": list(self.채움), "그림있음": bool(q["그림"])}}

    async def 누르기(self, n):
        """→ 보기() 결과(눌렀음) · {"물음": …}(물어야 해서 누르지 않음) · {"오류"}"""
        async with await self._잠금():
            bad = self._못함()
            if bad:
                return bad
            me, now = await self._살핌(n)
            if me is None:
                return now
            if me["꼴"] in ("칸", "고르기"):
                return {"오류": "그것은 누르는 것이 아니라 채우는 칸이에요. site_type 을 쓰세요."}
            if me.get("밖"):
                return {"오류": "그 링크는 이 사이트 밖으로 나가는 것이라 누르지 않아요."}
            if 확인문.사이트일물음(me["종류"]):
                return await self._묻기(n, me, "누르기")
            return await self._누름(now, me)

    async def 확정(self, 표):
        """확인 카드에서 사용자가 '네'를 누른 뒤에만 불린다 → 결과 글(못 하면 RuntimeError)"""
        async with await self._잠금():
            q = self.물음들.get(str(표 or ""))
            if q is not None:
                q["하는중"] = True                  # 카드가 '하는 중'으로 바뀌어도 이 물음은 버리지 않게
            q = self._물음(표, 꺼냄=True)
            if q is None:
                raise RuntimeError("시간이 지났거나 이미 처리한 일이에요. 하지 않았어요.")
            self._확정중 = True
            try:
                return await self._확정(q)
            finally:
                self._확정중 = False

    async def _확정(self, q):
        bad = self._못함()
        if bad:
            raise RuntimeError(bad["오류"] + " 하지 않았어요.")
        if q["표시"] != self.표시:
            raise RuntimeError("그 뒤에 화면이 바뀌어서 하지 않았어요. 다시 시켜 주세요.")
        me, now = await self._살핌(q["n"])
        if me is None or me["글"] != q["글"] or me["종류"] != q["종류"] or self.본주소 != q["주소"]:
            raise RuntimeError("그 뒤에 화면이 바뀌어서 하지 않았어요. 다시 시켜 주세요.")
        if q["일"] == "채우기":
            r = await self._채움(q["n"], me, now, q["값"])
            if r.get("오류"):
                raise RuntimeError(r["오류"])
            return r["말"]
        self.탭.창글, self.탭.창허락 = [], 1          # 사이트가 '정말 할까요?' 하고 묻는 창 하나에는 '예'(사용자가 방금 허락한 그 일)
        tab = self.탭
        try:
            r = await self._누름(now, me)
        finally:
            tab.창허락 = 0
        asked = [m for a, m in tab.창글 if a == "예"]
        said = f"'{q['글'] or '이름 없는 단추'}' 을(를) 눌렀어요." + (f" 사이트가 '{asked[0][:80]}' 하고 물어서 '예'라고 답했어요." if asked else "")
        if r.get("멈춤") or r.get("오류"):
            return said + " 그 뒤: " + str(r.get("오류"))
        return said + f" 지금 화면은 '{r.get('제목') or r.get('주소')}' 이에요. 이어서 할 일이 있으면 '계속해 줘'라고 말해 주세요."

    async def _누름(self, now, me):
        tab = self.탭
        if now.get("covered"):
            return {"오류": "그 자리가 다른 것에 가려져 있어서 누르지 않았어요. site_look 으로 화면을 다시 봐야 해요."}
        tab.문서, tab.새창 = {}, 0
        tab.창글 = tab.창글 if tab.창허락 else []
        x, y = float(now["x"]), float(now["y"])
        try:
            for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
                await tab.부름("Input.dispatchMouseEvent", {"type": typ, "x": x, "y": y, "button": "none" if typ == "mouseMoved" else "left",
                                                          "buttons": 1 if typ == "mousePressed" else 0, "clickCount": 0 if typ == "mouseMoved" else 1})
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError):
            return {"오류": "구름 전용 크롬이 답하지 않아 누르지 못했어요."}
        self.log(f"사이트 일: 누름({me['종류']} · 글 {len(me['글'])}자)")
        await asyncio.sleep(0.3)
        end = time.time() + 8
        while time.time() < end and not tab.걸림 and not tab.닫힘 and (tab._가는중 or time.time() - tab._조용한때 < 0.5):
            await asyncio.sleep(0.05)
        r = await self._보기()
        if self.본주소.split("#")[0] != str(now.get("u") or "").split("#")[0]:
            self.채움 = []
        if tab is self.탭 and tab.새창:
            r["새창"] = "사이트가 새 창을 열려고 했지만 구름은 새 창을 받지 않아요."
        no = [m for a, m in (tab.창글 if tab is self.탭 else []) if a == "아니요"]
        if no:
            r["사이트가물음"] = f"사이트가 '{no[0][:80]}' 하고 물었지만 구름은 그 창에 '아니요'로 답했어요(그 일은 되지 않았어요)."
        return r

    # ---- 칸 채우기
    async def 쓰기(self, n, 글):
        async with await self._잠금():
            bad = self._못함()
            if bad:
                return bad
            me, now = await self._살핌(n)
            if me is None:
                return now
            if me["꼴"] not in ("칸", "고르기"):
                return {"오류": "그것은 글을 넣는 칸이 아니에요."}
            if me["꼴"] == "칸" and (me.get("막는칸") or 막는칸인가(now.get("c"), now.get("ac"), now.get("pw"))):
                return {"오류": "그 칸(비밀번호·카드 번호·보안 코드·주민번호·인증번호 같은 것)은 구름이 채우지 않아요. 사용자가 직접 넣어야 해요.", "채울수없음": True}
            글 = str(글 or "")[:2000]
            if 확인문.사이트일물음("입력"):
                return await self._묻기(n, me, "채우기", 글)
            return await self._채움(n, me, now, 글)

    async def _채움(self, n, me, now, 글):
        tab, m = self.탭, json.dumps(f"{self.표시}:{int(n)}")
        이름 = str(now.get("lab") or me["글"] or "이름 없는 칸")
        try:
            if me["꼴"] == "고르기":
                got = str(await tab.값(_고르기JS % (m, json.dumps(re.sub(r"\s+", " ", 글).strip()))))
                if not got.startswith("됨:"):
                    return {"오류": "그 고를 것 가운데 그런 것이 없어요."}
                글 = got[2:]
            else:
                if now.get("covered"):
                    return {"오류": "그 칸이 다른 것에 가려져 있어서 채우지 않았어요. site_look 으로 화면을 다시 봐야 해요."}
                if not await tab.값(_비우기JS % m):
                    return {"오류": "그 칸에 글을 넣을 수 없었어요."}
                if not now.get("edit"):
                    await tab.부름("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": "Delete", "code": "Delete", "windowsVirtualKeyCode": 46, "nativeVirtualKeyCode": 46})
                    await tab.부름("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Delete", "code": "Delete", "windowsVirtualKeyCode": 46, "nativeVirtualKeyCode": 46})
                if 글:
                    await tab.부름("Input.insertText", {"text": 글})
        except (크롬통로.오류, 크롬통로.끊김, asyncio.TimeoutError):
            return {"오류": "구름 전용 크롬이 답하지 않아 채우지 못했어요."}
        self.채움 = [x for x in self.채움 if x[0] != 이름][-11:] + [(이름, 글[:200])]
        self.쓴때 = time.time()
        self.log(f"사이트 일: 칸 채움(글 {len(글)}자)")
        return {"ok": True, "말": f"'{이름}' 칸에 넣었어요.", "칸": 이름}


_하나 = {"값": None}


def 하나(log=print):
    if _하나["값"] is None:
        _하나["값"] = 일터(log=log)
    return _하나["값"]
