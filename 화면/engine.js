window.callForm = function (n) { n = String(n || ""); const c = n.charCodeAt(n.length - 1); return (c >= 0xAC00 && c <= 0xD7A3 && (c - 0xAC00) % 28) ? n + "아" : n; };
(function () {
  "use strict";
  const LS = {
    get(k, d) { try { const v = localStorage.getItem("jarvis." + k); return v === null ? d : v; } catch (_) { return d; } },
    set(k, v) { try { localStorage.setItem("jarvis." + k, v); } catch (_) {} },
  };
  const now = () => Date.now();
  function clog(ev, data) {
    try { fetch("/api/clientlog", {method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({ev, page: location.pathname, ...data})}).catch(() => {}); } catch (_) {}
  }

  function startTicker(ms, fn) {
    try {
      const src = "let t=null;onmessage=(e)=>{clearInterval(t);if(e.data>0)t=setInterval(()=>postMessage(0),e.data)}";
      const w = new Worker(URL.createObjectURL(new Blob([src], {type: "text/javascript"})));
      w.onmessage = fn; w.postMessage(ms);
      return () => { try { w.terminate(); } catch (_) {} };
    } catch (_) {
      const id = setInterval(fn, ms);
      return () => clearInterval(id);
    }
  }

  function rms01(an, buf) {
    if (!an) return 0;
    const n = Math.min(an.fftSize, buf.length), b = buf.subarray(0, n);
    an.getFloatTimeDomainData(b);
    let s = 0; for (let i = 0; i < n; i++) s += b[i]*b[i];
    return Math.min(1, Math.max(0, (10*Math.log10(s/n + 1e-12) + 58)/42));
  }

  function createEngine(opts) {
    opts = opts || {};
    const listeners = [];
    const S = { ready: false, backend: false, connected: false, connecting: false, serverState: "대기", vstate: "offline",
                userSpeaking: false, ducked: false, headset: LS.get("headset", "0") === "1", gum: null, lastLatency: null,
                readyText: "구름 확인 중…", host: true, brain: null, link: null, remote: !!opts.remote,
                jobs: {}, wake: false, ambientN: 0, dictating: false, hw: null, standby: false,
                voiceMode: null, voiceFail: null, textOnly: false };
    const history = [];
    let pc = null, dc = null, mic = null, pingT = null, audioCtx = null, outSrc = null, micAn = null, outAn = null;
    let curBot = null, userSpeakT = 0, idSeq = 1, autoDone = false, pendingText = [];
    let resumeAt = 0;
    let resumeText = false;
    const typedVoice = () => LS.get("typedVoice", "0") === "1";
    const spk = document.createElement("audio"); spk.autoplay = true; document.body.appendChild(spk);
    const tdBuf = new Float32Array(2048);

    const emit = (ev) => { for (const f of listeners) { try { f(ev); } catch (e) { console.error(e); } } };
    const E = {
      S, history, on(f) { listeners.push(f); }, get micAn() { return micAn; }, get outAn() { return outAn; }, speaker: spk,
    };

    function vstate() {
      if (window.__jarvisForce) return window.__jarvisForce;
      if (!S.backend) return "offline";
      if (S.connecting) return "think";
      if (!S.connected) return S.ready ? "idle" : "offline";
      if (S.userSpeaking && now() - userSpeakT > 15000) S.userSpeaking = false;
      const s = S.serverState.startsWith("도우미") ? "helper" : S.serverState.startsWith("생각") ? "think"
              : S.serverState.startsWith("말하는") ? "speak" : "listen";
      if (S.userSpeaking && (s === "listen" || s === "helper" || S.ducked)) return "user";
      return s;
    }
    let lastSent = "";
    function pushState(force) {
      S.vstate = vstate();
      const snap = JSON.stringify(S);
      if (force || snap !== lastSent) { lastSent = snap; emit({type: "state", state: {...S}}); }
    }
    startTicker(100, () => pushState(false));

    function addItem(kind, text, extra) {
      const item = {id: idSeq++, kind, text, ts: now(), ...(extra || {})};
      history.push(item); while (history.length > 200) history.shift();
      emit({type: "item", item});
      return item;
    }
    function updateItem(item) { emit({type: "item_update", id: item.id, text: item.text, cut: !!item.cut}); }
    E.sys = (text) => addItem("sys", text);
    E.addMedia = (card) => addItem("media", (card && (card["제목"] || card["이름"])) || "파일", {card: card || {}});

    const SY = {started: false, on: true, v: 0, map: new Map()};
    function syncItem(e) {
      if (!e || !e.text) return null;
      const k = e.kind === "me" || e.kind === "bot" ? e.kind : e.kind === "job" ? "sys" : null;
      if (!k) return null;
      const dev = e.dev && e.dev !== "구름" ? e.dev : "";
      return {id: idSeq++, kind: k, text: k === "sys" ? "일: " + e.text : e.text, ts: Math.round((e.t || 0) * 1000) || now(),
              sync: e.id, dev, old: !!e["옛"]};
    }
    async function syncLoad() {
      try {
        const r = await fetch("/api/sync/history?n=200", {cache: "no-store"});
        if (r.status === 404 || r.status === 403) { SY.on = false; return; }
        const j = await r.json();
        if (!j || !j.ok) { SY.started = false; return; }
        const xs = (j["줄"] || []).map((e) => { const it = syncItem(e); if (it) SY.map.set(e.id, it); return it; }).filter(Boolean);
        if (xs.length) {
          history.unshift(...xs); while (history.length > 300) history.shift();
          emit({type: "sync"});
        }
        SY.v = j.v || 0;
        syncPoll();
      } catch (_) { SY.started = false; }
    }
    async function syncPoll() {
      while (SY.on) {
        try {
          const r = await fetch("/api/sync/events?after=" + SY.v + "&wait=8", {cache: "no-store"});
          if (r.status === 404 || r.status === 403) { SY.on = false; return; }
          const j = r.ok ? await r.json() : null;
          if (!j || !j.ok) { await new Promise((res) => setTimeout(res, 5000)); continue; }
          if (j["다시"]) { SY.v = j.v || 0; continue; }
          for (const e of j["줄"] || []) {
            SY.v = Math.max(SY.v, e.v || 0);
            if (pc || S.connecting) { SY.map.set(e.id, null); continue; }
            const had = SY.map.get(e.id);
            if (had === null) continue;
            if (had) { if (had.text !== e.text) { had.text = e.text; updateItem(had); } continue; }
            const it = syncItem(e);
            if (!it) continue;
            SY.map.set(e.id, it);
            history.push(it); while (history.length > 200) history.shift();
            emit({type: "item", item: it});
          }
        } catch (_) { await new Promise((res) => setTimeout(res, 5000)); }
      }
    }

    const WSQ = new URLSearchParams(location.search);
    const WS_PORT = /^\d{2,5}$/.test(WSQ.get("ws") || "") ? WSQ.get("ws") : "", WS_KEY = /^[\w-]{16,64}$/.test(WSQ.get("wk") || "") ? WSQ.get("wk") : "";
    const WS_MODE = !!(WS_PORT && WS_KEY);
    async function connectWs(greeting) {
      try { await audioCtx.audioWorklet.addModule("/ui/폰/audio-worklet.js"); }
      catch (e) { clog("worklet", {err: String(e)}); E.sys("소리 장치를 준비하지 못했어요: " + e.message); return false; }
      const player = new AudioWorkletNode(audioCtx, "player", {outputChannelCount: [1]});
      outAn = audioCtx.createAnalyser(); outAn.fftSize = 1024; outAn.smoothingTimeConstant = 0.5;
      player.connect(outAn);
      if (!S.textOnly) outAn.connect(audioCtx.destination);
      let cap = null;
      const ws = new WebSocket("ws://127.0.0.1:" + WS_PORT + "/" + WS_KEY);
      ws.binaryType = "arraybuffer";
      let authed = false;
      if (!S.textOnly && mic) {
        try {
          cap = new AudioWorkletNode(audioCtx, "capture");
          audioCtx.createMediaStreamSource(mic).connect(cap);
          cap.port.onmessage = (e) => { if (authed && ws.readyState === 1) ws.send(e.data); };
        } catch (e) { clog("capture", {err: String(e)}); }
      }
      emit({type: "analysers"});
      const play = (buf) => {
        const s16 = new Int16Array(buf), r = audioCtx.sampleRate / 24000, n = Math.floor(s16.length * r), out = new Float32Array(n);
        for (let i = 0; i < n; i++) { const x = i / r, i0 = Math.floor(x), f = x - i0, a = s16[i0] || 0, b = s16[Math.min(s16.length - 1, i0 + 1)] || 0; out[i] = (a + (b - a) * f) / 32768; }
        player.port.postMessage(out, [out.buffer]);
      };
      const myPc = {connectionState: "new", close() { this.connectionState = "closed"; try { ws.close(1000); } catch (_) {} try { cap && cap.disconnect(); } catch (_) {} try { player.disconnect(); } catch (_) {} }};
      pc = myPc;
      return await new Promise((resolve) => {
        let done = false;
        const fin = (v) => { if (!done) { done = true; resolve(v); } };
        setTimeout(() => fin(false), 15000);
        ws.onopen = () => ws.send(JSON.stringify({greeting, headset: !!S.headset, text_only: !!S.textOnly, standby_ok: hwApi(),
                                                  pet: !!(window.JFace && window.JFace.ready)}));
        ws.onmessage = (e) => {
          if (typeof e.data !== "string") { if (!S.textOnly) play(e.data); return; }
          let m; try { m = JSON.parse(e.data); } catch (_) { return; }
          if (m.type === "auth_ok") {
            authed = true; myPc.connectionState = "connected";
            dc = {get readyState() { return ws.readyState === 1 ? "open" : "closed"; },
                  send(x) { if (typeof x === "string" && x.startsWith("ping:")) return; if (ws.readyState === 1) ws.send(x); },
                  close() { try { ws.close(1000); } catch (_) {} }};
            const q = pendingText; pendingText = []; q.forEach((tx) => sendNow(tx));
            fin(true); return;
          }
          if (m.type === "auth_fail") { E.sys("이 PC 짝 연결이 끊겼어요. 알림 영역 '같은 대화 보기'에서 짝 코드를 다시 넣어 주세요."); fin(false); return; }
          if (m.type === "clear_audio") { player.port.postMessage({cmd: "flush"}); return; }
          if (m.type === "duck") player.port.postMessage({cmd: "gain", v: m.volume});
          else if (m.type === "unduck" || m.type === "interrupted") player.port.postMessage({cmd: "gain", v: 1});
          onMsg(m);
        };
        ws.onclose = (e) => {
          myPc.connectionState = "closed";
          if (!authed) { fin(false); return; }
          if (pc === myPc && S.connected) { E.sys("연결이 끊겼습니다. 구름이 준비되면 다시 연결합니다."); resumeAt = now(); resumeText = S.textOnly; E.stop(); }
        };
      });
    }

    async function poll() {
      let delay = 1500;
      try {
        const resp = await fetch("/api/status", {cache: "no-store"});
        let r = null; try { r = await resp.json(); } catch (_) {}
        if (!resp.ok || !r || !r["본체"]) {
          const err = new Error((r && r["오류"]) || "구름 본체에 연결 안 됨"); err.status = resp.status; throw err;
        }
        S.backend = true;
        if (!SY.started) { SY.started = true; syncLoad(); }
        S.textPath = !!r["글길"]; S.ready = S.textPath || !!(r["입"] && r["귀"]);
        S.ui = r["화면"] || null;
        S.link = r["접속"] || null;
        if (S.ui && S.ui["지금두뇌"] && !S.connected) S.brain = S.ui["지금두뇌"];
        if (S.ui && !S.connected && "이름부르기" in S.ui) S.wake = !!S.ui["이름부르기"];
        S.readyText = S.ready ? "준비됨" : ("준비 중… (" + (r["입"] ? "" : "목소리 ") + (r["귀"] ? "" : "귀 ") + "불러오는 중)");
        if (S.ready) delay = 5000;
        if (S.ready && !autoDone && (opts.autostart || LS.get("autostart", "0") === "1")) { autoDone = true; E.start(); }
        if (S.ready && resumeAt && now() - resumeAt < 600000 && !pc && !S.connecting) {
          resumeAt = 0; E.sys("구름이 다시 켜져서 대화를 다시 연결합니다."); E.start({greeting: false, textOnly: resumeText});
        }
      } catch (e) {
        S.backend = false; S.ready = false; S.link = null;
        S.readyText = (e && e.status === 401) ? "접속 비밀번호가 맞지 않습니다" : "구름 본체에 연결 안 됨";
        delay = 3000;
        if (S.connected && opts.remote) { E.sys("구름 본체와 연결이 끊겼습니다. 다시 켜지면 자동으로 다시 연결합니다."); resumeAt = now(); resumeText = S.textOnly; E.stop(); }
      }
      pushState(false);
      setTimeout(poll, delay);
    }

    function onMsg(m) {
      if (!m.jarvis) return;
      switch (m.type) {
        case "status": S.serverState = m.state; if (m.state !== "말하는 중") curBot = null;
          if (m.state !== "생각 중" && !String(m.state || "").startsWith("도우미")) { S.searchLab = ""; S.turnText = false; }
          if (m.state === "생각 중" || m.state === "말하는 중") S.userSpeaking = false; break;
        case "vad_start": S.userSpeaking = true; userSpeakT = now(); markAct(); break;
        case "vad_stop": S.userSpeaking = false; break;
        case "user": addItem("me", m.text); curBot = null; S.searchLab = ""; S.turnText = false; break;
        case "bot":
          S.searchLab = ""; S.turnText = true;
          if (!curBot) curBot = addItem("bot", "");
          curBot.text += (curBot.text && !/^\n/.test(m.text || "") ? " " : "") + m.text; updateItem(curBot); break;
        case "lead_end": if (curBot) { curBot.lead = true; updateItem(curBot); } curBot = null; break;
        case "interrupted": if (curBot) { curBot.cut = true; updateItem(curBot); } E.sys("말 끊음"); curBot = null;
          spk.volume = 1; S.ducked = false; break;
        case "duck": spk.volume = m.volume; S.ducked = true; break;
        case "unduck": spk.volume = 1; S.ducked = false; break;
        case "echo": E.sys("자기 목소리라 무시: " + m.text); break;
        case "helper":
          if (m.state === "start") E.sys("도우미에게 묻는 중: " + m.text);
          else if (m.state === "progress") E.sys("도우미: " + m.text);
          else if (m.state === "done") E.sys("도우미 답 (" + m.sec + "초)");
          else if (m.state === "error") E.sys("도우미 오류: " + m.text);
          break;
        case "latency": S.lastLatency = {turn: m.turn, total_ms: m.total_ms, parts: m.parts || {}};
          emit({type: "latency", latency: S.lastLatency}); break;
        case "brain": S.brain = m.name;
          if (m.prev) E.sys("두뇌를 '" + m.name + "'(으)로 바꿨습니다" + (m.prev ? " — '" + m.prev + "' 응답 없음" : ""));
          else if (m.reason && m.reason !== "연결") E.sys("두뇌: " + m.name + " (" + m.reason + ")");
          break;
        case "pc":
          if (m.state === "start") { S.pcText = m.text; E.sys("컴퓨터 조작: " + m.text); }
          else { S.pcText = null; E.sys((m.state === "done" ? "완료: " : "못 함: ") + (m.text || "") + (m.where && m.where !== "-" ? " (" + m.where + ")" : "")); }
          break;
        case "pc_action": runPcAction(m); break;
        case "search": {
          const K = {web_search: "웹 검색", read_page: "페이지 읽기", youtube_search: "유튜브", get_weather: "날씨", air_quality: "대기질", exchange_rate: "환율", krw_total: "환율 계산", calendar: "일정", document: "문서", site_read: "사이트", mail_list: "메일", mail_read: "메일"};
          const k = K[m.tool] || "검색";
          if (m.state === "start") { E.sys(k + ": " + (m.text || "")); S.searchLab = /^(web_search|read_page|research)/.test(m.tool || "") ? "웹 찾는 중" : k + " 확인 중"; }
          else if (m.state === "error") { E.sys(k + " 실패: " + (m.text || "")); S.searchLab = ""; }
          else S.searchLab = "";
          break;
        }
        case "job": {
          const j = m.job || {};
          const old = S.jobs[j.id];
          S.jobs[j.id] = j;
          const ids = Object.keys(S.jobs); if (ids.length > 40) delete S.jobs[ids[0]];
          if (!old) E.sys("작업 시작: " + (j["제목"] || ""));
          else if (old["상태"] !== j["상태"] && ["완료", "실패", "취소", "중단됨"].includes(j["상태"])) E.sys("작업 " + j["상태"] + ": " + (j["제목"] || ""));
          emit({type: "job", job: j});
          break;
        }
        case "wake": S.wake = !!m.on; break;
        case "voice_mode":
          if (S.voiceMode && S.voiceMode !== m.mode) E.sys("목소리 인증: " + m.mode);
          S.voiceMode = m.mode; break;
        case "voice": if (m.ok) S.voiceFail = null; break;
        case "voice_fail":
          S.voiceFail = {n: m.n, t: now(), why: m.why};
          if (m.show) E.sys("목소리 확인 실패" + (m.why === "쓰기 확인" ? " — 저장·발송 같은 일은 내 목소리로만 됩니다." : " — 내 목소리로 확인되지 않은 말은 듣지 않았어요."));
          break;
        case "ambient": S.ambientN = m.n; break;
        case "memory":
          if (m.state === "add" && m.text) E.sys("기억함: " + m.text);
          else if (m.state === "forget") E.sys("잊음: " + (m.text || "없음"));
          break;
        case "dictation": onDictation(m); break;
        case "device": runDevice(m); break;
        case "brain_error":
          E.sys("두뇌 '" + m.name + "' 연결 안 됨 (" + m.n + "/" + m.total + (m.reason ? ", " + m.reason : "") + ")");
          break;
        case "yawn": emit({type: "yawn"}); break;
        case "pet": emit({type: "pet", path: m.path, body: m.body}); break;
        case "kbs_card": emit({type: "kbs_card", card: m.card || {}}); break;
        case "media_card": E.addMedia(m.card || {}); break;
        case "kicked": E.sys("다른 기기에서 대화를 시작해서 여기 대화는 끊었습니다. 다시 누르면 이쪽으로 가져옵니다.");
          setTimeout(() => E.stop({noStandby: true}), 50); break;
        case "standby":
          spk.volume = 0;
          E.sys(S.hw && S.hw.on ? "대기 모드 — " + wakeHow() + " 다시 들어요." : "대화를 끊었어요. 다시 누르면 대화합니다.");
          setTimeout(() => E.stop(), 150); break;
      }
      pushState(false);
    }

    const pyApi = () => (window.pywebview && window.pywebview.api) || null;
    const canPc = () => !!(pyApi() && typeof pyApi().pc_action === "function");
    async function runPcAction(m) {
      let res;
      try {
        for (let i = 0; i < 30 && !canPc(); i++) await new Promise((r) => setTimeout(r, 100));
        res = canPc() ? await pyApi().pc_action(m.action)
                      : {ok: false, "이유": "이 화면에는 실행기가 없음", "말": "이 화면에서는 컴퓨터 조작을 할 수 없어요."};
      } catch (e) { res = {ok: false, "이유": String(e).slice(0, 200), "말": "실행하다 오류가 났어요."}; }
      try { dc && dc.send(JSON.stringify({type: "pc_action_result", id: m.id, result: res})); } catch (_) {}
      clog("pc_action", {action: m.action, ok: !!(res && res.ok)});
    }

    async function runDevice(m) {
      let res;
      try {
        for (let i = 0; i < 30 && !(pyApi() && typeof pyApi().device === "function"); i++) await new Promise((r) => setTimeout(r, 100));
        res = (pyApi() && typeof pyApi().device === "function") ? await pyApi().device(m.op, m.args || {})
              : {ok: false, "이유": "no_device", "말": "이 화면에서는 그 일을 할 수 없어요. 구름 프로그램을 업데이트해 주세요."};
      } catch (e) { res = {ok: false, "이유": String(e).slice(0, 200), "말": "기기에서 처리하다 오류가 났어요."}; }
      try { dc && dc.send(JSON.stringify({type: "device_result", id: m.id, result: res})); } catch (_) {}
      clog("device", {op: m.op, ok: !!(res && res.ok)});
    }

    window.__jarvisDeviceEvent = (run_id, ev) => {
      try { dc && dc.readyState === "open" && dc.send(JSON.stringify({type: "device_event", run_id, event: ev})); return true; } catch (_) { return false; }
    };

    function onDictation(m) {
      S.dictating = false;
      const t = String(m.text || "").trim();
      if (!t) { E.sys("받아쓰기: 알아들은 말이 없어요."); return; }
      E.sys("받아쓰기: " + t);
      if (pyApi() && typeof pyApi().paste_text === "function") pyApi().paste_text(t).catch(() => {});
    }
    E.dictate = async function (on) {
      if (on) {
        if (S.textOnly && pc && !S.connecting) E.stop({noStandby: true});
        if (!pc && !S.connecting) { await E.start({greeting: false}); }
        for (let i = 0; i < 60 && !(dc && dc.readyState === "open"); i++) await new Promise((r) => setTimeout(r, 100));
        S.dictating = true;
      }
      try { dc && dc.readyState === "open" && dc.send(JSON.stringify({type: "dictate", on: !!on})); } catch (_) {}
      pushState(true);
    };
    E.setWake = async function (on) {
      S.wake = !!on;
      try { dc && dc.readyState === "open" && dc.send(JSON.stringify({type: "wake", on: !!on})); } catch (_) {}
      try { await fetch("/api/ui", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({"이름부르기": !!on})}); } catch (_) {}
      pushState(true);
    };

    function closePeer() {
      if (pingT) { pingT(); pingT = null; }
      try { dc && dc.close(); } catch (_) {}
      try { pc && pc.close(); } catch (_) {}
      pc = dc = null;
    }

    function attachOut(stream) {
      spk.srcObject = stream; spk.volume = 1;
      spk.play().then(() => clog("speaker", {playing: true})).catch((e) => clog("speaker", {playing: false, err: String(e)}));
      try {
        if (outSrc) outSrc.disconnect();
        outAn = audioCtx.createAnalyser(); outAn.fftSize = 1024; outAn.smoothingTimeConstant = 0.5;
        outSrc = audioCtx.createMediaStreamSource(stream);
        outSrc.connect(outAn);
        emit({type: "analysers"});
      } catch (e) { clog("outAnalyser", {err: String(e)}); }
    }

    async function connectOnce(greeting) {
      pc = new RTCPeerConnection({iceServers: []});
      const t = mic.getAudioTracks()[0];
      pc.addTransceiver(t, {direction: "sendrecv", streams: [mic]});
      dc = pc.createDataChannel("chat", {ordered: true});
      dc.onmessage = (e) => { try { onMsg(JSON.parse(e.data)); } catch (_) {} };
      dc.onopen = () => {
        pingT = startTicker(1000, () => { try { dc && dc.readyState === "open" && dc.send("ping: " + now()); } catch (_) {} });
        const q = pendingText; pendingText = [];
        q.forEach((tx) => sendNow(tx));
      };
      pc.ontrack = (e) => attachOut(e.streams[0] || new MediaStream([e.track]));
      const myPc = pc;
      pc.onconnectionstatechange = () => {
        if (myPc !== pc || !S.connected) return;
        if (["failed", "closed", "disconnected"].includes(myPc.connectionState)) { E.sys("연결이 끊겼습니다. 구름이 준비되면 다시 연결합니다."); resumeAt = now(); resumeText = S.textOnly; E.stop(); }
      };
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      await new Promise((res) => {
        if (pc.iceGatheringState === "complete") return res();
        const f = () => { if (pc.iceGatheringState === "complete") { pc.removeEventListener("icegatheringstatechange", f); res(); } };
        pc.addEventListener("icegatheringstatechange", f);
        setTimeout(res, 2000);
      });
      for (let i = 0; i < 20 && !canPc() && /[?&]app=1/.test(location.search); i++) await new Promise((r) => setTimeout(r, 100));
      const body = {sdp: pc.localDescription.sdp, type: pc.localDescription.type,
                    request_data: {barge_mode: S.headset ? "즉시" : "확인", greeting, pc_action: canPc(),
                                   device_ops: !!(pyApi() && typeof pyApi().device === "function"),
                                   browser_ops: !!(pyApi() && typeof pyApi().device === "function"), ui_ver: 2,
                                   standby_ok: hwApi(), text_only: !!S.textOnly}};
      try {
        const resp = await fetch("/api/offer", {method: "POST", headers: {"Content-Type": "application/json"},
                                                body: JSON.stringify(body)});
        const ans = await resp.json();
        if (!resp.ok || !ans.sdp) throw new Error(ans["오류"] || ans.detail || ("HTTP " + resp.status));
        await pc.setRemoteDescription(ans);
      } catch (e) { E.sys("구름 연결 실패: " + e.message); return false; }
      const t0 = now();
      while (now() - t0 < 6000) {
        if (myPc.connectionState === "connected") return true;
        if (myPc.connectionState === "failed") return false;
        await new Promise(r => setTimeout(r, 100));
      }
      return false;
    }

    function textEvent(ev) {
      const k = ev && ev.type;
      if (k === "turn_start") { S.serverState = "생각 중"; return; }
      if (k === "turn_end") { S.serverState = "듣는 중"; curBot = null; return; }
      if (k === "error") { if (ev["말"]) E.sys(ev["말"]); S.serverState = "듣는 중"; curBot = null; return; }
      if (k === "queued" || k === "session" || k === "typed") return;
      onMsg({jarvis: true, ...ev});
    }
    async function connectText() {
      const myPc = {connectionState: "connected", close() { this.connectionState = "closed"; }};
      pc = myPc;
      let after = 0;
      try { const st = await (await fetch("/api/textchat/status", {cache: "no-store"})).json(); after = (st && st["번호"]) || 0; }
      catch (_) { pc = null; return false; }
      dc = {readyState: "open",
            send(x) {
              if (typeof x !== "string" || x.startsWith("ping:")) return;
              fetch("/api/textchat/send", {method: "POST", headers: {"Content-Type": "application/json"}, body: x})
                .then((r) => r.json()).then((j) => { if (j && !j.ok && j["말"]) { E.sys(j["말"]); S.serverState = "듣는 중"; } })
                .catch(() => { E.sys("보내지 못했습니다. 구름이 켜져 있는지 확인해 주세요."); S.serverState = "듣는 중"; });
            },
            close() {}};
      (async () => {
        while (pc === myPc) {
          try {
            const r = await fetch("/api/textchat/events?after=" + after + "&wait=20", {cache: "no-store"});
            const j = r.ok ? await r.json() : null;
            if (!j || !j.ok) { await new Promise((res) => setTimeout(res, 1500)); continue; }
            if (j["다시"]) { after = j["번호"] || 0; continue; }
            for (const ev of j["사건"] || []) { after = Math.max(after, ev["번호"] || 0); if (pc === myPc) textEvent(ev); }
          } catch (_) { await new Promise((res) => setTimeout(res, 1500)); }
        }
      })();
      const q = pendingText; pendingText = []; q.forEach((tx) => sendNow(tx));
      return true;
    }

    E.start = async function (o) {
      if (pc || S.connecting || !S.ready) return;
      const greeting = !(o && o.greeting === false);
      const textOnly = !!(o && o.textOnly) || !!S.textPath;
      S.connecting = true; S.standby = false; S.textOnly = textOnly; spk.muted = textOnly; markAct(); pushState(true);
      await hwListen(false);
      if (textOnly) {
        S.gum = {ok: false, text: true};
        audioCtx = new AudioContext();
        mic = audioCtx.createMediaStreamDestination().stream;
      } else try {
        mic = await navigator.mediaDevices.getUserMedia({
          audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1}
        });
        const tr = mic.getAudioTracks()[0];
        S.gum = {ok: true, label: tr.label, settings: tr.getSettings()};
        clog("getUserMedia", S.gum);
      } catch (e) {
        S.gum = {ok: false, err: e.name + ": " + e.message};
        clog("getUserMedia", S.gum);
        if (!pendingText.length) {
          E.sys(e.name === "NotFoundError" ? "마이크를 찾을 수 없습니다. 마이크(또는 이어폰 마이크)가 연결돼 있는지 확인해 주세요."
                                           : "마이크를 쓸 수 없습니다: " + e.message);
          S.connecting = false; pushState(true); enterStandby(); return;
        }
        E.sys("마이크가 없어 글자로만 대화합니다.");
        audioCtx = new AudioContext();
        mic = audioCtx.createMediaStreamDestination().stream;
      }
      audioCtx = audioCtx || new AudioContext();
      try { await audioCtx.resume(); } catch (_) {}
      micAn = audioCtx.createAnalyser(); micAn.fftSize = 1024; micAn.smoothingTimeConstant = 0.5;
      audioCtx.createMediaStreamSource(mic).connect(micAn);
      emit({type: "analysers"});
      for (let attempt = 1; attempt <= 3; attempt++) {
        const ok = S.textPath ? await connectText() : WS_MODE ? await connectWs(greeting) : await connectOnce(greeting);
        if (ok) break;
        closePeer();
        if (attempt < 3) E.sys("연결이 늦어 다시 시도합니다… (" + (attempt + 1) + "번째)");
        else { E.sys("구름에 연결하지 못했습니다. 잠시 후 다시 눌러 주세요."); S.connecting = false; E.stop(); return; }
      }
      S.connecting = false; S.connected = true; S.serverState = "듣는 중";
      clog("connected", {audioCtx: audioCtx.state});
      if (!S.textPath) E.sys(S.textOnly ? "글 대화 연결됨 — 답은 글로만 와요(소리 없음). 말로 하려면 마이크 단추를 누르세요." : "대화 연결됨 — 편하게 말씀하세요.");
      pushState(true);
    };

    E.stop = function (o) {
      closePeer();
      try { mic && mic.getTracks().forEach(t => t.stop()); } catch (_) {}
      try { audioCtx && audioCtx.close(); } catch (_) {}
      mic = audioCtx = outSrc = micAn = outAn = null; curBot = null;
      emit({type: "analysers"});
      S.connected = false; S.connecting = false; S.serverState = "대기"; S.userSpeaking = false; S.ducked = false;
      S.textOnly = false; spk.muted = false;
      spk.volume = 1;
      if (!(o && o.noStandby)) enterStandby(); else { S.standby = false; hwListen(false); }
      pushState(true);
    };
    E.toggle = () => (S.textOnly && pc && !S.connecting ? (resumeAt = 0, E.stop({noStandby: true}), E.start())
                      : pc || S.connecting ? (resumeAt = 0, E.stop()) : E.start());

    function sendNow(x) {
      const o = typeof x === "string" ? {text: x} : (x || {});
      const m = {type: "text", text: o.text || "", speak: typedVoice()};
      if (o.files && o.files.length) m.files = o.files.map((f) => f.id || f);
      if (o.screen) { m.screen = true; m.from = String(o.from || "화면조작").slice(0, 20); }
      try { dc.send(JSON.stringify(m)); } catch (e) { E.sys("보내지 못했습니다: " + e.message); }
    }
    E.sendText = function (text, files, sopts) {
      text = String(text || "").trim();
      files = Array.isArray(files) ? files.filter((f) => f && f.id).slice(0, 5) : [];
      if (!text && !files.length) return;
      if (!S.ready) { E.sys("구름이 아직 준비 중입니다. 잠시 후 다시 보내 주세요."); return; }
      files.forEach((f) => addItem("me", "📎 " + (f.label || f.name || "파일"), {typed: true, file: true}));
      if (text) addItem("me", text, {typed: true});
      curBot = null; markAct();
      const scr = !!(sopts && sopts.screen);
      if (files.length || scr) text = scr ? {text, files, screen: true, from: sopts.from || "화면조작"} : {text, files};
      if (dc && dc.readyState === "open" && S.textOnly && typedVoice()) {
        pendingText.push(text); resumeAt = 0; E.stop({noStandby: true}); E.start({greeting: false});
      } else if (dc && dc.readyState === "open") sendNow(text);
      else { pendingText.push(text); if (!pc && !S.connecting) E.start({greeting: false, textOnly: !typedVoice()}); }
    };
    E.setHeadset = (on) => { S.headset = !!on; LS.set("headset", on ? "1" : "0"); pushState(true); };
    E.levels = () => ({ mic: rms01(micAn, tdBuf), out: rms01(outAn, tdBuf) });
    E.sync = () => ({state: {...S, vstate: vstate()}, history: history.slice()});

    function hwApi() { return !!(pyApi() && typeof pyApi().wake_conf === "function"); }
    function wakeName() { return (S.hw && S.hw.name) || "구름"; }
    function wakeHow() { return S.hw && S.hw.name && S.hw.name !== "구름" ? "'" + (window.callForm || String)(S.hw.name) + "'(또는 '구름')라고 부르시면" : "'구름'라고 부르시면"; }
    E.wakeName = wakeName;
    let lastAct = now();
    function markAct() { lastAct = now(); }
    async function hwListen(on) {
      if (!hwApi()) return;
      try { const r = await pyApi().wake_listen(!!on); if (r) S.hw = r; } catch (_) {}
    }
    function enterStandby() {
      if (!(S.hw && S.hw.on)) { S.standby = false; return; }
      S.standby = true; hwListen(true); pushState(true);
    }
    E.setHotword = async function (conf) {
      if (!hwApi()) return null;
      try { S.hw = await pyApi().wake_conf(conf || null); } catch (_) {}
      if (S.hw && S.hw.on) { if (!pc && !S.connecting) enterStandby(); }
      else { S.standby = false; hwListen(false); }
      pushState(true);
      return S.hw;
    };
    window.__jarvisWake = function (info) {
      if (S.textOnly && pc && !S.connecting) { E.stop({noStandby: true}); }
      if (pc || S.connecting) return false;
      const heard = String((info && info["호출어이름"]) || "구름").slice(0, 20);
      if (!S.ready) { E.sys("'" + heard + "' 들림 — 그런데 본체가 아직 준비 중이에요."); return false; }
      clog("wake", info || {});
      E.sys("'" + heard + "' 들림 — 말씀하세요.");
      E.start({greeting: false});
      return true;
    };
    (async () => {
      for (let i = 0; i < 60 && !hwApi(); i++) await new Promise((r) => setTimeout(r, 100));
      if (!hwApi()) return;
      await E.setHotword(null);
    })();
    let hwPollT = 0;
    startTicker(1000, () => {
      const hw = S.hw;
      if (S.standby && hwApi() && now() - hwPollT > 5000) {
        hwPollT = now();
        pyApi().wake_conf(null).then((r) => { if (r) { const ch = JSON.stringify(r) !== JSON.stringify(S.hw); S.hw = r; if (ch) pushState(true); } }).catch(() => {});
      }
      if (!(hw && hw.on && hw.idle_s > 0) || !S.connected || S.connecting) return;
      const jobBusy = Object.values(S.jobs).some((j) => j && !["완료", "실패", "취소", "중단됨"].includes(j["상태"]));
      if (S.userSpeaking || S.dictating || S.pcText || jobBusy || (S.serverState && S.serverState !== "듣는 중")) { markAct(); return; }
      if (now() - lastAct > hw.idle_s * 1000) {
        E.sys(Math.round(hw.idle_s) + "초 동안 말씀이 없어 대기로 돌아갑니다. " + wakeHow() + " 다시 들어요.");
        E.stop();
      }
    });

    startTicker(33, () => { if (S.connected) emit({type: "viz", ...E.levels()}); });
    window.addEventListener("error", (e) => clog("error", {msg: String(e.message)}));
    poll();
    return E;
  }

  function host(engine, onCmd) {
    const bc = new BroadcastChannel("jarvis");
    engine.on((ev) => { try { bc.postMessage(ev.type === "sync" ? {from: "host", type: "sync", ...engine.sync()} : {from: "host", ...ev}); } catch (_) {} });
    bc.onmessage = (e) => {
      const m = e.data || {};
      if (m.from !== "remote") return;
      switch (m.cmd) {
        case "sync": bc.postMessage({from: "host", type: "sync", ...engine.sync()}); break;
        case "start": engine.start(m.opts); break;
        case "stop": engine.stop(); break;
        case "toggle": engine.toggle(); break;
        case "text": engine.sendText(m.text, m.files, m.opts); break;
        case "sys": if (engine.sys) engine.sys(String(m.text || "").slice(0, 300)); break;
        case "headset": engine.setHeadset(m.on); break;
        case "wake": engine.setWake(m.on); break;
        case "dictate": engine.dictate(m.on); break;
        case "hotword": if (engine.setHotword) engine.setHotword(m.conf); break;
        default: if (onCmd) onCmd(m);
      }
    };
    startTicker(1000, () => bc.postMessage({from: "host", type: "alive"}));
    return bc;
  }

  function createRemote() {
    const bc = new BroadcastChannel("jarvis");
    const listeners = [];
    const S = { ready: false, backend: false, connected: false, connecting: false, vstate: "offline", host: false,
                readyText: "구름 얼굴 창 기다리는 중…" };
    const history = [];
    let lastHeard = 0, synced = false;
    const emit = (ev) => { for (const f of listeners) { try { f(ev); } catch (e) { console.error(e); } } };
    const R = { S, history, remote: true, on(f) { listeners.push(f); } };
    const send = (m) => bc.postMessage({from: "remote", ...m});
    bc.onmessage = (e) => {
      const m = e.data || {};
      if (m.from !== "host") return;
      lastHeard = now();
      if (m.type === "sync") {
        synced = true;
        Object.assign(S, m.state, {host: true});
        history.length = 0; m.history.forEach((x) => history.push(x));
        emit({type: "sync"}); emit({type: "state", state: {...S}});
        return;
      }
      if (!synced) { send({cmd: "sync"}); return; }
      if (m.type === "state") { Object.assign(S, m.state, {host: true}); }
      else if (m.type === "item") { history.push(m.item); while (history.length > 200) history.shift(); }
      else if (m.type === "item_update") { const it = history.find((x) => x.id === m.id); if (it) { it.text = m.text; it.cut = m.cut; } }
      if (m.type !== "alive") emit(m);
    };
    setInterval(() => {
      if (!synced) send({cmd: "sync"});
      if (synced && now() - lastHeard > 4000) {
        synced = false; S.vstate = "offline"; S.backend = false; S.connected = false; S.readyText = "구름 얼굴 창과 연결이 끊김";
        emit({type: "state", state: {...S}});
      }
    }, 1000);
    send({cmd: "sync"});
    R.start = (o) => send({cmd: "start", opts: o});
    R.stop = () => send({cmd: "stop"});
    R.toggle = () => send({cmd: "toggle"});
    R.sendText = (text, files, opts) => send({cmd: "text", text, files, opts});
    R.sys = (text) => send({cmd: "sys", text});
    R.setHeadset = (on) => { LS.set("headset", on ? "1" : "0"); send({cmd: "headset", on}); };
    R.command = (m) => send(m);
    R.setWake = (on) => { S.wake = !!on; send({cmd: "wake", on: !!on}); };
    R.dictate = (on) => send({cmd: "dictate", on: !!on});
    R.setHotword = (conf) => send({cmd: "hotword", conf});
    return R;
  }

  window.JarvisEngine = { create: createEngine, host, remote: createRemote, LS, clog };
})();
