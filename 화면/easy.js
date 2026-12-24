(function (g) {
  "use strict";
  const URL_RE = /https?:\/\/[^\s<>"'`]+/g;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  function host(u) {
    try { return new URL(u).hostname.replace(/^(www|m)\./, ""); } catch (e) { return "링크"; }
  }
  function cleanUrl(m) {
    let u = m.replace(/[.,!?;:。、…'"’”]+$/, "");
    while (u.endsWith(")") && (u.match(/\(/g) || []).length < (u.match(/\)/g) || []).length) u = u.slice(0, -1);
    while (u.endsWith("]") && !u.includes("[")) u = u.slice(0, -1);
    return u;
  }
  const TRULE = /^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$/;
  const cells = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
  const bold = (h) => h.replace(/\*\*([^*\n]{1,120}?)\*\*/g, "<strong>$1</strong>").replace(/\*\*/g, "");
  function link(u, label, cls) {
    return `<a class="${cls || "ez-a"}" href="${esc(u)}" target="_blank" rel="noopener noreferrer" title="${esc(u)}">${esc(label || host(u))}</a>`;
  }
  function inline(s) {
    s = String(s || "");
    let out = "", last = 0, m;
    URL_RE.lastIndex = 0;
    while ((m = URL_RE.exec(s))) {
      const u = cleanUrl(m[0]);
      out += bold(esc(s.slice(last, m.index))) + link(u) + esc(m[0].slice(u.length));
      last = m.index + m[0].length;
    }
    return out + bold(esc(s.slice(last)));
  }
  function urlsOf(s) { const xs = []; let m; URL_RE.lastIndex = 0; while ((m = URL_RE.exec(String(s)))) xs.push(cleanUrl(m[0])); return xs; }

  function parse(text) {
    const lines = String(text || "").replace(/\r/g, "").split("\n");
    const blocks = [], chips = [], conns = [], srcs = [];
    let card = null;
    const endCard = () => { card = null; };
    for (let i = 0; i < lines.length; i++) {
      const raw = lines[i], ln = raw.replace(/\s+$/, "");
      if (ln.includes("|") && (lines[i + 1] || "").includes("|") && TRULE.test(lines[i + 1])) {
        endCard();
        const tb = {t: "table", head: cells(ln), rows: []};
        for (i += 2; i < lines.length && lines[i].includes("|"); i++) tb.rows.push(cells(lines[i]));
        i--; blocks.push(tb);
        continue;
      }
      if (!ln.trim()) { endCard(); blocks.push({t: "gap"}); continue; }
      let m;
      if ((m = ln.match(/^\s*이어서\s*[:：]\s*(.+)$/))) {
        endCard();
        m[1].split(/\s*(?:\s\/\s|\||｜|\/(?=\s*\S))\s*/).map((x) => x.replace(/^["'“‘]|["'”’]$/g, "").trim())
          .filter((x) => x && x.length <= 40).slice(0, 4).forEach((x) => chips.push(x));
        continue;
      }
      if ((m = ln.match(/^\s*연결하기\s*[:：]\s*(.+)$/))) { endCard(); m[1].split(/\s*[,·]\s*/).filter(Boolean).slice(0, 3).forEach((x) => conns.push(x.trim().slice(0, 40))); continue; }
      if ((m = ln.match(/^\s*(?:출처|참고|자료)\s*[:：]\s*(.+)$/))) { endCard(); srcs.push(m[1]); continue; }
      if ((m = ln.match(/^\s*(\d{1,2})[.)]\s+(.+)$/)) && !/^\s{2,}/.test(ln)) {
        card = {t: "card", n: m[1], title: m[2], sub: []};
        blocks.push(card);
        continue;
      }
      if (card && (/^\s{2,}\S/.test(raw) || /^\s*https?:\/\//.test(ln))) { card.sub.push(ln.trim()); continue; }
      if (card && card.sub.length < 3 && ln.trim().length <= 60 && !/^\s*[-•·*]\s/.test(ln)) { card.sub.push(ln.trim()); continue; }
      endCard();
      if ((m = ln.match(/^\s*[-•·*]\s+(.+)$/))) { blocks.push({t: "li", s: m[1]}); continue; }
      blocks.push({t: "p", s: ln.trim()});
    }
    return {blocks, chips, conns, srcs};
  }

  function srcHtml(s) {
    const parts = String(s).split(/\s+[·•,]\s+|\s{2,}/).filter(Boolean);
    const out = [];
    for (const p of parts) {
      const us = urlsOf(p);
      if (!us.length) { out.push(`<span class="ez-srct">${inline(p)}</span>`); continue; }
      const label = p.replace(URL_RE, "").replace(/[()\[\]:：-]+/g, " ").trim();
      us.forEach((u) => out.push(link(u, (label && label.length <= 16 ? label + " · " : "") + host(u), "ez-src")));
    }
    return out.join("");
  }

  function render(text, opt) {
    opt = opt || {};
    const P = parse(text);
    let h = "", list = null, para = [];
    const flushP = () => { if (para.length) { h += `<p class="ez-p">${para.map(inline).join("<br>")}</p>`; para = []; } };
    const flushL = () => { if (list) { h += `<ul class="ez-ul">${list.map((s) => `<li>${inline(s)}</li>`).join("")}</ul>`; list = null; } };
    let first = true;
    for (const b of P.blocks) {
      if (b.t === "gap") { flushP(); flushL(); continue; }
      if (b.t === "li") { flushP(); (list = list || []).push(b.s); continue; }
      if (b.t === "p") {
        flushL();
        if (first && !para.length && !h) { h += `<p class="ez-lead">${inline(b.s)}</p>`; first = false; continue; }
        para.push(b.s); continue;
      }
      if (b.t === "table") {
        flushP(); flushL();
        const tr = (r, tag) => `<tr>${b.head.map((_, k) => `<${tag}>${inline(r[k] || "")}</${tag}>`).join("")}</tr>`;
        h += `<div class="ez-tw"><table class="ez-t"><thead>${tr(b.head, "th")}</thead><tbody>${b.rows.map((r) => tr(r, "td")).join("")}</tbody></table></div>`;
      }
      if (b.t === "card") {
        flushP(); flushL();
        const rich = b.sub.length || urlsOf(b.title).length || / · /.test(b.title);
        if (!rich) { h += `<div class="ez-step"><span class="ez-n">${esc(b.n)}</span><span>${inline(b.title)}</span></div>`; continue; }
        const btns = [], subs = [];
        b.sub.forEach((s) => { if (/^https?:\/\/\S+$/.test(s)) btns.push(cleanUrl(s)); else subs.push(s); });
        let title = b.title, val = "";
        const k = title.indexOf(" · ");
        if (k > 0) { val = title.slice(k + 3); title = title.slice(0, k); }
        h += `<div class="ez-card"><span class="ez-n">${esc(b.n)}</span><div class="ez-cb"><div class="ez-ct">${inline(title)}</div>`
          + (val ? `<div class="ez-cv">${inline(val)}</div>` : "")
          + subs.map((s) => `<div class="ez-cs">${inline(s)}</div>`).join("")
          + (btns.length ? `<div class="ez-cl">${btns.map((u) => link(u, host(u) + " 열기", "ez-btn")).join("")}</div>` : "")
          + `</div></div>`;
      }
      first = false;
    }
    flushP(); flushL();
    if (P.conns.length) h += P.conns.map((c) => `<div class="ez-conn"><div><strong>${esc(c)}</strong> 연결이 필요해요</div><button type="button" class="ez-cbtn" data-s="${esc(c)}" onclick="EasyAnswer.conn(this)">연결하기</button></div>`).join("");
    if (P.srcs.length) h += `<div class="ez-srcs"><span class="ez-srcl">출처</span>${P.srcs.map(srcHtml).join("")}</div>`;
    if (opt.chips !== false && P.chips.length) h += `<div class="ez-chips">${P.chips.map((c) => `<button type="button" class="ez-chip" data-q="${esc(c)}" onclick="EasyAnswer.chip(this)">${esc(c)}</button>`).join("")}</div>`;
    return h || "…";
  }

  const E = {
    parse, render, inline,
    onChip: null, onConn: null,
    chip(el) { const q = el && el.dataset ? el.dataset.q : ""; if (q && typeof E.onChip === "function") E.onChip(q); },
    conn(el) { const s = el && el.dataset ? el.dataset.s : ""; if (typeof E.onConn === "function") E.onConn(s); },
    steps(step, label) {
      const names = ["생각 중", label || "찾는 중", "정리 중"];
      return `<span class="ez-steps">${names.map((n, i) => `<span class="ez-st${i + 1 < step ? " done" : i + 1 === step ? " on" : ""}">${esc(n)}</span>`).join('<span class="ez-ar">›</span>')}</span>`;
    },
  };
  g.EasyAnswer = E;
  if (typeof document !== "undefined" && !document.getElementById("ez-style")) {
    const st = document.createElement("style");
    st.id = "ez-style";
    st.textContent = `
.ez{font-size:var(--ez-fs,17.5px);line-height:1.7;color:var(--ez-ink,#1b1d24);white-space:normal;word-break:keep-all;overflow-wrap:anywhere}
.ez p{margin:0 0 10px}.ez p:last-child{margin-bottom:0}
.ez .ez-lead{font-size:1.06em;font-weight:600;margin-bottom:12px}
.ez strong{font-weight:800;color:var(--ez-strong,inherit)}
.ez .ez-tw{overflow-x:auto;margin:10px 0 12px}
.ez .ez-t{border-collapse:collapse;font-size:.95em;line-height:1.5}
.ez .ez-t th,.ez .ez-t td{border:1px solid var(--ez-line,#e3e5ee);padding:7px 12px;text-align:left;vertical-align:top;min-width:4em}
.ez .ez-t th{background:var(--ez-chipbg,#f1f2f6);font-weight:800;white-space:nowrap}
.ez .ez-ul{margin:4px 0 12px;padding-left:1.2em}.ez .ez-ul li{margin:5px 0;padding-left:2px}
.ez .ez-ul li::marker{color:var(--ez-acc,#4a55c8)}
.ez a.ez-a{color:var(--ez-link,#3346c4);text-decoration:none;border-bottom:1px solid currentColor;font-weight:600}
.ez .ez-step{display:flex;gap:10px;align-items:flex-start;margin:6px 0}
.ez .ez-n{flex:none;width:26px;height:26px;border-radius:50%;background:var(--ez-acc,#4a55c8);color:#fff;font-size:14px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;margin-top:2px}
.ez .ez-card{display:flex;gap:12px;align-items:flex-start;background:var(--ez-card,#fff);border:1px solid var(--ez-line,#e3e5ee);border-radius:18px;padding:14px 16px;margin:10px 0;box-shadow:0 1px 3px rgba(20,24,60,.05)}
.ez .ez-cb{flex:1;min-width:0}
.ez .ez-ct{font-size:1.04em;font-weight:800;line-height:1.45}
.ez .ez-cv{color:var(--ez-acc2,#2f3a9c);font-weight:700;margin-top:2px}
.ez .ez-cs{color:var(--ez-sub,#5c6270);font-size:.92em;line-height:1.55;margin-top:3px}
.ez .ez-cl{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.ez a.ez-btn{display:inline-flex;align-items:center;gap:6px;padding:7px 14px;border-radius:16px;background:var(--ez-accbg,#eceeff);color:var(--ez-acc2,#2f3a9c);font-size:14.5px;font-weight:700;text-decoration:none}
.ez a.ez-btn::after{content:"↗";font-weight:400}
.ez .ez-conn{display:flex;align-items:center;justify-content:space-between;gap:12px;background:var(--ez-accbg,#eceeff);border-radius:18px;padding:14px 16px;margin:12px 0}
.ez .ez-cbtn{border:0;border-radius:18px;padding:9px 18px;background:var(--ez-acc,#4a55c8);color:#fff;font:inherit;font-size:15px;font-weight:800;cursor:pointer;white-space:nowrap}
.ez .ez-srcs{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin-top:14px;padding-top:10px;border-top:1px solid var(--ez-line,#e3e5ee);font-size:14px;color:var(--ez-sub,#5c6270)}
.ez .ez-srcl{font-weight:700;margin-right:2px}
.ez a.ez-src{display:inline-flex;padding:4px 11px;border-radius:13px;background:var(--ez-chipbg,#f1f2f6);color:var(--ez-sub,#5c6270);text-decoration:none;font-weight:600}
.ez a.ez-src:hover{color:var(--ez-ink,#1b1d24)}
.ez .ez-chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.ez .ez-chip{border:1px solid var(--ez-line,#d9dcea);background:var(--ez-card,#fff);color:var(--ez-ink,#1b1d24);border-radius:20px;padding:8px 15px;font:inherit;font-size:15px;cursor:pointer;text-align:left}
.ez .ez-chip:hover{border-color:var(--ez-acc,#4a55c8);color:var(--ez-acc2,#2f3a9c)}
body.chatResize .ez :is(.ez-btn,.ez-src,.ez-chip){max-width:100%;white-space:normal;overflow-wrap:anywhere}
body.chatResize .ez :is(.ez-step,.ez-conn)>:not(.ez-n,.ez-cbtn){min-width:0}
.ez-steps{display:inline-flex;align-items:center;gap:6px;font-size:14px;flex-wrap:wrap}
.ez-steps .ez-st{color:var(--ez-sub,#8a8f9c);opacity:.55}
.ez-steps .ez-st.done{opacity:.8}
.ez-steps .ez-st.on{opacity:1;color:var(--ez-ink,#1b1d24);font-weight:800}
.ez-steps .ez-ar{color:var(--ez-sub,#8a8f9c);opacity:.5}`;
    (document.head || document.documentElement).appendChild(st);
  }
  if (typeof module !== "undefined" && module.exports) module.exports = E;
})(typeof window !== "undefined" ? window : globalThis);
