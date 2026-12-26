/* 구름 공개판 다국어(ko / en / zh / ja) — 화면 문구 치환 + 언어 선택 상자(설정 맨 위 & 처음 설정 화면).
   기본 언어는 서버 설정(GUREUM_PAN.언어)을 따르며, 사용자가 바꾸면 즉시 화면에 반영되고 대표 PC 의 설정에 저장된다. */
(function () {
  "use strict";
  const SUPPORTED = ["ko", "en", "zh", "ja"];
  const NAMES = {ko: "한국어", en: "English", zh: "中文", ja: "日本語"};
  const PAN = window.GUREUM_PAN || {};
  const FAR = !!PAN.붙은기기;

  function norm(v) {
    const s = String(v || "").trim().toLowerCase().replace("_", "-").split("-")[0];
    return SUPPORTED.includes(s) ? s : "ko";
  }

  // Exact-text translation table: Korean source -> {en, zh, ja}
  const DICT = {
    "구름": {en: "Gureum", zh: "Gureum", ja: "Gureum"},
    "내 음성 비서": {en: "My AI Assistant", zh: "我的 AI 助手", ja: "パーソナル AI アシスタント"},
    "원격 접속": {en: "Remote Access", zh: "远程连接", ja: "リモート接続"},
    "확인 중…": {en: "Checking…", zh: "检查中…", ja: "確認中…"},
    "듣는 중": {en: "Ready", zh: "就绪", ja: "待機中"},
    "생각 중": {en: "Thinking…", zh: "思考中…", ja: "考え中…"},
    "말하는 중": {en: "Replying…", zh: "回复中…", ja: "回答中…"},
    "파일 읽는 중": {en: "Reading file…", zh: "读取文件中…", ja: "ファイル読込中…"},
    "연결 끊김": {en: "Disconnected", zh: "已断开", ja: "切断されました"},
    "대화": {en: "Chat", zh: "对话", ja: "チャット"},
    "단톡방": {en: "Rooms", zh: "群聊", ja: "ルーム"},
    "작업": {en: "Tasks", zh: "任务", ja: "タスク"},
    "작업 센터": {en: "Task Center", zh: "任务中心", ja: "タスクセンター"},
    "기억": {en: "Memory", zh: "记忆", ja: "記憶"},
    "설정": {en: "Settings", zh: "设置", ja: "設定"},
    "메뉴": {en: "Menu", zh: "菜单", ja: "メニュー"},
    "닫기": {en: "Close", zh: "关闭", ja: "閉じる"},
    "저장": {en: "Save", zh: "保存", ja: "保存"},
    "추가": {en: "Add", zh: "添加", ja: "追加"},
    "찾기": {en: "Find", zh: "查找", ja: "検索"},
    "다시 찾기": {en: "Scan Again", zh: "重新查找", ja: "再スキャン"},
    "연결 시험": {en: "Test Connection", zh: "测试连接", ja: "接続テスト"},
    "이 AI 로 시작": {en: "Start with this AI", zh: "使用此 AI 开始", ja: "この AI で開始"},
    "열쇠 넣기": {en: "Enter API Key", zh: "输入密钥", ja: "API キーを入力"},
    "붙이기": {en: "Pair", zh: "配对连接", ja: "接続する"},
    "거절": {en: "Decline", zh: "拒绝", ja: "拒否"},
    "끊기": {en: "Disconnect", zh: "断开", ja: "切断"},
    "지우기": {en: "Delete", zh: "删除", ja: "削除"},
    "연결 지우기": {en: "Remove Connection", zh: "清除连接", ja: "接続を削除"},
    "붙어서 쓰기": {en: "Connect to PC", zh: "连接到主机", ja: "ホスト PC に接続"},
    "폴더 열기": {en: "Open Folder", zh: "打开文件夹", ja: "フォルダを開く"},
    "QR 띄우기": {en: "Show QR Code", zh: "显示二维码", ja: "QR を表示"},
    "연결 글 복사(다른 PC 용)": {en: "Copy Pairing Link (for another PC)", zh: "复制配对链接（用于其他电脑）", ja: "接続リンクをコピー（別 PC 用）"},
    "메시지 보내기": {en: "Type a message", zh: "输入消息", ja: "メッセージを入力"},
    "먼저 AI 를 연결해 주세요": {en: "Connect an AI model first", zh: "请先连接 AI 模型", ja: "先に AI モデルを接続してください"},
    "아래에 글로 써서 보내세요.": {en: "Type a message below to get started.", zh: "请在下方输入文字开始对话。", ja: "下にメッセージを入力して送信してください。"},
    "아직 작업이 없습니다.": {en: "No tasks yet.", zh: "暂无任务。", ja: "タスクはまだありません。"},
    "오래 걸리는 일이 여기에 보여요. 끝나면 구름이 알려 드립니다.": {en: "Long-running tasks appear here. Gureum will notify you when done.", zh: "耗时任务会显示在这里，完成后会通知您。", ja: "時間のかかる作業がここに表示されます。完了するとお知らせします。"},
    "구름이 기억하는 것 — 말로 \"○○ 기억해\" / \"○○ 잊어\". 비밀번호·카드번호는 가려서 저장됩니다.": {en: "Things Gureum remembers — say \"remember ...\" or \"forget ...\". Passwords & card numbers are masked.", zh: "Gureum 记住的内容——说“记住…”或“忘记…”。密码与卡号会自动脱敏。", ja: "Gureum が記憶している内容です。「〇〇を覚えて」「忘れて」で管理できます。パスワード等はマスクされます。"},
    "직접 적어서 기억시키기": {en: "Add a memory directly", zh: "直接添加一条记忆", ja: "直接入力して記憶させる"},
    "대화 일기 (대화가 끝나면 짧게 요약해 날짜별로 저장)": {en: "Conversation Diary (short daily summaries saved locally)", zh: "对话日记（对话结束后按日期简短总结并本地保存）", ja: "会話日記（会話終了後に日付別で短く要約してローカル保存）"},
    "화면 밝기": {en: "Theme", zh: "界面主题", ja: "テーマ"},
    "밝게 = 흰 바탕·잘 보이는 글씨(기본) / 어둡게 = 밤에 눈부시지 않게. 이 기기에만 기억해요.": {en: "Light (default) or Dark mode. Saved on this device only.", zh: "浅色（默认）或深色模式，仅保存在当前设备。", ja: "ライト（標準）またはダークモード。この端末にのみ保存されます。"},
    "밝게(기본)": {en: "Light (Default)", zh: "浅色（默认）", ja: "ライト（標準）"},
    "어둡게": {en: "Dark", zh: "深色", ja: "ダーク"},
    "AI 모델": {en: "AI Models", zh: "AI 模型", ja: "AI モデル"},
    "대화에 쓰는 AI 를 골라요. 내 그래픽카드로 돌리는 AI 나 클라우드 AI 열쇠를 연결할 수 있어요.": {en: "Choose the AI for chat. Connect your local GPU AI or a cloud AI API key.", zh: "选择用于对话的 AI，可连接本地显卡 AI 或云端 API 密钥。", ja: "会話に使う AI を選びます。ローカル GPU AI やクラウド API キーを接続できます。"},
    "구름 대화 AI": {en: "Chat AI", zh: "对话 AI", ja: "チャット AI"},
    "고급 모델도 보기": {en: "Show advanced models", zh: "显示高级模型", ja: "詳細モデルも表示"},
    "바꾸면 다음 말부터 바로 적용돼요.": {en: "Takes effect on your next message.", zh: "切换后将在下一条消息立即生效。", ja: "変更は次のメッセージからすぐに反映されます。"},
    "+ 내 AI 모델 추가": {en: "+ Add My AI Model", zh: "+ 添加我的 AI 模型", ja: "+ AI モデルを追加"},
    "어떤 AI 를 연결할까요?": {en: "Which AI would you like to connect?", zh: "要连接哪种 AI？", ja: "どの AI を接続しますか？"},
    "클라우드 AI — 내 열쇠(API 키)로 연결": {en: "Cloud AI — Connect with your API key", zh: "云端 AI — 使用自己的 API 密钥连接", ja: "クラウド AI — 自分の API キーで接続"},
    "모델 불러오기": {en: "Fetch Models", zh: "获取模型列表", ja: "モデル読込"},
    "생각 켜기(최대로 — 서버가 못 받으면 자동으로 꺼요)": {en: "Enable reasoning (auto-disabled if server does not support it)", zh: "开启深度思考（若服务器不支持将自动关闭）", ja: "思考モードを有効化（非対応サーバーでは自動オフ）"},
    "핸드폰 연결": {en: "Phone & Device Pairing", zh: "手机与设备连接", ja: "スマホ・端末接続"},
    "폰·다른 기기 연결": {en: "Phone & Device Pairing", zh: "手机与设备连接", ja: "スマホ・端末接続"},
    "폰·다른 기기 연결 켜기": {en: "Enable Phone & Device Pairing", zh: "开启手机与其他设备连接", ja: "スマホ・別端末からの接続を有効にする"},
    "집 밖에서도 쓰기 (내 테일스케일 주소로)": {en: "Allow remote access outside home (via your Tailscale)", zh: "允许在外访问（通过您的 Tailscale 地址）", ja: "外出先からも使う（自分の Tailscale 経由）"},
    "붙어 있는 기기": {en: "Paired Devices", zh: "已连接设备", ja: "接続済みの端末"},
    "붙어 있는 기기가 아직 없어요.": {en: "No paired devices yet.", zh: "暂无已连接设备。", ja: "接続されている端末はまだありません。"},
    "다른 PC 의 구름에 붙어서 쓰기": {en: "Connect to Gureum on Another PC", zh: "连接到另一台电脑上的 Gureum", ja: "別の PC の Gureum に接続して使う"},
    "이미 구름을 쓰는 PC(대표 PC)가 있으면, 이 PC 는 AI 를 연결하지 않고 그 구름에 붙어 같은 대화를 쓸 수 있어요.": {en: "If you already run Gureum on a main PC, this PC can connect to it without setting up AI locally.", zh: "如果您已在主机电脑上运行 Gureum，本机无需配置 AI 即可直接连接共享对话。", ja: "すでにメイン PC で Gureum を動かしていれば、この PC に AI を設定せずそのまま接続して使えます。"},
    "앱·서비스 연결": {en: "App & Service Connections", zh: "应用与服务连接", ja: "アプリ・サービス連携"},
    "연결 정보는 이 PC 에만 있어요. 로그인은 구글 화면이나 앱 안 로그인 창에서 직접 하고, 구름은 비밀번호를 받지 않아요.": {en: "Credentials stay on this PC only. You sign in directly; Gureum never sees your password.", zh: "连接信息仅保存在本机。您直接在登录窗口登录，Gureum 不会获取密码。", ja: "接続情報はこの PC のみに保存されます。ログインは直接行い、Gureum はパスワードを受け取りません。"},
    "허락 단계": {en: "Approval Level", zh: "授权确认级别", ja: "確認レベル"},
    "로그인 정보 모두 지우기": {en: "Clear All Saved Browser Logins", zh: "清除所有浏览器登录信息", ja: "ブラウザのログイン情報をすべて削除"},
    "작업 PC 준비": {en: "Work PC Setup (WSL)", zh: "工作环境准备 (WSL)", ja: "作業用 PC 準備 (WSL)"},
    "구름 끄기": {en: "Quit Gureum", zh: "关闭 Gureum", ja: "Gureum を終了"},
    "구름 접속 프로그램 끄기 (본체는 그대로)": {en: "Close Client (Main PC stays running)", zh: "关闭客户端（主机继续运行）", ja: "クライアントを終了（ホストは稼働継続）"},
    "구름을 쓰려면 AI 를 하나 연결해 주세요": {en: "Connect an AI model to start using Gureum", zh: "请先连接一个 AI 模型以开始使用 Gureum", ja: "Gureum を使うには AI モデルを 1 つ接続してください"},
    "구름은 이미 돌리고 있는 AI 에 연결해서 씁니다. 이 PC 나 집 안 다른 PC 의 AI, 또는 클라우드 AI 를 내 열쇠로 연결할 수 있어요.": {en: "Gureum connects to your existing AI — local on this PC, on another PC at home, or a cloud AI via your own API key.", zh: "Gureum 可直接连接您现有的 AI：本机 AI、家中其他电脑的 AI，或通过您的密钥连接云端 AI。", ja: "Gureum はお手元の AI に接続して使います。この PC や家庭内別 PC の AI、またはご自身の API キーでクラウド AI に接続できます。"},
    "이 PC 에서 켜진 AI": {en: "Local AI Running on This PC", zh: "本机正在运行的 AI", ja: "この PC で稼働中の AI"},
    "주소 직접 넣기": {en: "Enter Server Address", zh: "手动输入地址", ja: "アドレスを直接入力"},
    "이 PC 나 집 안 다른 PC 에서 돌리는 AI 의 주소예요. IP 만 넣어도 그 주소에서 찾아봅니다.": {en: "Address of an AI server on this PC or another PC on your LAN. Entering just an IP auto-checks common ports.", zh: "输入本机或局域网其他电脑上的 AI 地址，仅输入 IP 也会自动检测常用端口。", ja: "この PC や家庭内別 PC の AI サーバーのアドレスです。IP だけでも一般的なポートを自動確認します。"},
    "클라우드 AI 열쇠": {en: "Cloud AI API Key", zh: "云端 AI 密钥", ja: "クラウド AI キー"},
    "Claude · GPT · Gemini 를 내 API 키로 연결해요. 쓴 만큼 그 회사에 요금이 나가고, 대화가 그 회사로 전해집니다.": {en: "Connect Claude, GPT, or Gemini with your own API key. Usage is billed by the provider.", zh: "使用您自己的 API 密钥连接 Claude、GPT 或 Gemini，按服务商标准计费。", ja: "ご自身の API キーで Claude・GPT・Gemini に接続します。利用料は各社から課金されます。"},
    "찾는 중이에요…": {en: "Scanning…", zh: "正在查找…", ja: "検索中…"},
    "지금 이 PC 에서 켜져 있는 AI 를 찾지 못했어요. LM Studio·Ollama·llama.cpp 같은 프로그램에서 모델을 올리고 서버를 켠 뒤 [다시 찾기]를 눌러 주세요.": {en: "No running local AI found on this PC. Start a server in LM Studio, Ollama, or llama.cpp and click [Scan Again].", zh: "未在本机检测到正在运行的 AI。请在 LM Studio、Ollama 或 llama.cpp 中启动服务后点击「重新查找」。", ja: "この PC で稼働中の AI が見つかりませんでした。LM Studio・Ollama・llama.cpp 等でサーバーを起動してから「再スキャン」を押してください。"},
    "열쇠(선택) — 서버가 열쇠를 요구할 때만": {en: "API Key (optional — only if server requires one)", zh: "密钥（可选，仅当服务器需要时填写）", ja: "キー（任意・サーバーが要求する場合のみ）"},
    "없으면 비워 두세요": {en: "Leave blank if none", zh: "没有请留空", ja: "不要な場合は空欄"},
    "이 PC 그래픽카드": {en: "This PC GPU", zh: "本机显卡", ja: "この PC の GPU"},
    "까닭 보기": {en: "Why?", zh: "查看原因", ja: "理由を見る"},
    "접기": {en: "Hide", zh: "收起", ja: "閉じる"},
    "말로 하는 대화는 아직 준비 중이에요. 지금은 아래에 글로 써서 보내 주세요.": {en: "Voice chat is coming in a future step. Please type your message below for now.", zh: "语音对话正在开发中，目前请在下方输入文字对话。", ja: "音声会話は準備中です。現在は下にテキストで入力してください。"},
    "AI 단톡방은 아직 준비 중이에요. 내가 연결한 AI 들이 함께 일하는 방으로 다음 단계에 붙습니다.": {en: "Multi-AI group rooms are coming in a future step.", zh: "AI 群聊房间功能正在开发中，将在后续版本上线。", ja: "マルチ AI ルーム機能は今後のアップデートで追加予定です。"},
    "AI 가 연결됐어요. 아래에 글을 써서 말을 걸어 보세요.": {en: "AI connected! Type a message below to start chatting.", zh: "AI 已连接！请在下方输入文字开始聊天。", ja: "AI が接続されました。下にメッセージを入力して話しかけてみてください。"},
    "언어": {en: "Language", zh: "语言", ja: "言語"},
    "화면 글자와 구름이 답하는 언어를 골라요 (한국어 · English · 中文 · 日本語).": {en: "Choose the interface and reply language (한국어 · English · 中文 · 日本語).", zh: "选择界面显示语言以及 Gureum 的默认回复语言。", ja: "画面表示と Gureum の標準回答言語を選択します。"},
    "바꿨어요. 다음 말부터 이 언어로 답해요.": {en: "Updated! Gureum will reply in this language from your next message.", zh: "已切换！下一条消息起将使用该语言回复。", ja: "変更しました。次のメッセージからこの言語で回答します。"},
    "목소리 대화": {en: "Voice Conversation", zh: "语音对话", ja: "音声会話"},
    "설치 없이 브라우저 음성으로 바로 말하고 듣거나, 내 PC·집 안의 로컬 STT·TTS 서버를 연결해요.": {en: "Speak and listen immediately with built-in browser voice, or connect your own local STT/TTS server.", zh: "无需安装即可用浏览器内置语音直接对话，也可连接您的本地 STT/TTS 服务器。", ja: "追加インストール不要でブラウザ標準音声による会話ができ、手元のローカル STT/TTS サーバーも接続できます。"},
    "말 속도": {en: "Speed", zh: "语速", ja: "話す速さ"},
    "글 답도 소리로 읽기": {en: "Read typed replies aloud", zh: "朗读文字回复", ja: "テキスト回答も読み上げる"},
    "답 끝나면 이어서 듣기": {en: "Auto-listen after reply", zh: "回复后自动继续聆听", ja: "回答後に自動で聞き続ける"},
    "음성 방식": {en: "Voice Engine", zh: "语音引擎", ja: "音声方式"},
    "브라우저 기본 음성(설치 없음)": {en: "Browser Built-in Voice (Zero Setup)", zh: "浏览器内置语音（免安装）", ja: "ブラウザ標準音声（設定不要）"},
    "내 로컬 STT·TTS 서버": {en: "My Local STT / TTS Server", zh: "我的本地 STT / TTS 服务器", ja: "自分のローカル STT / TTS サーバー"},
    "로컬 받아쓰기(STT) 서버 주소": {en: "Local STT (Whisper) Server URL", zh: "本地语音转文字 (STT) 地址", ja: "ローカル音声認識 (STT) サーバー URL"},
    "로컬 목소리(TTS) 서버 주소": {en: "Local TTS Server URL", zh: "本地语音合成 (TTS) 地址", ja: "ローカル音声合成 (TTS) サーバー URL"},
    "TTS 모델": {en: "TTS Model", zh: "TTS 模型", ja: "TTS モデル"},
    "목소리 이름": {en: "Voice Name", zh: "音色名称", ja: "声の名前"},
    "저장했어요.": {en: "Saved.", zh: "已保存。", ja: "保存しました。"},
    "말로 대화 켜기": {en: "Start voice conversation", zh: "开启语音对话", ja: "音声会話を開始"},
    "⬇ 다운로드": {en: "⬇ Download", zh: "⬇ 下载", ja: "⬇ ダウンロード"},
    "음원": {en: "Audio", zh: "音频", ja: "オーディオ"},
    "영상": {en: "Video", zh: "视频", ja: "動画"},
    "압축": {en: "Archive", zh: "压缩包", ja: "アーカイブ"},
    "말로 대화 끄기": {en: "Stop voice conversation", zh: "关闭语音对话", ja: "音声会話を停止"},
    "말씀 듣는 중": {en: "Listening…", zh: "正在聆听…", ja: "聞いています…"},
    "말로 대화를 멈췄어요.": {en: "Stopped voice conversation.", zh: "已停止语音对话。", ja: "音声会話を停止しました。"},
    "마이크 권한을 허용해 주세요.": {en: "Please allow microphone access.", zh: "请允许麦克风权限。", ja: "マイクの使用を許可してください。"},
    "마이크 단추를 누르고 말씀하시거나 아래에 글로 써서 보내세요.": {en: "Click the mic button to speak, or type a message below.", zh: "点击麦克风按钮即可语音对话，或在下方输入文字。", ja: "マイクボタンを押して話すか、下にメッセージを入力してください。"},
    "온라인 · 대기": {en: "Online · Ready", zh: "在线 · 就绪", ja: "オンライン · 待機中"},
    "온라인 · 듣는 중": {en: "Online · Listening", zh: "在线 · 聆听中", ja: "オンライン · 聞いています"},
    "글 대화 · 소리 없음": {en: "Text Chat · Quiet", zh: "文字对话 · 静音", ja: "テキスト会話 · ミュート"},
    "고치기": {en: "Edit", zh: "编辑", ja: "編集"},
    "삭제 확인": {en: "Confirm Delete", zh: "删除确认", ja: "削除の確認"},
    "확인 기다림": {en: "Waiting for approval", zh: "等待确认", ja: "承認待ち"},
    "네, 진행해 주세요": {en: "Yes, proceed", zh: "是的，继续执行", ja: "はい、実行する"},
    "아니요": {en: "No", zh: "取消", ja: "いいえ"},
    "그만두기": {en: "Dismiss", zh: "关闭", ja: "閉じる"}
  };

  let curLang = "ko";
  try {
    const saved = localStorage.getItem("gureum_lang");
    if (PAN.언어 && SUPPORTED.includes(PAN.언어)) curLang = norm(PAN.언어);
    else if (saved && SUPPORTED.includes(saved)) curLang = norm(saved);
  } catch (_) {}

  function t(koText) {
    if (curLang === "ko") return koText;
    const hit = DICT[koText];
    return (hit && hit[curLang]) || koText;
  }

  let applying = false;
  function translateNode(root) {
    if (!root || applying) return;
    applying = true;
    try {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
      let node;
      while ((node = walker.nextNode())) {
        const p = node.parentElement;
        if (!p || p.tagName === "SCRIPT" || p.tagName === "STYLE" || p.tagName === "CODE" || p.closest("#msgs .bubble")) continue;
        const raw = node.nodeValue || "";
        const trimmed = raw.trim();
        if (!trimmed) continue;
        if (!node._koOrig) {
          if (DICT[trimmed]) node._koOrig = trimmed;
          else continue;
        }
        const wanted = t(node._koOrig);
        if (trimmed !== wanted) {
          const lead = raw.match(/^\s*/)[0], trail = raw.match(/\s*$/)[0];
          node.nodeValue = lead + wanted + trail;
        }
      }
      root.querySelectorAll("[placeholder], [title]").forEach((el) => {
        if (el.closest("#msgs .bubble")) return;
        ["placeholder", "title"].forEach((attr) => {
          const v = el.getAttribute(attr);
          if (!v) return;
          const k = "_ko_" + attr;
          if (!el[k]) {
            if (DICT[v]) el[k] = v;
            else return;
          }
          const w = t(el[k]);
          if (v !== w) el.setAttribute(attr, w);
        });
      });
      if (!FAR) document.title = t("구름");
      document.documentElement.lang = curLang;
      document.querySelectorAll("select[data-gureum-lang]").forEach((s) => { if (s.value !== curLang) s.value = curLang; });
    } finally {
      applying = false;
    }
  }

  async function setLang(next, syncServer) {
    const code = norm(next);
    curLang = code;
    try { localStorage.setItem("gureum_lang", code); } catch (_) {}
    translateNode(document.body);
    const note = document.getElementById("langNote");
    if (syncServer && !FAR) {
      try {
        const r = await fetch("/api/lang", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({언어: code})});
        if (r.ok && note) note.textContent = t("바꿨어요. 다음 말부터 이 언어로 답해요.");
      } catch (_) {}
    }
  }

  function makeSelect() {
    const sel = document.createElement("select");
    sel.setAttribute("data-gureum-lang", "1");
    sel.setAttribute("aria-label", "Language");
    SUPPORTED.forEach((k) => {
      const opt = document.createElement("option");
      opt.value = k; opt.textContent = NAMES[k];
      if (k === curLang) opt.selected = true;
      sel.appendChild(opt);
    });
    sel.addEventListener("change", () => setLang(sel.value, true));
    return sel;
  }

  function injectControls() {
    // 1) Settings panel top row (right before Theme row)
    const setPanel = document.getElementById("settings");
    if (setPanel && !document.getElementById("langSet")) {
      const firstSet = setPanel.querySelector(".set");
      const row = document.createElement("div");
      row.className = "set"; row.id = "langSet";
      const left = document.createElement("div");
      left.innerHTML = '언어<small id="langNote">화면 글자와 구름이 답하는 언어를 골라요 (한국어 · English · 中文 · 日本語).</small>';
      row.append(left, makeSelect());
      if (firstSet) setPanel.insertBefore(row, firstSet);
      else setPanel.appendChild(row);
    }
    // 2) First-run setup card top bar (if #gsetup is visible)
    const gs = document.getElementById("gsetup");
    if (gs && !gs.querySelector(".gs-langbar")) {
      const bar = document.createElement("div");
      bar.className = "gs-langbar";
      bar.style.cssText = "display:flex;justify-content:flex-end;align-items:center;gap:8px;margin-bottom:8px";
      const lbl = document.createElement("small");
      lbl.textContent = "🌐";
      bar.append(lbl, makeSelect());
      gs.prepend(bar);
    }
  }

  window.GureumI18n = {t, get: () => curLang, set: setLang, supported: SUPPORTED, names: NAMES};

  function boot() {
    injectControls();
    translateNode(document.body);
    let timer = null;
    new MutationObserver(() => {
      if (applying) return;
      clearTimeout(timer);
      timer = setTimeout(() => { injectControls(); translateNode(document.body); }, 30);
    }).observe(document.body, {childList: true, subtree: true});
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
