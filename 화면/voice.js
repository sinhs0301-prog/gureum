/* 공개판 목소리 대화(화면/voice.js) — 4개 국어(한국어·영어·중국어·일본어) 말하고 듣기.
   · 기본: 설치 없이 바로 쓰는 브라우저 내장 음성 인식(SpeechRecognition) + 음성 읽기(speechSynthesis)
   · 선택: 설정에서 내 PC·집 안의 로컬 Whisper STT / 로컬 TTS 서버를 연결하면 해당 서버 우선 사용
   · 끼어들기(말 시작하거나 마이크 누르면 즉시 멈춤) · 말 속도(1.0 / 1.2 / 1.4) · 연속 대화 · 글 답도 읽기 */
(function () {
  "use strict";
  const PAN = window.GUREUM_PAN || {기능: {}};
  if (PAN.기능 && PAN.기능["목소리"] !== "켬") return;
  const FAR = !!PAN.붙은기기;
  const BCP47 = {ko: "ko-KR", en: "en-US", zh: "zh-CN", ja: "ja-JP"};
  const STOP_RX = /^(그만|멈춰|조용히|스톱|stop|quiet|cancel|停止|闭嘴|やめて|止めて)[.!?\s]*$/i;

  const V = {
    on: false,
    listening: false,
    speaking: false,
    cfg: {방식: "브라우저", 속도: 1.0, 글답도읽기: false, 자동이어듣기: true, stt_있음: false, tts_있음: false},
    rec: null,
    media: null,
    mediaChunks: [],
    mediaRec: null,
    audioEl: null,
    queue: [],
    lastBotId: null,
    spokenLen: 0,
    sayFromVoice: false,
  };

  const langNow = () => (window.GureumI18n ? window.GureumI18n.get() : (PAN.언어 || "ko"));
  const tr = (ko) => (window.GureumI18n ? window.GureumI18n.t(ko) : ko);
  const bcp = () => BCP47[langNow()] || "ko-KR";
  const saySys = (ko) => { try { if (window.__chat && window.__chat.sys) window.__chat.sys(tr(ko)); } catch (_) {} };
  const setStatus = (txt) => { const e = document.getElementById("stext"); if (e && txt) e.textContent = txt; };

  function cleanForSpeech(raw) {
    let s = String(raw || "");
    s = s.replace(/```[\s\S]*?```/g, " ");
    s = s.replace(/`([^`]+)`/g, "$1");
    s = s.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
    s = s.replace(/https?:\/\/\S+/g, " ");
    s = s.replace(/[*#_~>|]/g, " ");
    s = s.replace(/\s+/g, " ").trim();
    return s;
  }

  function stopSpeaking() {
    V.queue = [];
    V.speaking = false;
    try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (_) {}
    if (V.audioEl) {
      try { V.audioEl.pause(); V.audioEl.src = ""; } catch (_) {}
      V.audioEl = null;
    }
  }

  function pickVoice(targetLang) {
    if (!window.speechSynthesis) return null;
    const vs = window.speechSynthesis.getVoices() || [];
    const pref = targetLang.toLowerCase();
    const base = pref.split("-")[0];
    return vs.find((v) => v.lang && v.lang.toLowerCase() === pref)
      || vs.find((v) => v.lang && v.lang.toLowerCase().startsWith(base))
      || null;
  }

  async function speakNext() {
    if (V.speaking || !V.queue.length) {
      if (!V.speaking && V.on && V.cfg.자동이어듣기 && !V.listening) {
        setTimeout(() => { if (V.on && !V.speaking && !V.listening) startListen(); }, 260);
      }
      return;
    }
    const text = V.queue.shift();
    if (!text) return speakNext();
    V.speaking = true;
    stopListen(false);
    setStatus(tr("말하는 중"));

    if (V.cfg.방식 === "로컬서버" && V.cfg.tts_있음) {
      try {
        const r = await fetch("/api/voice/speak", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({글: text, 언어: langNow(), 속도: V.cfg.속도}),
        });
        if (r.ok && (r.headers.get("content-type") || "").startsWith("audio/")) {
          const blob = await r.blob();
          const url = URL.createObjectURL(blob);
          const a = new Audio(url);
          V.audioEl = a;
          await new Promise((resolve) => {
            a.onended = () => { URL.revokeObjectURL(url); resolve(); };
            a.onerror = () => { URL.revokeObjectURL(url); resolve(); };
            a.play().catch(() => { URL.revokeObjectURL(url); resolve(); });
          });
          V.audioEl = null;
          V.speaking = false;
          return speakNext();
        }
      } catch (_) {}
    }

    if (!window.speechSynthesis) {
      V.speaking = false;
      return speakNext();
    }
    await new Promise((resolve) => {
      try {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = bcp();
        u.rate = Number(V.cfg.속도 || 1.0);
        const pv = pickVoice(u.lang);
        if (pv) u.voice = pv;
        u.onend = () => resolve();
        u.onerror = () => resolve();
        window.speechSynthesis.speak(u);
      } catch (_) {
        resolve();
      }
    });
    V.speaking = false;
    speakNext();
  }

  function enqueueSpeech(text) {
    const clean = cleanForSpeech(text);
    if (!clean) return;
    const parts = clean.split(/(?<=[.!?。！？])\s+/).filter(Boolean);
    V.queue.push(...(parts.length ? parts : [clean]));
    speakNext();
  }

  function stopListen(keepOff) {
    V.listening = false;
    if (V.rec) {
      const r = V.rec; V.rec = null;
      try { r.onend = null; r.stop(); } catch (_) {}
    }
    if (V.mediaRec && V.mediaRec.state !== "inactive") {
      try { V.mediaRec.stop(); } catch (_) {}
    }
    V.mediaRec = null;
    if (V.media) {
      try { V.media.getTracks().forEach((t) => t.stop()); } catch (_) {}
      V.media = null;
    }
    if (keepOff) updateMicBtn();
  }

  function sendRecognized(text) {
    const t = String(text || "").trim();
    if (!t) return;
    if (STOP_RX.test(t)) {
      stopVoice();
      saySys("말로 대화를 멈췄어요.");
      return;
    }
    V.sayFromVoice = true;
    const eng = window.__chat;
    if (eng && eng.S && eng.S.ready) {
      eng.sendText(t);
    } else {
      const inp = document.getElementById("input");
      if (inp) { inp.value = t; inp.dispatchEvent(new Event("input")); }
    }
  }

  async function startLocalStt() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
      saySys("이 브라우저에서는 마이크 녹음을 지원하지 않아요.");
      stopVoice();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}});
      V.media = stream;
      V.mediaChunks = [];
      const mr = new MediaRecorder(stream);
      V.mediaRec = mr;
      V.listening = true;
      updateMicBtn();
      setStatus(tr("말씀 듣는 중"));
      mr.ondataavailable = (ev) => { if (ev.data && ev.data.size) V.mediaChunks.push(ev.data); };
      mr.onstop = async () => {
        const blob = new Blob(V.mediaChunks, {type: mr.mimeType || "audio/webm"});
        V.mediaChunks = [];
        if (V.media) { try { V.media.getTracks().forEach((t) => t.stop()); } catch (_) {} V.media = null; }
        V.listening = false;
        updateMicBtn();
        if (blob.size < 400 || !V.on) return;
        setStatus(tr("생각 중"));
        try {
          const r = await fetch("/api/voice/stt?lang=" + encodeURIComponent(langNow()), {
            method: "POST",
            headers: {"Content-Type": "application/octet-stream", "X-Voice-Name": "voice.webm"},
            body: blob,
          });
          const j = await r.json().catch(() => ({}));
          if (j && j.ok && j.글) sendRecognized(j.글);
          else if (j && j.오류) saySys(j.오류);
        } catch (_) {
          saySys("로컬 받아쓰기 서버에 연결하지 못했어요.");
        }
      };
      mr.start();
      // 최대 15초 후 자동 전송(사용자가 마이크 단추를 다시 누르면 즉시 전송)
      setTimeout(() => { if (V.mediaRec === mr && mr.state === "recording") mr.stop(); }, 15000);
    } catch (_) {
      saySys("마이크 권한을 허용해 주세요.");
      stopVoice();
    }
  }

  function startListen() {
    if (!V.on || V.listening) return;
    if (V.cfg.방식 === "로컬서버" && V.cfg.stt_있음) {
      startLocalStt();
      return;
    }
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      saySys("이 브라우저는 기본 음성 인식을 지원하지 않아요. 크롬·엣지를 쓰거나 설정 → 목소리 대화에서 로컬 Whisper 서버를 연결해 주세요.");
      stopVoice();
      return;
    }
    try {
      const rec = new SR();
      rec.lang = bcp();
      rec.interimResults = true;
      rec.continuous = false;
      let finalText = "";
      rec.onstart = () => { V.listening = true; updateMicBtn(); setStatus(tr("말씀 듣는 중")); };
      rec.onresult = (ev) => {
        let interim = "";
        for (let i = ev.resultIndex; i < ev.results.length; i++) {
          const s = ev.results[i][0].transcript;
          if (ev.results[i].isFinal) finalText += s;
          else interim += s;
        }
        if (interim) setStatus("🎙 " + interim.slice(0, 28));
        if (V.speaking && (finalText || interim.length >= 2)) stopSpeaking();
      };
      rec.onerror = (ev) => {
        V.listening = false;
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
          saySys("마이크 권한을 허용해 주세요.");
          stopVoice();
        }
      };
      rec.onend = () => {
        V.listening = false;
        V.rec = null;
        if (finalText.trim()) {
          sendRecognized(finalText.trim());
        } else if (V.on && !V.speaking) {
          setTimeout(() => { if (V.on && !V.speaking && !V.listening) startListen(); }, 350);
        }
        updateMicBtn();
      };
      V.rec = rec;
      rec.start();
    } catch (_) {
      stopVoice();
    }
  }

  function startVoice() {
    V.on = true;
    stopSpeaking();
    updateMicBtn();
    startListen();
  }

  function stopVoice() {
    V.on = false;
    stopSpeaking();
    stopListen(true);
    updateMicBtn();
    setStatus(tr("듣는 중"));
  }

  function updateMicBtn() {
    const btn = document.getElementById("micBtn");
    if (!btn) return;
    btn.classList.toggle("on", V.on);
    btn.disabled = false;
    btn.title = tr(V.on ? "말로 대화 끄기" : "말로 대화 켜기");
    btn.setAttribute("aria-pressed", V.on ? "true" : "false");
  }

  // ---- 대화 답이 끝나면 소리 읽기
  function hookChat() {
    const eng = window.__chat;
    if (!eng || !eng.on) return;
    eng.on((ev) => {
      if (ev.type === "item" && ev.item && ev.item.kind === "bot") {
        V.lastBotId = ev.item.id;
        V.spokenLen = 0;
      }
      if (ev.type === "state" && ev.state) {
        const busy = ["think", "helper", "speak"].includes(ev.state.vstate);
        if (!busy && V.lastBotId != null && (V.on || V.cfg.글답도읽기)) {
          const it = eng.history.find((x) => x.id === V.lastBotId);
          if (it && it.text && it.text.length > V.spokenLen) {
            const delta = it.text.slice(V.spokenLen).trim();
            V.spokenLen = it.text.length;
            if (delta && (V.sayFromVoice || V.cfg.글답도읽기)) {
              V.sayFromVoice = false;
              enqueueSpeech(delta);
            }
          }
        }
      }
    });
  }

  // ---- 설정 화면에 '목소리 대화' 구역 넣기
  async function loadVoiceCfg() {
    try {
      const r = await fetch("/api/voice/state", {cache: "no-store"});
      const j = await r.json();
      if (j && j.ok) V.cfg = j;
    } catch (_) {}
    renderVoiceSettings();
  }

  async function saveVoiceCfg(patch) {
    try {
      const r = await fetch("/api/voice/set", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(patch),
      });
      const j = await r.json();
      if (j && j.ok) {
        V.cfg = j;
        renderVoiceSettings();
        return {ok: true};
      }
      return {ok: false, 오류: (j && j.오류) || "저장하지 못했어요."};
    } catch (_) {
      return {ok: false, 오류: "구름 본체에 닿지 못했어요."};
    }
  }

  function renderVoiceSettings() {
    const panel = document.getElementById("settings");
    if (!panel) return;
    let box = document.getElementById("voiceSet");
    if (!box) {
      box = document.createElement("div");
      box.className = "set";
      box.id = "voiceSet";
      box.style.display = "block";
      const aiSet = document.getElementById("aiSet");
      if (aiSet && aiSet.parentNode) aiSet.parentNode.insertBefore(box, aiSet);
      else panel.appendChild(box);
    }
    const c = V.cfg || {};
    const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (m) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[m]));
    const isSrv = c.방식 === "로컬서버";
    let html = `<div>${esc(tr("목소리 대화"))}<small>${esc(tr("설치 없이 브라우저 음성으로 바로 말하고 듣거나, 내 PC·집 안의 로컬 STT·TTS 서버를 연결해요."))}</small></div>`;
    html += `<div class="ai-row" style="margin-top:8px">`
      + `<label style="font-size:13.5px">${esc(tr("말 속도"))} `
      + `<select id="vSpeed">${[1.0, 1.2, 1.4].map((x) => `<option value="${x}"${Number(c.속도) === x ? " selected" : ""}>${x.toFixed(1)}x</option>`).join("")}</select></label>`
      + `<label style="font-size:13.5px;display:inline-flex;align-items:center;gap:5px"><input type="checkbox" id="vTyped"${c.글답도읽기 ? " checked" : ""}>${esc(tr("글 답도 소리로 읽기"))}</label>`
      + `<label style="font-size:13.5px;display:inline-flex;align-items:center;gap:5px"><input type="checkbox" id="vAuto"${c.자동이어듣기 !== false ? " checked" : ""}>${esc(tr("답 끝나면 이어서 듣기"))}</label>`
      + `</div>`;
    if (!FAR) {
      html += `<div class="ai-row" style="margin-top:8px"><label style="font-size:13.5px">${esc(tr("음성 방식"))} `
        + `<select id="vMode"><option value="브라우저"${!isSrv ? " selected" : ""}>${esc(tr("브라우저 기본 음성(설치 없음)"))}</option>`
        + `<option value="로컬서버"${isSrv ? " selected" : ""}>${esc(tr("내 로컬 STT·TTS 서버"))}</option></select></label></div>`;
      html += `<div id="vSrvFields" style="margin-top:8px;${isSrv ? "" : "display:none"}">`
        + `<label class="ai-f">${esc(tr("로컬 받아쓰기(STT) 서버 주소"))}<input type="text" id="vSttUrl" value="${esc(c.stt_주소 || "")}" placeholder="http://127.0.0.1:8000/v1"></label>`
        + `<label class="ai-f">${esc(tr("로컬 목소리(TTS) 서버 주소"))}<input type="text" id="vTtsUrl" value="${esc(c.tts_주소 || "")}" placeholder="http://127.0.0.1:8880/v1"></label>`
        + `<div class="ai-row"><label class="ai-f" style="flex:1">${esc(tr("TTS 모델"))}<input type="text" id="vTtsModel" value="${esc(c.tts_모델 || "tts-1")}"></label>`
        + `<label class="ai-f" style="flex:1">${esc(tr("목소리 이름"))}<input type="text" id="vTtsVoice" value="${esc(c.tts_목소리 || "alloy")}"></label></div>`
        + `<div class="ai-btns"><button class="sbtn ai-pri" id="vSaveBtn" type="button">${esc(tr("저장"))}</button></div>`
        + `</div>`;
    }
    html += `<div id="vMsg" class="ai-st"></div>`;
    box.innerHTML = html;

    const sp = box.querySelector("#vSpeed");
    if (sp) sp.onchange = () => saveVoiceCfg({속도: Number(sp.value)});
    const ty = box.querySelector("#vTyped");
    if (ty) ty.onchange = () => saveVoiceCfg({글답도읽기: ty.checked});
    const au = box.querySelector("#vAuto");
    if (au) au.onchange = () => saveVoiceCfg({자동이어듣기: au.checked});
    const md = box.querySelector("#vMode");
    if (md) md.onchange = async () => {
      const f = box.querySelector("#vSrvFields");
      if (f) f.style.display = md.value === "로컬서버" ? "" : "none";
      await saveVoiceCfg({방식: md.value});
    };
    const sb = box.querySelector("#vSaveBtn");
    if (sb) sb.onclick = async () => {
      const r = await saveVoiceCfg({
        방식: "로컬서버",
        stt_주소: (box.querySelector("#vSttUrl") || {}).value || "",
        tts_주소: (box.querySelector("#vTtsUrl") || {}).value || "",
        tts_모델: (box.querySelector("#vTtsModel") || {}).value || "tts-1",
        tts_목소리: (box.querySelector("#vTtsVoice") || {}).value || "alloy",
      });
      const m = box.querySelector("#vMsg");
      if (m) { m.className = "ai-st " + (r.ok ? "ok" : "bad"); m.textContent = r.ok ? tr("저장했어요.") : r.오류; }
    };
  }

  function boot() {
    const mic = document.getElementById("micBtn");
    if (mic) {
      mic.addEventListener("click", (ev) => {
        ev.stopImmediatePropagation();
        ev.preventDefault();
        if (V.on && V.mediaRec && V.mediaRec.state === "recording") {
          V.mediaRec.stop();
          return;
        }
        if (V.speaking) {
          stopSpeaking();
          if (V.on) startListen();
          return;
        }
        if (V.on) stopVoice();
        else startVoice();
      }, true);
    }
    const em = document.getElementById("empty");
    if (em) em.textContent = tr("마이크 단추를 누르고 말씀하시거나 아래에 글로 써서 보내세요.");
    updateMicBtn();
    hookChat();
    loadVoiceCfg();
  }

  window.GureumVoice = {start: startVoice, stop: stopVoice, state: () => ({on: V.on, listening: V.listening, speaking: V.speaking, cfg: V.cfg})};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
