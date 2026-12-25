/* 공개판 손질 — ① 아직 안 붙인 기능 단추는 자리를 지키되 누르면 안내 ② 처음 설정 카드(AI 연결 고르기) ③ 작업 탭 폴더 열기 ④ 작업 PC 준비 카드.
   화면 본문(index.html)의 함수(eng, $, aiFormOpen, aiKindSet)를 그대로 쓴다. */
(function () {
  "use strict";
  const PAN = window.GUREUM_PAN || {기능: {}};
  const soon = (k) => PAN.기능[k] === "준비중";
  const esc = (t) => String(t == null ? "" : t).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const say = (t) => { try { eng.sys(t); } catch (_) {} };

  // ---- ① 준비 중 단추
  const SOON = [["micBtn", "목소리", "말로 하는 대화는 아직 준비 중이에요. 지금은 아래에 글로 써서 보내 주세요."],
                ["roomBtn", "단톡방", "AI 단톡방은 아직 준비 중이에요. 내가 연결한 AI 들이 함께 일하는 방으로 다음 단계에 붙습니다."],
                ["attachBtn", "첨부", "사진·파일 보내기는 아직 준비 중이에요."],
                ["voBtn", "목소리", "내 목소리만 알아듣기는 말로 하는 대화와 함께 붙어요. 아직 준비 중이에요."]];
  SOON.forEach(([id, key, msg]) => {
    const el = document.getElementById(id);
    if (!el || !soon(key)) return;
    el.title = msg;
    el.addEventListener("click", (ev) => { ev.stopImmediatePropagation(); ev.preventDefault(); say(msg); }, true);
  });
  if (soon("목소리")) { const em = document.getElementById("empty"); if (em) em.textContent = "아래에 글로 써서 보내세요."; }
  if (soon("첨부")) {
    ["dragover", "drop"].forEach((n) => window.addEventListener(n, (ev) => { if (ev.dataTransfer && [...(ev.dataTransfer.types || [])].includes("Files")) { ev.preventDefault(); ev.stopImmediatePropagation(); } }, true));
    window.addEventListener("paste", (ev) => { const fs = ev.clipboardData && ev.clipboardData.files; if (fs && fs.length) { ev.preventDefault(); ev.stopImmediatePropagation(); say(SOON[2][2]); } }, true);
  }

  // ---- ② 처음 설정: 이미 돌리고 있는 AI 에 연결(이 PC 에서 찾기 · 주소 직접 넣기 · 클라우드 열쇠). 구름이 모델을 받아 켜지 않음.
  const G = {st: null, msg: "", bad: false, busy: "", wrap: null, addr: "", key: "", found: null, pick: {}, test: null, why: false};
  async function jget(u) { const r = await fetch(u, {cache: "no-store"}); return r.json(); }
  async function jpost(u, b) { const r = await fetch(u, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b || {})}); try { return await r.json(); } catch (_) { return {ok: false, 오류: "응답을 읽지 못했어요"}; } }

  function close(done) {
    document.body.classList.remove("gsetup-on");
    if (G.wrap) { G.wrap.remove(); G.wrap = null; }
    const inp = document.getElementById("input"); if (inp) { inp.disabled = false; inp.placeholder = "메시지 보내기"; }
    if (done) say("AI 가 연결됐어요. 아래에 글을 써서 말을 걸어 보세요.");
  }
  function open() {
    if (!G.wrap) {
      G.wrap = document.createElement("div"); G.wrap.id = "gsetupWrap";
      const m = document.getElementById("msgs"); m.parentNode.insertBefore(G.wrap, m);
      G.wrap.addEventListener("click", onClick);
      G.wrap.addEventListener("input", (ev) => { const t = ev.target; if (t.id === "gsAddr") G.addr = t.value; else if (t.id === "gsKey") G.key = t.value; });
      G.wrap.addEventListener("change", (ev) => { const t = ev.target; if (t.dataset && t.dataset.gsm) { G.pick[t.dataset.gsm] = t.value; if (G.test && G.test.id === t.dataset.gsm) { G.test = null; draw(); } } });
      G.wrap.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && ev.target.id === "gsAddr") { ev.preventDefault(); find(); } });
    }
    document.body.classList.add("gsetup-on");
    const inp = document.getElementById("input"); if (inp) { inp.disabled = true; inp.placeholder = "먼저 AI 를 연결해 주세요"; }
    draw();
  }
  function rows(list, kind) {
    return `<ul class="gs-list">` + list.map((f, i) => {
      const id = kind + ":" + i, ms = f.모델 || [], sel = G.pick[id] || ms[0] || "", t = G.test && G.test.id === id ? G.test : null;
      let h = `<li><div class="gs-row"><span><b>${esc(f.주소)}</b>${f.프로그램 ? ` <em>${esc(f.프로그램)}</em>` : ""}<br>`
        + (ms.length > 1 ? `<select data-gsm="${id}" aria-label="모델 고르기">${ms.map((m) => `<option${m === sel ? " selected" : ""}>${esc(m)}</option>`).join("")}</select> <small>모델 ${ms.length}개 중 고르기</small>` : `<code>${esc(sel)}</code>`)
        + `</span><button class="sbtn" data-gs="test" data-id="${id}"${G.busy ? " disabled" : ""}>연결 시험</button></div>`;
      if (t && t.busy) h += `<div class="gs-res">실제로 짧은 대화를 해 보는 중이에요… (첫 답까지 몇 초에서 수십 초 걸릴 수 있어요)</div>`;
      else if (t && t.r && t.r.ok) h += `<div class="gs-res ok">✓ 답이 왔어요 — "${esc(String(t.r.답 || "").slice(0, 80))}" · 첫 글자 ${esc(t.r.첫글자_초)}초`
        + ((t.r.알림 || []).length ? `<br>` + t.r.알림.map((a) => "· " + esc(a)).join("<br>") : "")
        + `<br><button class="sbtn ai-pri" data-gs="use" data-id="${id}"${G.busy ? " disabled" : ""}>이 AI 로 시작</button></div>`;
      else if (t && t.r) h += `<div class="gs-res bad">✗ ${esc(t.r.오류 || "연결하지 못했어요.")}</div>`;
      return h + `</li>`;
    }).join("") + `</ul>`;
  }
  function draw() {
    if (!G.wrap) return;
    const s = (G.st && G.st.사양) || {}, no = s.판정 === "없음" || s.판정 === "모자람", local = (G.st && G.st.서버) || [], scanned = !!(G.st && G.st.찾아봄);
    let h = `<div id="gsetup"><h3>구름을 쓰려면 AI 를 하나 연결해 주세요</h3>`
      + `<p>구름은 이미 돌리고 있는 AI 에 연결해서 씁니다. 이 PC 나 집 안 다른 PC 의 AI, 또는 클라우드 AI 를 내 열쇠로 연결할 수 있어요.</p>`
      + `<div class="gs-spec${no ? " no" : ""}"><b>이 PC 그래픽카드</b> — ${esc(s.말 || "확인하지 못했어요.")}`
      + (no ? ` <button class="gs-link" data-gs="why">${G.why ? "접기" : "까닭 보기"}</button>` : "") + `</div>`;
    if (no && G.why) h += `<div class="gs-why"><b>까닭</b> — AI 는 그래픽카드의 그래픽 메모리에 올라가서 돕니다. 가벼운 AI 도 그래픽 메모리 4GB 쯤이 필요해요.<br>`
      + `<b>다음에 할 일</b> — ① 집 안 다른 PC 에 그래픽카드가 있으면 그 PC 에서 AI 를 켜고 아래 '주소 직접 넣기'에 그 PC 의 IP 를 넣으세요. ② 없으면 '클라우드 AI 열쇠'를 연결하세요.</div>`;
    h += `<section><h4>이 PC 에서 켜진 AI</h4>`;
    if (local.length) h += `<p>${local.length > 1 ? `켜져 있는 AI 를 ${local.length}곳 찾았어요. 쓸 것의 [연결 시험]을 눌러 주세요.` : "켜져 있는 AI 를 찾았어요. [연결 시험]을 눌러 주세요."}</p>` + rows(local, "local");
    else h += `<p>${scanned ? "지금 이 PC 에서 켜져 있는 AI 를 찾지 못했어요. LM Studio·Ollama·llama.cpp 같은 프로그램에서 모델을 올리고 서버를 켠 뒤 [다시 찾기]를 눌러 주세요." : "찾는 중이에요…"}</p>`;
    h += `<div class="ai-btns"><button class="sbtn" data-gs="rescan"${G.busy ? " disabled" : ""}>다시 찾기</button></div></section>`;
    h += `<section><h4>주소 직접 넣기</h4><p>이 PC 나 집 안 다른 PC 에서 돌리는 AI 의 주소예요. IP 만 넣어도 그 주소에서 찾아봅니다.</p>`
      + `<div class="gs-in"><input type="text" id="gsAddr" value="${esc(G.addr)}" placeholder="예: 192.168.1.20 또는 192.168.1.20:1234" autocomplete="off" spellcheck="false" aria-label="AI 주소">`
      + `<button class="sbtn ai-pri" data-gs="find"${G.busy ? " disabled" : ""}>찾기</button></div>`
      + `<details class="gs-key"${G.key ? " open" : ""}><summary>열쇠(선택) — 서버가 열쇠를 요구할 때만</summary><input type="password" id="gsKey" value="${esc(G.key)}" placeholder="없으면 비워 두세요" autocomplete="off" aria-label="열쇠"></details>`;
    if (G.busy === "find") h += `<div class="gs-res">그 주소에서 AI 를 찾는 중이에요…</div>`;
    else if (G.found && G.found.ok) h += (G.found.후보.length > 1 ? `<p>그 주소에서 AI 를 ${G.found.후보.length}곳 찾았어요. 쓸 것의 [연결 시험]을 눌러 주세요.</p>` : "") + rows(G.found.후보, "addr") + (G.found.이PC ? "" : `<p class="gs-note">다른 PC 의 AI 에 연결하면 대화 내용이 집 안 네트워크로 그 PC 에 전해집니다.</p>`);
    else if (G.found) h += `<div class="gs-res bad">✗ ${esc(G.found.말 || "찾지 못했어요.")}</div>`;
    h += `</section><section><h4>클라우드 AI 열쇠</h4><p>Claude · GPT · Gemini 를 내 API 키로 연결해요. 쓴 만큼 그 회사에 요금이 나가고, 대화가 그 회사로 전해집니다.</p>`
      + `<div class="ai-btns"><button class="sbtn" data-gs="cloud">열쇠 넣기</button></div></section>`;
    h += `<section><h4>다른 PC 의 구름에 붙어서 쓰기</h4>` + (G.far && G.far.붙음
      ? `<p>이 PC 는 <b>${esc(G.far.PC)}</b> 의 구름에 붙어 있어요. 화면은 새 창으로 열리고, 맨 위에 어느 PC 의 구름인지 보여요.</p><div class="ai-btns"><button class="sbtn ai-pri" data-gs="faropen">${esc(G.far.PC)} 의 구름 열기</button></div></section>`
      : `<p>이미 구름을 쓰는 PC(대표 PC)가 있으면, 이 PC 는 AI 를 연결하지 않고 그 구름에 붙어 같은 대화를 쓸 수 있어요.</p><div class="ai-btns"><button class="sbtn" data-gs="far">붙어서 쓰기</button></div></section>`);
    if (G.msg) h += `<div class="gs-msg${G.bad ? " bad" : ""}">${esc(G.msg)}</div>`;
    const keep = document.activeElement && document.activeElement.id, pos = keep === "gsAddr" || keep === "gsKey" ? document.activeElement.selectionStart : null, top = G.wrap.scrollTop;
    G.wrap.innerHTML = h + `</div>`;
    G.wrap.scrollTop = top;
    if (pos !== null) { const e = document.getElementById(keep); if (e) { e.focus(); try { e.setSelectionRange(pos, pos); } catch (_) {} } }
  }
  function form(kind) {
    document.getElementById("gearBtn").click();
    aiFormOpen(null);
    if (kind) aiKindSet(kind);
    const d = document.getElementById("aiKeyKinds"); if (d && !kind) d.open = true;
    setTimeout(() => document.getElementById("myAiForm").scrollIntoView({block: "start"}), 50);
  }
  function cand(id) {
    const [kind, i] = id.split(":"), list = kind === "local" ? ((G.st && G.st.서버) || []) : ((G.found && G.found.후보) || []);
    const f = list[Number(i)] || {};
    return {종류: "로컬", 주소: f.주소 || "", 모델: G.pick[id] || (f.모델 || [])[0] || "", 생각: true, 열쇠: (kind === "addr" && G.key.trim()) || undefined,
            이름: kind === "local" || (G.found && G.found.이PC) ? "내 PC AI" : "집 안 AI"};
  }
  async function find() {
    if (G.busy) return;
    G.busy = "find"; G.found = null; G.test = null; G.msg = ""; draw();
    let r; try { r = await jpost("/api/setup/find", {주소: G.addr.trim(), 열쇠: G.key.trim() || undefined}); } catch (_) { r = {ok: false, 말: "구름 본체에 닿지 못했어요."}; }
    G.busy = ""; G.found = r; draw();
  }
  async function test(id) {
    G.busy = "test"; G.test = {id, busy: true}; draw();
    let r; try { r = await jpost("/api/brains/test", cand(id)); } catch (_) { r = {ok: false, 오류: "구름 본체에 닿지 못했어요."}; }
    G.busy = ""; G.test = {id, r}; draw();
  }
  async function use(id) {
    G.busy = "use"; G.bad = false; G.msg = "저장하는 중이에요…"; draw();
    const r = await jpost("/api/brains/save", cand(id));
    G.busy = "";
    if (r && r.ok) { eng.S.ui = Object.assign(eng.S.ui || {}, r); close(true); return; }
    G.bad = true; G.msg = "저장하지 못했어요: " + ((r && r.오류) || "알 수 없는 문제"); draw();
  }
  async function onClick(ev) {
    const b = ev.target.closest("[data-gs]"); if (!b || b.disabled) return;
    const k = b.dataset.gs; G.msg = ""; G.bad = false;
    if (k === "why") { G.why = !G.why; draw(); }
    else if (k === "cloud") { form(null); }
    else if (k === "far") { close(false); if (window.GUREUM_FAR_SHOW) window.GUREUM_FAR_SHOW(); }
    else if (k === "faropen") { const r = await jpost("/api/far/open", {}); G.msg = r && r.ok ? "새 창으로 열었어요." : ((r && r.오류) || "열지 못했어요."); G.bad = !(r && r.ok); draw(); }
    else if (k === "find") { find(); }
    else if (k === "rescan") { G.busy = "scan"; G.test = null; draw(); try { G.st = Object.assign(await jget("/api/setup/state"), {찾아봄: true}); } catch (_) {} G.busy = ""; draw(); }
    else if (k === "test") { test(b.dataset.id); }
    else if (k === "use") { use(b.dataset.id); }
  }
  async function check() {
    try { G.st = await jget("/api/setup/state?scan=0"); } catch (_) { return; }
    if (!(G.st && G.st.필요)) return;
    try { G.far = await jget("/api/far/state"); } catch (_) {}
    open();
    try { const full = await jget("/api/setup/state"); if (G.wrap) { G.st = Object.assign(full, {찾아봄: true}); draw(); } } catch (_) {}   // 켜져 있는 AI 찾기는 조금 걸려서 뒤에 채움
  }
  // ---- ③ 작업 탭: 결과 파일이 있는 일에 [폴더 열기] (구름이 만든 문서는 이 PC 의 구름 문서 폴더에 있음)
  const jl = document.getElementById("jobList");
  if (jl) {
    const addOpen = () => {
      const cards = jl.querySelectorAll(".job");
      (typeof jobsCache === "undefined" ? [] : jobsCache).forEach((j, i) => {
        const c = cards[i];
        if (!c || !(j["파일"] || []).length || j["상태"] !== "완료" || c.querySelector("[data-jopen]")) return;
        const d = document.createElement("div"); d.style.cssText = "margin-top:6px;text-align:right";
        d.innerHTML = `<button class="sbtn" data-jopen="${esc(j.id)}" type="button">폴더 열기</button>`;
        c.appendChild(d);
      });
    };
    new MutationObserver(addOpen).observe(jl, {childList: true});
    jl.addEventListener("click", async (ev) => {
      const b = ev.target.closest("[data-jopen]"); if (!b) return;
      const r = await jpost("/api/jobs/open", {id: b.dataset.jopen});
      if (!(r && r.ok)) say((r && r.말) || "폴더를 열지 못했어요.");
    });
  }
  // ---- ④ 작업 PC 준비: 이 PC 안에 구름 전용 우분투를 따로 만들어 웹 일을 거기서 하게 함. 받기·관리자 허용·다시 시작은 사용자가 직접 누를 때만.
  const W = {st: null, chk: null, wrap: null, agree: false, pick: {}, del: null, reboot: false, busy: "", msg: "", bad: false, timer: 0};
  const wOn = PAN.기능["작업PC"] === "켬";
  function wClose() { document.body.classList.remove("gwork-on"); if (W.wrap) { W.wrap.remove(); W.wrap = null; } clearInterval(W.timer); W.timer = 0; W.del = null; W.reboot = false; W.msg = ""; wNote(); }
  async function wOpen() {
    if (!W.wrap) {
      W.wrap = document.createElement("div"); W.wrap.id = "gworkWrap";
      const m = document.getElementById("msgs"); m.parentNode.insertBefore(W.wrap, m);
      W.wrap.addEventListener("click", wClick);
      W.wrap.addEventListener("change", (ev) => { const t = ev.target; if (t.dataset.gw === "agree") W.agree = t.checked; else if (t.dataset.gw === "pick") W.pick[t.value] = t.checked; else return; wDraw(); });
      W.wrap.addEventListener("input", (ev) => { if (ev.target.id === "gwName" && W.del) W.del.name = ev.target.value; });
    }
    document.body.classList.add("gwork-on");
    try { showTab(null); } catch (_) {}
    wDraw();
    await wLoad();
    if (W.st && (W.st.단계 === "없음" || !W.st.단계) && !W.chk) { W.busy = "check"; wDraw(); try { W.chk = await jpost("/api/workpc/check", {}); } catch (_) {} W.busy = ""; wDraw(); }
    if (!W.timer) W.timer = setInterval(wLoad, 1200);
  }
  async function wLoad() { try { W.st = await jget("/api/workpc/state"); } catch (_) { return; } if (W.wrap && !(W.del && document.activeElement && document.activeElement.id === "gwName")) wDraw(); wNote(); }
  function wNote() {
    const n = document.getElementById("workPcNote"), b = document.getElementById("workPcBtn"); if (!n || !b || !W.st) return;
    const d = W.st.단계;
    if (d === "끝") { n.textContent = `준비됨 — 구름 전용 우분투(${W.st.이름})에 크롬과 한글 글꼴이 있어요.`; b.textContent = "열어 보기"; }
    else if (d && d !== "없음") { n.textContent = W.st.멈춤 ? "멈춰 있어요 — 눌러서 이어 하기" : "준비하는 중이에요…"; b.textContent = "이어서 보기"; }
    else { n.textContent = "검색·크롬 같은 웹 일을 이 PC 안의 구름 전용 우분투에서 하게 준비해요."; b.textContent = "작업 PC 준비"; }
  }
  const wMark = (ok) => ok ? `<em class="gw-ok">됨</em>` : `<em class="gw-no">안 됨</em>`;
  function wFirst() {
    const c = (W.chk && W.chk.검사) || null, g = (W.chk && W.chk.받을것) || null;
    let h = `<p>검색·크롬 같은 웹 일을 이 PC 안의 '구름 전용 우분투'에서 하게 준비해요. 내 윈도우 파일과 떨어진 따로 된 자리예요.</p>`;
    if (!c) return h + `<div class="gs-res">${W.busy ? "이 PC 를 살펴보는 중이에요…" : "이 PC 를 살펴보지 못했어요."}</div>` + wBtns(`<button class="sbtn" data-gw="recheck">다시 살펴보기</button>`);
    h += `<section><h4>이 PC 검사</h4><ul class="gs-list">` + c.항목.map((r) => `<li><div class="gs-row"><span><b>${esc(r.이름)}</b> ${esc(r.값)}${r.말 ? `<br><small>${esc(r.말)}</small>` : ""}</span>${wMark(r.ok)}</div></li>`).join("") + `</ul></section>`;
    if (!c.ok) return h + `<div class="gs-res bad">${esc(c.막힘 || "이 PC 에서는 준비할 수 없어요.")}</div>`
      + (c.대신 === "전용크롬" ? `<p class="gs-note">이 PC 에서는 구름 전용 우분투 대신 '안 보이는 전용 크롬'으로 웹 일을 하게 돼요. 따로 받을 것은 없어요.</p>` : "")
      + wBtns(`<button class="sbtn" data-gw="recheck">다시 살펴보기</button>`);
    h += `<section><h4>받을 것</h4><p>구름이 묶어 온 것이 아니라, 이 PC 가 각 회사의 공식 자리에서 직접 받아요.</p><ul class="gs-list">`
      + g.목록.map((r) => r.필수
        ? `<li><div class="gs-row"><span><b>${esc(r.이름)}</b><br><small>${esc(r.자리)}</small></span><em>${r.크기MB ? "약 " + r.크기MB.toLocaleString() + "MB" : "크기 모름"}</em></div></li>`
        : `<li><label class="gw-pick"><input type="checkbox" data-gw="pick" value="${r.이름.indexOf("Claude") >= 0 ? "클로드" : "코덱스"}"${W.pick[r.이름.indexOf("Claude") >= 0 ? "클로드" : "코덱스"] ? " checked" : ""}> <span><b>${esc(r.이름)}</b> 도 깔기 <small>(고른 사람만 · 그 회사 계정이 있어야 써요)</small><br><small>${esc(r.자리)}</small></span></label></li>`).join("")
      + `</ul><p class="gs-note">${esc(g.말)}</p></section>`;
    h += `<section><h4>알아 둘 것</h4><ul class="gw-know">`
      + (c.재부팅필요 ? `<li>윈도우의 리눅스 기능이 꺼져 있어요. 켜려면 <b>관리자 허용 한 번</b>과 <b>윈도우 다시 시작 한 번</b>이 필요해요. 허용 창이 뜨면 직접 [예]를 눌러 주세요(PC 설정에 따라 창 없이 넘어가기도 해요). 다시 시작은 직접 누르실 때만 해요.</li>` : `<li>윈도우의 리눅스 기능이 이미 켜져 있어서 관리자 허용도 다시 시작도 필요 없어요.</li>`)
      + (c.다른배포판.length ? `<li>이미 쓰고 있는 리눅스(${esc(c.다른배포판.join(", "))})와 전체 설정은 건드리지 않아요.</li>` : "")
      + `<li>구름은 <b>${esc(W.st.이름)}</b> 라는 배포판 하나만 만들고, 지울 때도 그것만 지워요.</li></ul>`
      + `<details class="gs-key"><summary>완전히 떨어진 것은 아니에요 — 한계 보기</summary><ul class="gw-know">${(W.st.한계 || []).map((t) => `<li>${esc(t)}</li>`).join("")}</ul></details></section>`;
    h += `<label class="gw-agree"><input type="checkbox" data-gw="agree"${W.agree ? " checked" : ""}> 위 내용을 읽었고, 받아서 까는 데 동의해요.</label>`;
    return h + wBtns(`<button class="sbtn ai-pri" data-gw="start"${W.agree && !W.busy ? "" : " disabled"}>준비 시작</button>`);
  }
  function wRun() {
    const s = W.st, stop = s.멈춤, sym = {끝: "✓", 지금: s.하는중 ? "●" : "■", 남음: "○"};
    let h = `<p>${s.하는중 ? "하는 중이에요. 이 카드를 닫아도 계속돼요." : stop && stop.까닭 === "재부팅" ? "윈도우 다시 시작을 기다리고 있어요." : stop ? "멈춰 있어요." : "이어서 할 준비가 됐어요."}</p><ul class="gw-steps">`
      + s.단계들.map((x) => `<li class="${x.상태 === "끝" ? "done" : x.상태 === "지금" ? "now" : "todo"}"><i>${sym[x.상태]}</i>${esc(x.글)}</li>`).join("") + `</ul>`;
    const r = s.받는중;
    if (s.하는중 && r) h += `<div class="gs-res">${esc(r.무엇)} ${r.받음MB != null ? `받는 중 — ${r.받음MB.toLocaleString()}${r.전체MB ? " / " + r.전체MB.toLocaleString() : ""}MB` : "까는 중…"}</div>`;
    if (stop) h += `<div class="gs-res ${stop.까닭 === "재부팅" ? "ok" : "bad"}">${esc(stop.말)}</div>`;
    if (stop && stop.까닭 === "재부팅") {
      h += W.reboot ? `<div class="gw-sure"><b>하던 일을 모두 저장하셨나요?</b> 누르면 30초 뒤 윈도우가 다시 시작해요. 켜진 뒤 구름을 다시 열면 이어서 해요.`
          + `<div class="ai-btns"><button class="sbtn ai-pri" data-gw="reboot2">네, 다시 시작</button><button class="sbtn" data-gw="reboot0">아니요</button></div></div>`
        : wBtns(`<button class="sbtn ai-pri" data-gw="reboot1">지금 다시 시작</button><button class="sbtn" data-gw="cont">다시 시작했어요 · 이어 하기</button>`);
    } else if (stop) h += wBtns(`<button class="sbtn ai-pri" data-gw="cont">이어 하기</button>` + (s.만든배포판 ? `<button class="sbtn" data-gw="redo">다시 깔기</button>` : ""));
    else h += wBtns("");
    if ((s.진행 || []).length) h += `<details class="gs-key"><summary>진행 기록</summary><ul class="gw-log">${s.진행.map((x) => `<li><code>${esc(x.때)}</code> ${esc(x.글)}</li>`).join("")}</ul></details>`;
    return h;
  }
  function wDone() {
    return `<div class="gs-res ok">✓ 준비됐어요. 구름 전용 우분투(${esc(W.st.이름)})에 크롬과 한글 글꼴이 깔려 있어요.${W.st.크롬판 ? `<br><small>${esc(W.st.크롬판)}</small>` : ""}</div>`
      + `<p class="gs-note">크롬 로그인이 필요한 일은 이 앱 안에 그 로그인 창만 띄워서 본인이 직접 넣게 돼요(다음 단계에 붙어요).</p>`
      + wBtns(`<button class="sbtn" data-gw="redo">다시 깔기</button><button class="sbtn gw-danger" data-gw="del">지우기</button>`);
  }
  function wDel() {
    const d = W.del;
    let h = `<div class="gw-sure"><b>${d.다시깔기 ? "지우고 새로 깔기" : "지우기"}</b><p>${esc(d.말)}</p>`
      + ((d.남는것 || []).length ? `<p class="gs-note">그대로 두는 것: ${esc(d.남는것.join(", "))} · 윈도우의 리눅스 기능(WSL)</p>` : `<p class="gs-note">윈도우의 리눅스 기능(WSL) 자체는 지우지 않아요.</p>`);
    if (!d.토큰2) h += `<div class="gs-in"><input type="text" id="gwName" value="${esc(d.name || "")}" placeholder="${esc(d.대상)} 를 그대로 적어 주세요" autocomplete="off" spellcheck="false" aria-label="지울 배포판 이름"><button class="sbtn ai-pri" data-gw="del2">다음</button></div>`;
    else h += `<p><b>${esc(d.말2)}</b></p><div class="ai-btns"><button class="sbtn gw-danger" data-gw="del3">${d.다시깔기 ? "정말 지우고 새로 깔기" : "정말 지우기"}</button><button class="sbtn" data-gw="del0">그만두기</button></div>`;
    return h + (d.토큰2 ? "" : `<div class="ai-btns"><button class="sbtn" data-gw="del0">그만두기</button></div>`) + `</div>`;
  }
  const wBtns = (inner) => `<div class="ai-btns">${inner}<button class="sbtn" data-gw="close">닫기</button></div>`;
  function wDraw() {
    if (!W.wrap) return;
    const s = W.st, top = W.wrap.scrollTop;
    let h = `<div id="gwork"><h3>작업 PC 준비</h3>`;
    if (!s) h += `<div class="gs-res">불러오는 중이에요…</div>`;
    else if (W.del) h += wDel();
    else if (s.단계 === "끝") h += wDone();
    else if (!s.단계 || s.단계 === "없음") h += wFirst();
    else h += wRun();
    if (W.msg) h += `<div class="gs-msg${W.bad ? " bad" : ""}">${esc(W.msg)}</div>`;
    W.wrap.innerHTML = h + `</div>`;
    W.wrap.scrollTop = top;
    if (W.del && !W.del.토큰2) { const e = document.getElementById("gwName"); if (e && W.del.focus) { e.focus(); W.del.focus = false; } }
  }
  async function wClick(ev) {
    const b = ev.target.closest("[data-gw]"); if (!b || b.tagName !== "BUTTON") return;
    const k = b.dataset.gw, tell = (r) => { W.msg = (r && r.말) || ""; W.bad = !(r && r.ok); };
    if (k === "close") return wClose();
    if (k === "recheck") { W.chk = null; W.busy = "check"; wDraw(); try { W.chk = await jpost("/api/workpc/check", {}); } catch (_) {} W.busy = ""; return wDraw(); }
    if (k === "start") { W.busy = "start"; wDraw(); const r = await jpost("/api/workpc/start", {동의: W.agree === true, 선택: Object.keys(W.pick).filter((x) => W.pick[x])}); W.busy = ""; tell(r); if (r && r.ok) W.msg = ""; return wLoad(); }
    if (k === "cont") { tell(await jpost("/api/workpc/continue", {})); if (!W.bad) W.msg = ""; return wLoad(); }
    if (k === "reboot1") { W.reboot = true; return wDraw(); }
    if (k === "reboot0") { W.reboot = false; return wDraw(); }
    if (k === "reboot2") { W.reboot = false; tell(await jpost("/api/workpc/reboot", {확인: true})); return wDraw(); }
    if (k === "del" || k === "redo") { const r = await jpost("/api/workpc/delete", {다시깔기: k === "redo"}); if (!(r && r.ok)) { tell(r); return wDraw(); } W.msg = ""; W.del = Object.assign(r, {다시깔기: k === "redo", name: "", focus: true}); return wDraw(); }
    if (k === "del0") { W.del = null; W.msg = ""; return wDraw(); }
    if (k === "del2") { const r = await jpost("/api/workpc/delete", {토큰: W.del.토큰, 이름: W.del.name || ""}); if (!(r && r.ok)) { tell(r); W.del.focus = true; return wDraw(); } W.msg = ""; W.del.토큰2 = r.토큰; W.del.말2 = r.말; return wDraw(); }
    if (k === "del3") { const r = await jpost("/api/workpc/delete", {토큰2: W.del.토큰2}); W.del = null; W.chk = null; tell(r); await wLoad(); if (W.st && W.st.단계 === "없음") { try { W.chk = await jpost("/api/workpc/check", {}); } catch (_) {} wDraw(); } }
  }
  if (wOn) {
    const ai = document.getElementById("aiSet");
    if (ai) {
      const row = document.createElement("div"); row.className = "set"; row.id = "workPcSet";
      row.innerHTML = `<div>작업 PC<small id="workPcNote">검색·크롬 같은 웹 일을 이 PC 안의 구름 전용 우분투에서 하게 준비해요.</small></div><button class="sbtn" id="workPcBtn" type="button">작업 PC 준비</button>`;
      ai.parentNode.insertBefore(row, ai.nextSibling);
      row.querySelector("#workPcBtn").addEventListener("click", wOpen);
    }
    // 하던 준비가 있으면(다시 시작한 뒤 포함) 켜자마자 카드를 띄워 이어서 보여 줌
    jget("/api/workpc/state").then((st) => { W.st = st; wNote(); if (st && st.단계 && st.단계 !== "없음" && st.단계 !== "끝") wOpen(); }).catch(() => {});
  }
  // ---- ⑤ 로그인 창: 구름이 띄운 크롬의 로그인 화면만 앱 안에 보여 주고, 누른 자리·친 글자를 그대로 넘김. 넣은 글자는 여기에도 남기지 않음(보내고 바로 비움).
  const L = {wrap: null, id: "", tok: "", n: 0, w: 480, h: 640, on: false, url: "", name: "", head: "", bye: "", info: null, msg: "", bad: false, note: "", stop: ""};
  const LKEYS = ["Enter", "Tab", "Backspace", "Delete", "Escape", "ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown", "Home", "End", "PageUp", "PageDown"];
  function lSend(what) {
    if (!L.on) return;
    fetch("/api/loginwin/input", {method: "POST", headers: {"Content-Type": "application/json", "X-Gureum-Win": L.tok}, body: JSON.stringify({id: L.id, 일: what})}).catch(() => {});
  }
  function lHead() {
    const h = L.wrap && L.wrap.querySelector(".gl-site"); if (!h) return;
    const i = L.info || {};
    h.innerHTML = `<b>${esc(i.사이트 || (L.n ? "사이트 이름이 없는 화면" : "여는 중…"))}</b><em class="${i.잠김 ? "gw-ok" : "gw-no"}">${i.사이트 ? (i.잠김 ? "보안 연결" : "보안 연결 아님") : ""}</em>`
      + (i.막음 || i.새창 ? `<small>이 화면이 열려던 것 ${(i.막음 || 0) + (i.새창 || 0)}개를 막았어요(이 PC·집 안 주소, 새 창).</small>` : "");
  }
  function lDraw() {
    if (!L.wrap) return;
    L.wrap.innerHTML = `<div id="glogin"><h3>${esc(L.head || ((L.name || "로그인") + " 로그인"))}</h3>
      <p class="gs-note">${esc(L.note || "여기에 넣는 글자는 구름이 저장하지도, 기록하지도, AI 에게 보여 주지도 않아요.")}</p>
      <div class="gl-site"></div>
      <div class="gl-screen" style="max-width:${L.w}px"><img id="glImg" alt="로그인 화면" draggable="false"><input id="glKeys" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="로그인 화면에 넣을 글자"></div>
      ${L.msg ? `<div class="gs-msg${L.bad ? " bad" : ""}">${esc(L.msg)}</div>` : ""}
      <p class="gs-note">${esc(L.stop || "사이트가 이 창에서의 로그인을 막으면 구름은 돌아가는 길을 쓰지 않아요.")}</p>
      <div class="ai-btns"><button class="sbtn" data-gl="back">뒤로</button><button class="sbtn" data-gl="reload">다시 읽기</button><button class="sbtn" data-gl="blocked">막혔어요</button><button class="sbtn ai-pri" data-gl="close">다 했어요, 닫기</button></div></div>`;
    lHead();
    const img = L.wrap.querySelector("#glImg"), keys = L.wrap.querySelector("#glKeys");
    if (L.url) img.src = L.url;
    const at = (ev) => { const r = img.getBoundingClientRect(); return {x: Math.round((ev.clientX - r.left) * L.w / Math.max(1, r.width)), y: Math.round((ev.clientY - r.top) * L.h / Math.max(1, r.height))}; };
    img.addEventListener("mousedown", (ev) => { ev.preventDefault(); keys.focus({preventScroll: true}); lSend({종류: "마우스", 일: "누름", ...at(ev)}); });
    img.addEventListener("mouseup", (ev) => { ev.preventDefault(); lSend({종류: "마우스", 일: "뗌", ...at(ev)}); });
    img.addEventListener("wheel", (ev) => { ev.preventDefault(); lSend({종류: "휠", ...at(ev), dy: ev.deltaY}); }, {passive: false});
    const flush = () => { const v = keys.value; keys.value = ""; if (v) lSend({종류: "글", 글: v}); };
    keys.addEventListener("input", (ev) => { if (!ev.isComposing) flush(); });
    keys.addEventListener("compositionend", flush);
    keys.addEventListener("keydown", (ev) => {
      if (ev.isComposing) return;
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "a") { ev.preventDefault(); lSend({종류: "전체선택"}); return; }
      if (LKEYS.includes(ev.key)) { ev.preventDefault(); flush(); lSend({종류: "글쇠", 글쇠: ev.key, 보조: (ev.altKey ? 1 : 0) | (ev.ctrlKey ? 2 : 0) | (ev.shiftKey ? 8 : 0)}); }
    });
  }
  function lClose(why, bad) {
    const was = L.on; L.on = false;
    if (was) fetch("/api/loginwin/close", {method: "POST", headers: {"Content-Type": "application/json", "X-Gureum-Win": L.tok}, body: JSON.stringify({id: L.id})}).catch(() => {});
    if (L.url) { URL.revokeObjectURL(L.url); L.url = ""; }
    L.id = ""; L.tok = ""; L.n = 0; L.info = null;
    document.body.classList.remove("glogin-on");
    if (L.wrap) { L.wrap.remove(); L.wrap = null; }
    if (why) say(why);
    return !bad;
  }
  async function lBlocked() {
    if (!L.on) return;
    let r = null;
    try { r = await (await fetch("/api/loginwin/blocked", {method: "POST", headers: {"Content-Type": "application/json", "X-Gureum-Win": L.tok}, body: JSON.stringify({id: L.id})})).json(); } catch (_) {}
    L.on = false;
    lClose((r && r.말) || "이 사이트가 자동 크롬을 막았어요.", true);
  }
  async function lLoop(id) {
    while (L.on && L.id === id) {
      let r;
      try { r = await fetch(`/api/loginwin/frame?id=${encodeURIComponent(id)}&after=${L.n}&wait=10`, {cache: "no-store", headers: {"X-Gureum-Win": L.tok}}); }
      catch (_) { await new Promise((ok) => setTimeout(ok, 800)); continue; }
      if (!L.on || L.id !== id) return;
      if (r.status === 204) continue;
      if (r.status !== 200) { let why = "로그인 창이 닫혔어요."; try { const d = await r.json(); if (d && d.까닭) why = "로그인 창이 닫혔어요. " + d.까닭; } catch (_) {} L.on = false; lClose(why, true); return; }
      L.n = parseInt(r.headers.get("X-N") || "0", 10) || L.n;
      try { L.info = JSON.parse(r.headers.get("X-Info") || "{}"); } catch (_) {}
      const old = L.url; L.url = URL.createObjectURL(await r.blob());
      const img = L.wrap && L.wrap.querySelector("#glImg"); if (img) img.src = L.url;
      if (old) setTimeout(() => URL.revokeObjectURL(old), 500);
      lHead();
    }
  }
  async function lOpen(site) {
    if (L.on) lClose();
    L.wrap = document.createElement("div"); L.wrap.id = "gloginWrap";
    const m = document.getElementById("msgs"); m.parentNode.insertBefore(L.wrap, m);
    L.wrap.addEventListener("click", (ev) => {
      const k = ev.target && ev.target.dataset && ev.target.dataset.gl;
      if (k === "close") lClose(L.bye || "로그인 창을 닫았어요. 연결됐는지는 구름이 따로 확인해요.");
      else if (k === "blocked") lBlocked();
      else if (k === "back") lSend({종류: "뒤로"});
      else if (k === "reload") lSend({종류: "다시읽기"});
    });
    document.body.classList.add("glogin-on");
    try { showTab(null); } catch (_) {}
    L.w = Math.max(320, Math.min(520, L.wrap.clientWidth - 30)); L.h = Math.max(420, Math.min(760, window.innerHeight - 330));
    L.name = ""; L.head = ""; L.bye = ""; L.msg = "화면을 여는 중이에요…"; L.bad = false; lDraw();
    let o;
    try { o = await jpost("/api/loginwin/open", {사이트: site, 너비: L.w, 높이: L.h}); } catch (_) { o = {ok: false, 오류: "로그인 창을 열지 못했어요."}; }
    if (!o || !o.ok) { lClose((o && o.오류) || "로그인 창을 열지 못했어요.", true); return false; }
    let a;
    try { a = await jpost("/api/loginwin/attach", {id: o.id, 열쇠: o.열쇠}); } catch (_) { a = null; }
    if (!a || !a.ok) { lClose((a && a.오류) || "로그인 창에 붙지 못했어요.", true); return false; }
    L.id = o.id; L.tok = a.표; L.w = o.너비; L.h = o.높이; L.name = o.이름; L.head = o.머리 || ""; L.bye = o.닫는말 || ""; L.note = o.안내 || ""; L.stop = o.막힘안내 || ""; L.n = 0; L.on = true; L.msg = ""; lDraw();
    lLoop(o.id);
    return true;
  }
  window.GureumLogin = {open: lOpen, close: () => lClose(), state: () => ({on: L.on, n: L.n, info: L.info, name: L.name, w: L.w, h: L.h})};
  window.GureumWork = {open: wOpen, close: wClose, state: () => W};
  window.GureumSetup = {open: () => check(), state: () => G};
  // 설정 화면에서 AI 를 저장하면(처음 설정이 떠 있는 동안) 카드를 닫음
  setInterval(() => { if (G.wrap && eng.S.ui && eng.S.ui["두뇌"]) close(true); }, 800);
  check();
})();

// 아래에 붙는 카드 칸이 커지거나 사라지면 대화 칸 높이가 바뀐다. 맨 아래를 보고 있었으면 계속 맨 아래를 보게 한다
// (안 그러면 카드가 뜨는 순간 마지막 말이 가려지고, [네] 뒤의 결과 말도 스크롤해야 보인다).
(function () {
  const m = document.getElementById("msgs");
  if (!m || !window.ResizeObserver) return;
  let near = true, h = m.clientHeight;
  // 높이가 막 바뀐 참(아직 아래 ResizeObserver 가 돌기 전)에 온 스크롤 알림은 세지 않는다 — 그때 잰 값은 '카드가 떠서 가려진' 값이라 맨 아래가 아닌 것으로 잘못 본다
  m.addEventListener("scroll", () => { if (m.clientHeight === h) near = m.scrollHeight - m.scrollTop - m.clientHeight < 80; }, {passive: true});
  new ResizeObserver(() => { if (m.clientHeight === h) return; h = m.clientHeight; if (near) m.scrollTop = m.scrollHeight; }).observe(m);
})();

// ---- 폰·다른 기기 연결(기기 관문). 설정의 그 구역을 이 판에 맞게 다시 그린다.
// 이 PC(대표 PC) 화면: 켜기·집 밖에서 쓰기·QR·붙은 기기 목록(권한·끊기). 붙은 기기(폰·다른 PC) 화면: 안내만.
(function () {
  const set = document.getElementById("phoneSet");
  if (!set) return;
  const far = (window.GUREUM_PAN || {}).붙은기기;
  const E = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const el = (id) => document.getElementById(id);
  const get = async (p) => { try { const r = await fetch(p, {cache: "no-store"}); return r.ok ? await r.json() : null; } catch (_) { return null; } };
  const post = async (p, b) => {
    try { return await (await fetch(p, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b || {})})).json(); }
    catch (_) { return {ok: false, 오류: "구름 본체에 닿지 못했어요."}; }
  };
  if (far) {
    set.innerHTML = `<div>폰·다른 기기 연결<small>지금 이 화면은 '${E(far.이름)}'에서 대표 PC 의 구름에 붙어 보고 있어요. 같은 대화가 그대로 보여요.<br>`
      + `기기를 붙이거나 끊는 일, AI 연결, 메일·로그인처럼 비밀번호나 열쇠를 넣는 일, 지우는 일은 구름이 켜져 있는 PC(대표 PC) 화면에서 해 주세요.</small></div>`;
    if (/GureumPhone\//.test(navigator.userAgent)) set.innerHTML += `<div class="ai-btns"><a class="sbtn" href="gureum://app/settings">폰 앱 설정(앱 잠금 · 연결 지우기)</a></div>`;   // 폰 앱이 이 주소를 가로채 자기 설정을 연다
    window.phoneDevs = async () => {};
    return;
  }
  set.innerHTML = `<div>폰·다른 기기 연결<small>내 폰이나 내 다른 PC 를 이 PC 의 구름에 붙여 같은 화면·같은 대화를 써요. 만든 곳의 서버를 거치지 않고 이 PC 와 바로 이어져요.<br>`
    + `그래서 이 PC 와 구름이 켜져 있어야 쓸 수 있고, 폰 알림은 폰의 구름 앱이 켜져 있을 때만 와요.</small></div>`
    + `<label class="gate-row"><input type="checkbox" id="gateOn"><span>폰·다른 기기 연결 켜기<small>같은 집 공유기(와이파이·랜선)에 물린 기기만 붙을 수 있어요.</small></span></label>`
    + `<label class="gate-row"><input type="checkbox" id="gateFar"><span>집 밖에서도 쓰기<small>내 테일스케일(Tailscale) 계정으로 이어요. 공유기 포트는 열지 않아요.</small></span></label>`
    + `<div id="gateSt" class="qr-sub"></div>`
    + `<div class="ai-btns"><button class="sbtn" type="button" id="phoneQrBtn">QR 띄우기</button></div>`
    + `<div id="phoneQrBox" class="qr-box" hidden></div><div id="phoneDevs"></div>`;
  const 권한말 = {보기: "보기만", 대화: "대화까지", 확인: "확인 단추까지"};
  let timer = null, until = 0;
  const stop = () => { if (timer) clearInterval(timer); timer = null; };

  function show(s) {
    if (!s) return;
    el("gateOn").checked = !!s.켜짐; el("gateFar").checked = !!s.밖에서; el("gateFar").disabled = !s.켜짐; el("phoneQrBtn").disabled = !s.듣는중;
    let t = "";
    if (s.오류) t = `<span class="ai-st bad">${E(s.오류)}</span>`;
    else if (!s.켜짐) t = "꺼져 있어요. 켜기 전에는 이 PC 밖에서 구름에 닿는 길이 없어요.";
    else {
      t = `켜져 있어요(포트 ${E(s.포트)}). 폰이 못 붙으면 윈도우 방화벽이 막는 거예요 — 구름 폴더의 '기기연결_방화벽_열기.bat' 을 한 번 실행해 주세요(개인 네트워크에서 이 포트 하나만 열어요).`;
      if (s.밖에서) t += "<br>" + (!s.테일깔림 ? `집 밖에서 쓰려면 이 PC 와 폰에 테일스케일을 깔고 같은 계정으로 로그인해 주세요. 구름이 대신 깔지는 않아요. <a href="https://tailscale.com/download" target="_blank" rel="noopener noreferrer">공식 설치 안내 열기</a>`
        : !s.테일주소있음 ? "테일스케일이 꺼져 있거나 로그인 전이에요. 켜고 로그인하면 스스로 이어져요."
        : "집 밖에서도 붙을 수 있어요(폰에도 테일스케일이 켜져 있어야 해요). 폰은 다음에 붙을 때 밖 주소를 스스로 배워요.");
    }
    el("gateSt").innerHTML = t;
  }
  const load = async () => show(await get("/api/gate/state"));
  el("gateOn").onchange = async () => { el("gateSt").textContent = "바꾸는 중…"; const r = await post("/api/gate/set", {켜기: el("gateOn").checked}); show(r); if (!el("gateOn").checked) { stop(); el("phoneQrBox").hidden = true; } window.phoneDevs(); };
  el("gateFar").onchange = async () => { el("gateSt").textContent = "바꾸는 중…"; show(await post("/api/gate/set", {밖에서: el("gateFar").checked})); };

  window.phoneDevs = async function () {
    load();
    const box = el("phoneDevs"), d = await get("/api/phone/devices"), xs = d && d.기기;
    if (!xs) { box.innerHTML = ""; return; }
    box.innerHTML = xs.length ? '<div class="qr-sub" style="margin-top:10px">붙어 있는 기기</div>' + xs.map((x) => `<div class="ai-item"><div>${E(x.이름 || "기기")} <small>${x.종류 === "PC" ? "다른 PC" : "폰"} · 붙인 때 ${E(x.등록 || "-")} · 마지막 ${E(x.마지막 || "아직 없음")}</small></div>`
      + `<div class="ai-btns"><select class="gate-perm" data-dev="${E(x.기기)}" title="이 기기가 할 수 있는 일">${Object.keys(권한말).map((k) => `<option value="${k}"${k === x.권한 ? " selected" : ""}>${권한말[k]}</option>`).join("")}</select>`
      + `<button class="sbtn" type="button" data-del="${E(x.기기)}" data-name="${E(x.이름 || "기기")}">끊기</button></div></div>`).join("")
      : '<div class="qr-sub" style="margin-top:8px">붙어 있는 기기가 아직 없어요.</div>';
    box.querySelectorAll("select.gate-perm").forEach((s) => { s.onchange = async () => { await post("/api/gate/perm", {device: s.dataset.dev, 권한: s.value}); window.phoneDevs(); }; });
    box.querySelectorAll("[data-del]").forEach((b) => { b.onclick = async () => {
      if (!confirm(`'${b.dataset.name}' 을(를) 끊을까요? 그 기기는 QR 로 다시 붙여야 해요.`)) return;
      await post("/api/phone/remove", {device: b.dataset.del}); window.phoneDevs();
    }; });
  };

  el("phoneQrBtn").onclick = async () => {
    stop();
    const box = el("phoneQrBox"); box.hidden = false; box.innerHTML = '<div class="qr-sub">QR 만드는 중…</div>';
    const r = await post("/api/phone/qr", {});
    if (!r.ok) { box.innerHTML = `<div class="ai-st bad">${E(r.오류 || "QR 을 만들지 못했어요.")}</div>`; return; }
    until = Date.now() + (r.분 || 10) * 60000;
    box.innerHTML = `${r.svg}<div class="qr-sub" id="qrLeft"></div><div class="qr-sub" id="qrWait"></div>`
      + `<div class="qr-sub">폰: 구름 앱의 [QR 찍기]로 이 QR 을 찍으세요. 그다음 이 PC 화면에 뜨는 카드에서 [붙이기]를 눌러야 붙어요.<br>`
      + `다른 PC: 그 PC 의 구름에서 '대표 PC 에 붙어서 쓰기'를 고르고 아래 연결 글을 붙여 넣으세요.<br>새 QR 을 띄우면 앞의 QR 은 못 써요. ${E(r.주소)}</div>`
      + `<div class="ai-btns" style="justify-content:center"><button class="sbtn" type="button" id="qrCopy">연결 글 복사(다른 PC 용)</button></div>`;
    el("qrCopy").onclick = async () => { try { await navigator.clipboard.writeText(r.링크); el("qrCopy").textContent = "복사했어요 — 10분 안에 한 번만 쓸 수 있어요"; } catch (_) { el("qrCopy").textContent = "복사하지 못했어요"; } };
    const tick = async () => {
      const left = Math.max(0, Math.round((until - Date.now()) / 1000)), e = el("qrLeft");
      if (e) e.textContent = left ? `${Math.floor(left / 60)}분 ${left % 60}초 동안 쓸 수 있어요` : "시간이 지났어요 — QR 을 다시 띄워 주세요";
      if (!left) { stop(); const g = box.querySelector("svg"); if (g) g.style.opacity = ".25"; return; }
      const st = await get("/api/phone/qr/status");
      if (st && st.연결) { stop(); box.innerHTML = `<div class="qr-ok">✓ ${E(st.연결.이름 || "기기")} 붙었어요</div>`; window.phoneDevs(); return; }
      const w = el("qrWait"), x = st && st.기다림 && st.기다림[0];
      if (!w) return;
      if (!x) { w.innerHTML = ""; w.dataset.c = ""; return; }
      if (w.dataset.c === x.카드) return;
      // 대화 화면의 '새 기기 붙이기' 카드와 같은 카드 — 설정 화면을 보고 있어도 여기서 바로 누를 수 있게(이 PC 화면에서만 보임)
      w.dataset.c = x.카드;
      w.innerHTML = `<div class="gate-ask"><b>'${E(x.이름)}' (${x.종류 === "PC" ? "다른 PC" : "폰"}) 이(가) 붙으려고 해요.</b><br>지금 내가 붙이려던 기기가 맞으면 [붙이기]를 눌러 주세요.`
        + `<div class="ai-btns" style="justify-content:center"><button class="sbtn" type="button" data-a="1">붙이기</button><button class="sbtn" type="button" data-a="0">거절</button></div></div>`;
      w.querySelectorAll("button").forEach((b) => { b.onclick = async () => {
        w.querySelectorAll("button").forEach((y) => { y.disabled = true; });
        await post("/api/kbs/card/act", {id: x.카드, 동작: "답", 허락: b.dataset.a === "1"});
        if (b.dataset.a !== "1") { w.innerHTML = "붙이지 않았어요."; }
        tick();
      }; });
    };
    tick(); timer = setInterval(tick, 2000);
  };
  load();
})();

// ---- 붙어서 보는 화면(폰·다른 PC): 맨 위에 '어느 PC 의 구름인지' 띠 + 대표 PC 가 꺼지면 알리고, 다시 켜지면 저절로 이어짐
(function () {
  const far = (window.GUREUM_PAN || {}).붙은기기;
  if (!far) return;
  const E = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const pc = far.대표PC || "대표 PC";
  document.title = `구름 — ${pc}`;
  const bar = document.createElement("div");
  bar.id = "farBar";
  bar.innerHTML = `<b>${E(pc)}</b> 의 구름 <span>· 이 기기(${E(far.이름)})는 붙어서 보는 중</span>`;
  document.body.prepend(bar);
  document.body.classList.add("far-on");
  const veil = document.createElement("div");
  veil.id = "farDown"; veil.hidden = true;
  document.body.appendChild(veil);
  let down = false;
  async function ping() {
    let ok = false, why = "";
    try { const r = await fetch("/gate/hello", {cache: "no-store"}); ok = r.ok; if (!ok) { try { why = ((await r.json()) || {}).오류 || ""; } catch (_) {} } } catch (_) {}
    if (ok && down) { location.reload(); return; }                      // 다시 닿으면 화면을 새로 읽어 대화를 이어 감
    if (!ok && !down) {
      veil.innerHTML = `<div><b>${E(pc)} 에 닿지 못하고 있어요</b><p>${E(why || "대표 PC 와 그 구름이 켜져 있는지, 같은 공유기(또는 같은 테일스케일)에 있는지 확인해 주세요.")}</p><p class="s">다시 이어 보는 중… 켜지면 저절로 이어져요.</p></div>`;
    }
    down = !ok; veil.hidden = ok;
  }
  setInterval(ping, 6000);
})();

// ---- 이 PC 를 다른 PC(대표 PC)의 구름에 붙여 쓰기: 설정의 '폰·다른 기기 연결' 아래 + 처음 설정 카드에서 가는 길
(function () {
  if ((window.GUREUM_PAN || {}).붙은기기) return;
  const host = document.getElementById("phoneSet");
  if (!host) return;
  const E = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const get = async (p) => { try { const r = await fetch(p, {cache: "no-store"}); return r.ok ? await r.json() : null; } catch (_) { return null; } };
  const post = async (p, b) => { try { return await (await fetch(p, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b || {})})).json(); } catch (_) { return {ok: false, 오류: "구름 본체에 닿지 못했어요."}; } };
  const set = document.createElement("div");
  set.className = "set"; set.id = "farSet"; set.style.display = "block";
  host.after(set);
  let timer = null, msg = "", bad = false, text = "";
  function draw(s) {
    if (!s) return;
    const 짝 = s.짝 || {};
    let h = `<div>다른 PC 의 구름에 붙어서 쓰기<small>이미 구름을 쓰는 PC(대표 PC)가 있으면, 이 PC 는 AI 를 따로 연결하지 않고 그 구름에 붙어 같은 대화를 쓸 수 있어요. 대표 PC 가 켜져 있어야 해요.</small></div>`;
    if (s.붙음) {
      h += `<div class="qr-sub" style="margin-top:8px"><b>${E(s.PC)}</b> 의 구름에 붙어 있어요(붙인 때 ${E(s.붙인때 || "-")}). 화면은 새 창으로 열리고, 맨 위에 어느 PC 의 구름인지 보여요.</div>`
        + `<div class="ai-btns"><button class="sbtn ai-pri" type="button" data-f="open">${E(s.PC)} 의 구름 열기</button><button class="sbtn" type="button" data-f="forget">연결 지우기</button></div>`;
    } else if (짝.상태 === "기다림") {
      h += `<div class="gate-ask"><b>${E(짝.말)}</b><br>대표 PC 에서 누를 때까지 기다리는 중이에요(10분).</div>`;
    } else {
      h += `<div class="gs-in" style="margin-top:8px"><input type="text" id="farLink" placeholder="대표 PC 에서 복사한 연결 글 붙여 넣기" autocomplete="off" spellcheck="false" aria-label="연결 글"><button class="sbtn ai-pri" type="button" data-f="pair">붙이기</button></div>`
        + `<div class="qr-sub">대표 PC 의 구름 설정 → 폰·다른 기기 연결 → [QR 띄우기] → [연결 글 복사]. 연결 글은 10분 동안 한 번만 쓸 수 있어요.</div>`;
      if (짝.상태 === "거절" || 짝.상태 === "실패") h += `<div class="ai-st bad">${E(짝.말)}</div>`;
    }
    if (msg) h += `<div class="ai-st${bad ? " bad" : ""}">${E(msg)}</div>`;
    const keep = document.activeElement && document.activeElement.id === "farLink";
    if (document.getElementById("farLink")) text = document.getElementById("farLink").value;
    set.innerHTML = h;
    const inp = document.getElementById("farLink");
    if (inp) { inp.value = text; if (keep) inp.focus(); }
    set.querySelectorAll("[data-f]").forEach((b) => { b.onclick = () => act(b.dataset.f); });
    if (짝.상태 === "기다림" && !timer) timer = setInterval(load, 2000);
    if (짝.상태 !== "기다림" && timer) { clearInterval(timer); timer = null; }
  }
  async function load() { draw(await get("/api/far/state")); }
  async function act(k) {
    msg = ""; bad = false;
    if (k === "pair") {
      const v = (document.getElementById("farLink") || {}).value || "";
      const r = await post("/api/far/pair", {링크: v});
      if (r.ok) text = ""; else { msg = r.오류 || "붙이지 못했어요."; bad = true; }
    } else if (k === "open") {
      const r = await post("/api/far/open", {});
      msg = r.ok ? "새 창으로 열었어요." : (r.오류 || "열지 못했어요."); bad = !r.ok;
    } else if (k === "forget") {
      if (!confirm("이 PC 에 저장한 연결을 지울까요? 대표 PC 의 기기 목록에서도 이 PC 를 끊어 주세요.")) return;
      await post("/api/far/forget", {});
    }
    load();
  }
  window.GUREUM_FAR_SHOW = () => { const g = document.getElementById("gearBtn"); if (g) g.click(); setTimeout(() => { set.scrollIntoView({block: "start"}); const i = document.getElementById("farLink"); if (i) i.focus(); }, 300); };
  load();
})();

// ---- 허락 단계 · 로그인 정보 모두 지우기(설정의 '앱·서비스 연결' 아래). 바꾸기·지우기는 이 PC(대표 PC) 화면에서만. AI 가 바꾸는 길은 없다.
(function () {
  const anchor = document.getElementById("kcSites");
  const host = anchor && anchor.closest(".set");
  if (!host) return;
  const far = (window.GUREUM_PAN || {}).붙은기기;
  const E = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const post = async (p, b) => {
    try { return await (await fetch(p, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b || {})})).json(); }
    catch (_) { return {ok: false, 오류: "구름 본체에 닿지 못했어요."}; }
  };
  const wipe = document.createElement("div"); wipe.className = "set"; wipe.style.display = "block"; wipe.id = "wipeSet";
  const box = document.createElement("div"); box.className = "set"; box.style.display = "block"; box.id = "lvlSet";
  host.parentNode.insertBefore(wipe, host.nextSibling);
  host.parentNode.insertBefore(box, wipe);
  wipe.innerHTML = `<div>로그인 정보 모두 지우기<small>구름 전용 크롬에 남아 있는 로그인 상태·쿠키를 한꺼번에 지워요. 내 크롬·엣지 같은 다른 브라우저는 건드리지 않아요.`
    + (far ? " 이 일은 구름이 켜져 있는 PC(대표 PC) 화면에서만 할 수 있어요." : " 누르면 확인 카드가 먼저 떠요.") + `</small></div>`
    + (far ? "" : `<div class="ai-btns"><button class="sbtn" type="button" id="wipeBtn">로그인 정보 모두 지우기</button></div><div id="wipeMsg" class="qr-sub"></div>`);
  let msg = "";
  function draw(s) {
    if (!s || !s.ok || !s.고를것) { box.innerHTML = `<div>허락 단계<small>불러오지 못했어요.</small></div>`; return; }
    box.innerHTML = `<div>허락 단계<small>구름이 사이트에서 대신 누르고 칸을 채울 때, 어디까지 먼저 물어볼지 정해요.`
      + (far ? " 바꾸는 것은 구름이 켜져 있는 PC(대표 PC) 화면에서만 돼요." : "") + `</small></div>`
      + s.고를것.map((x) => `<label class="gate-row"><input type="radio" name="gLevel" value="${E(x.단계)}"${x.단계 === s.단계 ? " checked" : ""}${far ? " disabled" : ""}>`
        + `<span>${E(x.이름)}${x.기본 ? " (기본)" : ""}<small>${E(x.설명)}</small></span></label>`).join("")
      + `<div class="qr-sub"><b>어느 단계든 늘 먼저 묻는 것</b> — ${E(s.늘묻는것)}<br>이보다 덜 묻는 단계는 없어요. 구름(AI)이 이 단계를 바꿀 수는 없어요.</div>`
      + (msg ? `<div class="qr-sub" id="lvlMsg">${E(msg)}</div>` : "");
  }
  async function load() { let s = null; try { const r = await fetch("/api/kbs/level", {cache: "no-store"}); s = r.ok ? await r.json() : null; } catch (_) {} draw(s); }
  box.addEventListener("change", async (ev) => {
    const t = ev.target;
    if (!t || t.name !== "gLevel") return;
    const r = await post("/api/kbs/level", {단계: +t.value});
    msg = r && r.ok ? "바꿨어요. 지금부터 이 단계로 물어봐요." : ((r && r.오류) || "바꾸지 못했어요.");
    if (r && r.ok) draw(r); else load();
  });
  wipe.addEventListener("click", async (ev) => {
    if (!ev.target || ev.target.id !== "wipeBtn") return;
    const r = await post("/api/kbs/wipe", {});
    const m = document.getElementById("wipeMsg");
    if (r && r.ok) { if (m) m.textContent = "확인 카드를 띄웠어요. 카드에서 [모두 지우기]를 눌러야 지워져요."; try { showTab(null); } catch (_) {} try { kcLoad(); } catch (_) {} }
    else if (m) m.textContent = (r && r.오류) || "하지 못했어요.";
  });
  const gear = document.getElementById("gearBtn");
  if (gear) gear.addEventListener("click", () => { msg = ""; load(); });
  window.GureumLevel = {load};
  load();
})();
