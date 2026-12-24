/* 공개판 손질 — ① 아직 안 붙인 기능 단추는 자리를 지키되 누르면 안내 ② 처음 설정 카드(AI 연결 고르기).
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

  // ---- ② 처음 설정
  const G = {st: null, view: "main", msg: "", bad: false, busy: false, wrap: null};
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
    }
    document.body.classList.add("gsetup-on");
    const inp = document.getElementById("input"); if (inp) { inp.disabled = true; inp.placeholder = "먼저 AI 를 연결해 주세요"; }
    draw();
  }
  function specBox() {
    const s = (G.st && G.st.사양) || {}, no = s.판정 === "없음" || s.판정 === "모자람";
    return `<div class="gs-spec${no ? " no" : ""}"><b>이 PC 그래픽카드</b> — ${esc(s.말 || "확인하지 못했어요.")}</div>`;
  }
  function draw() {
    const s = (G.st && G.st.사양) || {}, can = s.판정 === "넉넉" || s.판정 === "가벼움", found = (G.st && G.st.서버) || [];
    let h = `<div id="gsetup">`;
    if (G.view === "main") {
      h += `<h3>구름을 쓰려면 AI 를 하나 연결해 주세요</h3><p>구름은 내 PC 안에서 돕니다. 생각하는 AI 는 내 그래픽카드로 돌리거나, 클라우드 AI 를 내 열쇠로 연결해요.</p>${specBox()}`
        + `<div class="gs-two">`
        + `<button class="gs-way${can ? " rec" : ""}" data-gs="gpu"><b>내 그래픽카드로 돌리기</b><small>${can ? "대화가 밖으로 나가지 않고 돈이 들지 않아요." : "이 PC 에서는 어려워요 — 눌러서 까닭 보기"}</small></button>`
        + `<button class="gs-way${can ? "" : " rec"}" data-gs="cloud"><b>클라우드 AI 열쇠 연결</b><small>Claude · GPT · Gemini 를 내 API 키로. 쓴 만큼 그 회사에 요금이 나가요.</small></button>`
        + `</div>`;
    } else if (G.view === "gpu" && !can) {
      h += `<h3>이 PC 에서는 AI 를 돌리기 어려워요</h3>${specBox()}`
        + `<p><b>까닭</b> — AI 는 그래픽카드의 그래픽 메모리에 올라가서 돕니다. 구름이 쓰는 가장 가벼운 AI 도 그래픽 메모리 4GB 가 필요해요.</p>`
        + `<p><b>다음에 할 일</b></p><ol class="gs-next"><li>지금 바로 쓰려면 — 클라우드 AI 열쇠를 연결하세요.</li>`
        + `<li>내 PC 안에서만 돌리고 싶다면 — 그래픽 메모리 6GB 이상(가볍게는 4GB)인 그래픽카드가 있는 PC 가 필요해요.</li>`
        + `<li>집 안 다른 PC 에 그래픽카드가 있다면 — 그 PC 에서 AI 를 켜고 주소를 넣어 연결할 수 있어요.</li></ol>`
        + `<div class="gs-two"><button class="gs-way rec" data-gs="cloud"><b>클라우드 AI 열쇠 연결</b><small>지금 바로 쓸 수 있어요.</small></button>`
        + `<button class="gs-way" data-gs="addr"><b>다른 PC 의 AI 주소 넣기</b><small>집 안 다른 PC 에서 켠 AI 가 있을 때</small></button></div>`;
    } else if (G.view === "gpu") {
      const rec = s.추천;
      h += `<h3>내 그래픽카드로 돌리기</h3>${specBox()}`;
      if (found.length) {
        h += `<p>이 PC 에서 켜져 있는 AI 를 찾았어요. 연결할 것을 골라 주세요.</p><ul class="gs-list">`
          + found.map((f, i) => `<li><span><b>${esc(f.주소)}</b><br><code>${esc((f.모델 || []).slice(0, 2).join(", "))}${(f.모델 || []).length > 2 ? " 외" : ""}</code></span><button class="sbtn ai-pri" data-gs="use" data-i="${i}"${G.busy ? " disabled" : ""}>연결</button></li>`).join("") + `</ul>`;
      } else {
        h += `<p>이 PC 에서 켜져 있는 AI 를 아직 찾지 못했어요.</p>`
          + (rec ? `<p><b>이 그래픽카드에 권하는 모델</b> — ${esc(rec.이름)} (파일 약 ${esc(rec.파일_GB)}GB, ${esc(rec.설명 || "")})</p>` : "")
          + `<ol class="gs-next"><li>LM Studio 나 llama.cpp 같은 프로그램으로 모델을 켜 주세요(그 프로그램의 '서버 켜기').</li><li>켠 뒤 아래 [다시 찾기]를 누르면 구름이 찾아 연결해요.</li></ol>`
          + `<p>구름이 모델을 알아서 받아 켜 주는 기능은 설치 파일 단계에서 붙습니다.</p>`;
      }
      h += `<div class="ai-btns" style="margin-top:12px"><button class="sbtn" data-gs="rescan"${G.busy ? " disabled" : ""}>다시 찾기</button><button class="sbtn" data-gs="addr">주소 직접 넣기</button></div>`;
    }
    if (G.msg) h += `<div class="gs-msg${G.bad ? " bad" : ""}">${esc(G.msg)}</div>`;
    if (G.view !== "main") h += `<button class="gs-back" data-gs="back">‹ 처음으로</button>`;
    G.wrap.innerHTML = h + `</div>`;
  }
  function form(kind) {
    document.getElementById("gearBtn").click();
    aiFormOpen(null);
    if (kind) aiKindSet(kind);
    const d = document.getElementById("aiKeyKinds"); if (d && !kind) d.open = true;
    setTimeout(() => document.getElementById("myAiForm").scrollIntoView({block: "start"}), 50);
  }
  async function use(f) {
    G.busy = true; G.bad = false; G.msg = "연결 시험 중이에요… (첫 답이 오는 데 몇 초에서 수십 초 걸릴 수 있어요)"; draw();
    const body = {종류: "로컬", 주소: f.주소, 모델: (f.모델 || [])[0] || "", 생각: true, 이름: "내 PC AI"};
    const r = await jpost("/api/brains/save", body);
    G.busy = false;
    if (r && r.ok) { eng.S.ui = Object.assign(eng.S.ui || {}, r); close(true); return; }
    G.bad = true; G.msg = "연결하지 못했어요: " + ((r && r.오류) || "알 수 없는 문제"); draw();
  }
  async function onClick(ev) {
    const b = ev.target.closest("[data-gs]"); if (!b || b.disabled) return;
    const k = b.dataset.gs; G.msg = ""; G.bad = false;
    if (k === "gpu") { G.view = "gpu"; draw(); }
    else if (k === "back") { G.view = "main"; draw(); }
    else if (k === "cloud") { form(null); }
    else if (k === "addr") { form("로컬"); }
    else if (k === "rescan") { G.busy = true; G.msg = "찾는 중…"; draw(); try { G.st = await jget("/api/setup/state"); } catch (_) {} G.busy = false; G.msg = (G.st.서버 || []).length ? "" : "아직 켜져 있는 AI 가 없어요."; draw(); }
    else if (k === "use") { use(((G.st && G.st.서버) || [])[Number(b.dataset.i)] || {}); }
  }
  async function check() {
    try { G.st = await jget("/api/setup/state?scan=0"); } catch (_) { return; }
    if (!(G.st && G.st.필요)) return;
    open();
    try { const full = await jget("/api/setup/state"); if (G.wrap) { G.st = full; draw(); } } catch (_) {}   // 켜져 있는 AI 찾기는 조금 걸려서 뒤에 채움
  }
  window.GureumSetup = {open: () => check(), state: () => G};
  // 설정 화면에서 AI 를 저장하면(처음 설정이 떠 있는 동안) 카드를 닫음
  setInterval(() => { if (G.wrap && eng.S.ui && eng.S.ui["두뇌"]) close(true); }, 800);
  check();
})();
