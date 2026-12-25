package kr.kimbiseo.phone

import java.util.Locale

/** 폰 앱 4개 국어(ko · en · zh · ja) 사전. 사용자가 고른 언어(Store.lang)가 없으면 기기 언어를 따른다. */
object I18n {
    val CODES = listOf("ko", "en", "zh", "ja")
    val LABELS = mapOf("ko" to "한국어", "en" to "English", "zh" to "中文", "ja" to "日本語")

    fun normalize(raw: String?, fallback: String = "en"): String {
        val s = (raw ?: "").trim().lowercase(Locale.ROOT).replace("_", "-")
        if (s.isEmpty() || s == "auto") return fallback
        val head = s.substringBefore("-")
        return if (head in CODES) head else fallback
    }

    fun resolve(saved: String?, locale: Locale = Locale.getDefault()): String {
        val picked = normalize(saved, "")
        if (picked.isNotEmpty()) return picked
        return normalize(locale.language, "en")
    }

    private val DICT: Map<String, Map<String, String>> = mapOf(
        "app" to mapOf("ko" to "구름", "en" to "Gureum", "zh" to "Gureum", "ja" to "Gureum"),
        "lang_btn" to mapOf("ko" to "언어: 한국어", "en" to "Language: English", "zh" to "语言: 中文", "ja" to "言語: 日本語"),
        "lang_title" to mapOf("ko" to "언어 선택", "en" to "Select Language", "zh" to "选择语言", "ja" to "言語を選択"),
        "my_phone" to mapOf("ko" to "내 폰", "en" to "My Phone", "zh" to "我的手机", "ja" to "自分のスマホ"),
        "phone_name_hint" to mapOf("ko" to "이 폰 이름", "en" to "This phone name", "zh" to "此手机名称", "ja" to "この端末の名前"),
        "pair_intro" to mapOf(
            "ko" to "내 PC 의 구름에 붙어서, 폰에서도 같은 대화를 이어 쓰는 앱이에요.",
            "en" to "Connect directly to Gureum running on your PC and continue the same conversation from your phone.",
            "zh" to "直接连接到您电脑上的 Gureum，在手机上无缝继续同一对话。",
            "ja" to "PC の Gureum に直接接続して、スマホから同じ会話を続けられるアプリです。"
        ),
        "pair_pc_req" to mapOf(
            "ko" to "이 폰만으로는 쓸 수 없어요. 구름이 켜진 PC(그래픽카드가 있는 PC, 또는 클라우드 AI 를 연결한 PC)가 있어야 해요.",
            "en" to "This app requires Gureum running on your PC (with a local GPU AI or your own cloud AI API key).",
            "zh" to "本应用需要配合电脑上的 Gureum 使用（本地显卡 AI 或您自己的云端 API 密钥）。",
            "ja" to "このアプリ単体では使えません。Gureum を起動した PC（ローカル AI またはクラウド API キー接続済み）が必要です。"
        ),
        "pair_steps_title" to mapOf("ko" to "붙이는 순서", "en" to "How to Pair", "zh" to "配对步骤", "ja" to "接続手順"),
        "pair_steps" to mapOf(
            "ko" to "1. PC 의 구름에서 설정 → 폰·다른 기기 연결 → [폰·다른 기기 연결 켜기] → [QR 띄우기]\n2. 아래 [QR 찍기]로 그 QR 찍기\n3. PC 화면에 뜬 카드에서 [붙이기] 누르기",
            "en" to "1. On your PC Gureum: Settings → Phone & Device Pairing → Enable → [Show QR Code]\n2. Tap [Scan QR Code] below\n3. Click [Pair] on the confirmation card shown on your PC",
            "zh" to "1. 在电脑端 Gureum：设置 → 手机与设备连接 → 开启 →「显示二维码」\n2. 点击下方「扫描二维码」\n3. 在电脑屏幕弹出的确认卡片中点击「配对连接」",
            "ja" to "1. PC の Gureum で 設定 → スマホ・端末接続 → 有効化 →「QR を表示」\n2. 下の「QR を読み取る」をタップ\n3. PC 画面の確認カードで「接続する」をクリック"
        ),
        "phone_name_note" to mapOf(
            "ko" to "이 폰 이름 — PC 의 기기 목록에 이렇게 보여요",
            "en" to "Phone name shown in your PC device list",
            "zh" to "此手机名称（将显示在电脑的设备列表中）",
            "ja" to "この端末の名前（PC の端末一覧に表示されます）"
        ),
        "scan_qr" to mapOf("ko" to "QR 찍기", "en" to "Scan QR Code", "zh" to "扫描二维码", "ja" to "QR を読み取る"),
        "paste_note" to mapOf(
            "ko" to "카메라를 못 쓰면: PC 의 [연결 글 복사]로 받은 글을 아래에 붙여 넣어도 돼요.",
            "en" to "No camera? Paste the pairing link copied from your PC below.",
            "zh" to "若无法使用相机，可将电脑端复制的配对链接粘贴到下方。",
            "ja" to "カメラが使えない場合は、PC からコピーした接続リンクを下に貼り付けてください。"
        ),
        "pair_by_link" to mapOf("ko" to "이 글로 붙이기", "en" to "Pair with Link", "zh" to "使用链接配对", "ja" to "リンクで接続"),
        "pair_footer" to mapOf(
            "ko" to "같은 와이파이에서는 바로 붙어요. 집 밖에서는 PC 와 폰에 내 테일스케일(Tailscale)을 깔고, PC 에서 '집 밖에서도 쓰기'를 켜야 해요.\n만든 곳의 서버를 거치지 않고 내 PC 와 바로 이어져요.",
            "en" to "Works directly on the same Wi-Fi. Outside home, install your own Tailscale on both PC & phone and enable remote access on PC.\nConnects directly to your PC with no third-party servers.",
            "zh" to "同一 Wi-Fi 下可直接连接；外出时请在电脑与手机安装您自己的 Tailscale 并在电脑端开启外部访问。\n全程直连您的电脑，不经过任何第三方中转服务器。",
            "ja" to "同じ Wi-Fi でそのまま接続できます。外出先からは PC とスマホに Tailscale を入れ、PC 側で外部アクセスを有効にしてください。\n中継サーバーなしであなたの PC と直接通信します。"
        ),
        "qr_prompt" to mapOf(
            "ko" to "PC 화면의 구름 QR 을 네모 안에 맞춰 주세요",
            "en" to "Align the Gureum QR code on your PC screen inside the frame",
            "zh" to "请将电脑屏幕上的 Gureum 二维码对准方框",
            "ja" to "PC 画面の Gureum QR コードを枠内に合わせてください"
        ),
        "cam_err" to mapOf(
            "ko" to "카메라를 열지 못했어요. 연결 글을 붙여 넣어 주세요.",
            "en" to "Could not open camera. Please paste the pairing link instead.",
            "zh" to "无法打开相机，请粘贴配对链接。",
            "ja" to "カメラを開けませんでした。接続リンクを貼り付けてください。"
        ),
        "ok" to mapOf("ko" to "확인", "en" to "OK", "zh" to "确定", "ja" to "OK"),
        "yes_pair" to mapOf("ko" to "붙이기", "en" to "Pair", "zh" to "配对连接", "ja" to "接続"),
        "no" to mapOf("ko" to "아니요", "en" to "No", "zh" to "否", "ja" to "いいえ"),
        "cancel" to mapOf("ko" to "그만", "en" to "Cancel", "zh" to "取消", "ja" to "キャンセル"),
        "close" to mapOf("ko" to "닫기", "en" to "Close", "zh" to "关闭", "ja" to "閉じる"),
        "bad_link" to mapOf(
            "ko" to "구름의 연결 글(QR)이 아니거나, 집 안 주소가 아니에요. PC 의 구름에서 QR 을 다시 띄워 주세요.",
            "en" to "Invalid Gureum pairing QR/link or not a local/Tailscale address. Please generate a new QR on your PC.",
            "zh" to "无效的 Gureum 配对二维码/链接，或非局域网/Tailscale 地址。请在电脑端重新生成二维码。",
            "ja" to "無効な Gureum 接続 QR／リンクです。PC の Gureum で QR を再表示してください。"
        ),
        "msg_fp" to mapOf(
            "ko" to "PC 의 인증서가 QR 로 받은 것과 달라서 잇지 않았어요. 화면도 열지 않았어요. PC 의 구름을 새로 깔았거나 옮겼다면, 연결을 지우고 QR 로 다시 붙여 주세요.",
            "en" to "PC certificate fingerprint mismatch — connection blocked for security. If you reinstalled Gureum on your PC, remove this connection and pair again.",
            "zh" to "电脑证书指纹与配对时不匹配，出于安全考虑已拦截连接。若您重装了电脑端 Gureum，请清除连接后重新扫码配对。",
            "ja" to "PC の証明書指紋が一致しないため接続を中止しました。PC 側を再インストールした場合は接続を削除して再ペアリングしてください。"
        ),
        "msg_off" to mapOf(
            "ko" to "PC 에 닿지 못했어요. PC 의 구름에서 '폰·다른 기기 연결'이 켜져 있는지, 폰이 같은 와이파이에 있는지 확인해 주세요.",
            "en" to "Cannot reach your PC. Check that Gureum pairing is enabled on PC and both devices share the same Wi-Fi (or Tailscale).",
            "zh" to "无法连接到电脑。请确认电脑端已开启“手机与设备连接”，且手机在同一 Wi-Fi（或 Tailscale）下。",
            "ja" to "PC に接続できませんでした。PC の Gureum で端末接続が有効か、同じ Wi-Fi（または Tailscale）か確認してください。"
        ),
        "pair_fail" to mapOf("ko" to "붙이지 못했어요.", "en" to "Pairing failed.", "zh" to "配对失败。", "ja" to "接続できませんでした。"),
        "pair_timeout" to mapOf(
            "ko" to "시간이 지났어요. PC 에서 QR 을 다시 띄워 주세요.",
            "en" to "Pairing timed out. Please show a new QR code on your PC.",
            "zh" to "配对已超时，请在电脑端重新显示二维码。",
            "ja" to "時間切れです。PC で QR を再表示してください。"
        ),
        "connecting" to mapOf("ko" to "'%s' 의 구름에 잇는 중…", "en" to "Connecting to '%s'…", "zh" to "正在连接「%s」…", "ja" to "「%s」に接続中…"),
        "down_title" to mapOf("ko" to "'%s' 에 닿지 못하고 있어요", "en" to "Cannot reach '%s'", "zh" to "无法连接到「%s」", "ja" to "「%s」に接続できません"),
        "down_msg" to mapOf(
            "ko" to "PC 와 그 구름이 켜져 있는지, 폰이 같은 와이파이(또는 같은 테일스케일)에 있는지 확인해 주세요.",
            "en" to "Make sure your PC and Gureum are running, and your phone is on the same Wi-Fi (or Tailscale).",
            "zh" to "请确认电脑与 Gureum 正在运行，且手机与电脑处于同一 Wi-Fi（或 Tailscale）。",
            "ja" to "PC と Gureum が起動しており、同じ Wi-Fi（または Tailscale）に接続されているか確認してください。"
        ),
        "retrying" to mapOf("ko" to "다시 이어 보는 중… 닿으면 저절로 이어져요.", "en" to "Reconnecting automatically…", "zh" to "正在自动重试连接…", "ja" to "自動再接続中…"),
        "retry_now" to mapOf("ko" to "지금 다시 해 보기", "en" to "Retry Now", "zh" to "立即重试", "ja" to "今すぐ再試行"),
        "app_settings" to mapOf("ko" to "폰 앱 설정", "en" to "Phone App Settings", "zh" to "手机应用设置", "ja" to "スマホアプリ設定"),
        "gone_title" to mapOf("ko" to "'%s' 에서 이 폰을 끊었어요", "en" to "Disconnected by '%s'", "zh" to "「%s」已断开此手机", "ja" to "「%s」から切断されました"),
        "gone_msg" to mapOf("ko" to "다시 쓰려면 PC 의 구름에서 QR 을 띄워 다시 붙여 주세요.", "en" to "To reconnect, display a new QR code in Gureum on your PC.", "zh" to "如需再次使用，请在电脑端显示二维码重新配对。", "ja" to "再度使うには PC の Gureum で QR を表示して再接続してください。"),
        "pair_again" to mapOf("ko" to "다시 붙이기", "en" to "Pair Again", "zh" to "重新配对", "ja" to "再接続する"),
        "locked_title" to mapOf("ko" to "구름이 잠겨 있어요", "en" to "Gureum is Locked", "zh" to "Gureum 已锁定", "ja" to "Gureum はロックされています"),
        "unlock_btn" to mapOf("ko" to "잠금 풀기", "en" to "Unlock", "zh" to "解锁", "ja" to "ロック解除"),
        "unlock_title" to mapOf("ko" to "구름 잠금 풀기", "en" to "Unlock Gureum", "zh" to "解锁 Gureum", "ja" to "Gureum のロックを解除"),
        "unlock_sub" to mapOf("ko" to "지문이나 폰의 화면 잠금으로 풀어요", "en" to "Use biometrics or device screen lock", "zh" to "使用指纹或设备锁屏解锁", "ja" to "生体認証または画面ロックで解除"),
        "news_on" to mapOf("ko" to "새 소식 알림 받기", "en" to "Enable News Alerts", "zh" to "开启新消息通知", "ja" to "お知らせ通知をオン"),
        "news_off" to mapOf("ko" to "새 소식 알림 끄기", "en" to "Disable News Alerts", "zh" to "关闭新消息通知", "ja" to "お知らせ通知をオフ"),
        "news_titles_on" to mapOf("ko" to "알림에 무슨 일인지 보이기", "en" to "Show Short Event Title in Alert", "zh" to "在通知中显示简短标题", "ja" to "通知に短い件名を表示"),
        "news_titles_off" to mapOf("ko" to "알림에 무슨 일인지 보이지 않기", "en" to "Hide Event Title in Alert", "zh" to "隐藏通知中的事件标题", "ja" to "通知の件名を隠す"),
        "news_note" to mapOf(
            "ko" to "· 폰이 15분쯤마다 내 PC 에 물어보는 방식이라 15분 이상 늦을 수 있어요.\n· PC 가 꺼져 있거나 같은 와이파이/테일스케일이 아니면 오지 않아요.\n· 알림에는 민감한 내용을 넣지 않아요.",
            "en" to "· Polls your PC about every 15 minutes (may be delayed while idle).\n· Only works when your PC is on and reachable on Wi-Fi/Tailscale.\n· Alerts never include private message contents.",
            "zh" to "· 手机约每 15 分钟向您的电脑查询一次（休眠时可能延迟）。\n· 仅当电脑开机且在同一 Wi-Fi/Tailscale 时有效。\n· 通知中不包含隐私正文内容。",
            "ja" to "・約 15 分ごとに PC へ確認する方式のため遅延する場合があります。\n・PC が起動し同じ Wi-Fi／Tailscale にあるときのみ届きます。\n・通知に詳しい本文は含みません。"
        ),
        "lock_on" to mapOf("ko" to "앱 잠금 켜기(지문·폰 화면 잠금)", "en" to "Enable App Lock (Biometrics/PIN)", "zh" to "开启应用锁（指纹/锁屏）", "ja" to "アプリロックをオン（生体認証/PIN）"),
        "lock_off" to mapOf("ko" to "앱 잠금 끄기", "en" to "Disable App Lock", "zh" to "关闭应用锁", "ja" to "アプリロックをオフ"),
        "reload" to mapOf("ko" to "화면 새로 읽기", "en" to "Reload Screen", "zh" to "重新加载页面", "ja" to "画面を再読み込み"),
        "forget_btn" to mapOf("ko" to "연결 지우기", "en" to "Remove Connection", "zh" to "清除连接", "ja" to "接続を削除"),
        "forget_title" to mapOf("ko" to "연결을 지울까요?", "en" to "Remove this connection?", "zh" to "确定清除连接？", "ja" to "接続を削除しますか？"),
        "forget_msg" to mapOf(
            "ko" to "이 폰에 저장한 연결을 지워요. PC 의 구름 설정 → 기기 목록에서도 이 폰을 [끊기] 해 주세요.",
            "en" to "Clears saved pairing data on this phone. Please also disconnect this phone in PC Gureum Settings.",
            "zh" to "将清除本机保存的配对信息，也请在电脑端设备列表中点击断开。",
            "ja" to "この端末の接続情報を削除します。PC の Gureum 設定からも切断してください。"
        ),
        "forget_ok" to mapOf("ko" to "지우기", "en" to "Remove", "zh" to "清除", "ja" to "削除"),
        "news_ch" to mapOf("ko" to "새 소식", "en" to "Updates", "zh" to "新消息", "ja" to "お知らせ"),
        "news_plain" to mapOf("ko" to "구름에 새 소식이 있어요", "en" to "You have new updates in Gureum", "zh" to "Gureum 有新消息", "ja" to "Gureum に新しいお知らせがあります")
    )

    fun t(lang: String, key: String, vararg args: Any): String {
        val code = normalize(lang, "en")
        val row = DICT[key] ?: return key
        val raw = row[code] ?: row["en"] ?: row["ko"] ?: key
        return if (args.isEmpty()) raw else try { String.format(Locale.ROOT, raw, *args) } catch (_: Exception) { raw }
    }
}
