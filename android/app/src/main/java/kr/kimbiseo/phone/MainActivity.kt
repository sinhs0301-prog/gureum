package kr.kimbiseo.phone

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.KeyguardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.net.Uri
import android.net.http.SslCertificate
import android.net.http.SslError
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowInsets
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.google.zxing.integration.android.IntentIntegrator
import org.json.JSONObject
import java.util.concurrent.Executors

/** 구름 폰 앱 — 화면 하나. 붙기 전에는 QR 로 짝짓고, 붙은 뒤에는 대표 PC 의 구름 화면을 그대로 보여 준다(지문이 같은 그 PC 주소만). */
class MainActivity : Activity() {
    private lateinit var store: Store
    private lateinit var root: FrameLayout
    private val io = Executors.newCachedThreadPool()
    private val ui = Handler(Looper.getMainLooper())
    private var web: WebView? = null
    private var pane: View? = null                 // 웹 화면 위에 덮는 앱 자체 화면(짝짓기·기다림·못 닿음·잠금)
    private var nameBox: EditText? = null
    @Volatile private var host = ""                // 지금 붙어 있는 대표 PC 주소
    @Volatile private var gen = 0                  // 짝짓기·잇기를 그만두면 올린다(늦게 온 답을 버림)
    @Volatile private var busy = false
    private var down = false                       // 대표 PC 에 못 닿아 다시 이어 보는 중
    private var loaded = false                     // 웹 화면이 한 번이라도 다 뜸
    private var mainError = false
    private var unlocked = false
    private var asking = false
    private var visible = false
    private var leftAt = 0L
    private var pendingMic: PermissionRequest? = null
    private var fileCb: ValueCallback<Array<Uri>>? = null
    private var afterUnlock: (() -> Unit)? = null

    // ---------------------------------------------------------------- 시작·끝
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        store = Store(this)
        root = FrameLayout(this).apply { setBackgroundColor(BG) }
        root.setOnApplyWindowInsetsListener { v, ins ->
            if (Build.VERSION.SDK_INT >= 30) {
                val i = ins.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
                v.setPadding(i.left, i.top, i.right, i.bottom)
            } else @Suppress("DEPRECATION") v.setPadding(ins.systemWindowInsetLeft, ins.systemWindowInsetTop, ins.systemWindowInsetRight, ins.systemWindowInsetBottom)
            ins
        }
        setContentView(root)
        if (Build.VERSION.SDK_INT >= 30) {
            val light = android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
            window.insetsController?.setSystemBarsAppearance(light, light)
        } else @Suppress("DEPRECATION") { window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR }
        secureFlag()
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(0) { back() }
        if (BuildConfig.DEBUG) WebView.setWebContentsDebuggingEnabled(true)
        ui.postDelayed(tick, 4000)
        start()
        handleLink(intent)
    }

    override fun onNewIntent(i: Intent) { super.onNewIntent(i); handleLink(i) }

    override fun onStart() {
        super.onStart()
        visible = true
        News.visible = true; News.clear(this); News.sync(this)
        if (store.pc() != null && store.lock && (!unlocked || SystemClock.elapsedRealtime() - leftAt > LOCK_AFTER_MS)) { unlocked = false; showLock() }
    }

    override fun onStop() { super.onStop(); visible = false; leftAt = SystemClock.elapsedRealtime(); News.left(this) }

    override fun onDestroy() {
        ui.removeCallbacksAndMessages(null); gen++
        web?.let { root.removeView(it); it.destroy() }; web = null
        io.shutdownNow()
        super.onDestroy()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() = back()

    private fun back() { val w = web; if (pane == null && w != null && w.canGoBack()) w.goBack() else moveTaskToBack(true) }

    private fun start() {
        if (store.pc() == null) return showPair()
        if (store.lock && !unlocked) return showLock()
        connect(false)
    }

    private fun secureFlag() {
        if (store.lock) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
    }

    // ---------------------------------------------------------------- 화면 조각
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun label(s: String, size: Float = 16f, bold: Boolean = false, color: Int = INK) = TextView(this).apply {
        text = s; textSize = size; setTextColor(color); setLineSpacing(0f, 1.3f)
        if (bold) setTypeface(typeface, Typeface.BOLD)
    }

    private fun box(color: Int, r: Int = 14, line: Int = 0) = GradientDrawable().apply { setColor(color); cornerRadius = dp(r).toFloat(); if (line != 0) setStroke(dp(1), line) }

    private fun button(s: String, primary: Boolean, on: () -> Unit) = Button(this).apply {
        text = s; textSize = 16f; isAllCaps = false; stateListAnimator = null
        setTextColor(if (primary) Color.WHITE else INK); background = if (primary) box(MAIN) else box(Color.WHITE, 14, LINE)
        minHeight = dp(50); setPadding(dp(16), dp(8), dp(16), dp(8)); setOnClickListener { on() }
    }

    private fun input(hint: String, value: String = "") = EditText(this).apply {
        this.hint = hint; setText(value); textSize = 16f; setTextColor(INK); setHintTextColor(SUB)
        background = box(Color.WHITE, 12, LINE); setPadding(dp(12), dp(10), dp(12), dp(10))
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS; maxLines = 1
    }

    private fun column(vararg views: View?): View {
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(22), dp(26), dp(22), dp(26)) }
        for (v in views) if (v != null) col.addView(v, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = dp(12) })
        return ScrollView(this).apply { setBackgroundColor(BG); isFillViewport = true; isClickable = true; addView(col, MATCH_PARENT, WRAP_CONTENT) }
    }

    private fun setPane(v: View?) {
        pane?.let { root.removeView(it) }
        pane = v; nameBox = null
        if (v != null) root.addView(v, MATCH_PARENT, MATCH_PARENT)
        web?.visibility = if (v == null) View.VISIBLE else View.INVISIBLE
    }

    private fun logo() = FrameLayout(this).apply {
        addView(ImageView(this@MainActivity).apply { setImageResource(R.drawable.ic_launcher_foreground); background = box(0xFFE6E3FA.toInt(), 28) },
            FrameLayout.LayoutParams(dp(96), dp(96), Gravity.CENTER_HORIZONTAL))
    }

    private fun note(s: String, warn: Boolean = false) = label(s, 14.5f, false, if (warn) 0xFF7A4B00.toInt() else SUB).apply {
        if (warn) { background = box(0xFFFFF3D6.toInt(), 12); setPadding(dp(12), dp(10), dp(12), dp(10)) }
    }

    private fun lang() = I18n.resolve(store.lang)
    private fun tr(key: String, vararg args: Any) = I18n.t(lang(), key, *args)

    private fun pickLang(onPicked: () -> Unit) {
        val codes = I18n.CODES
        val items = codes.map { I18n.LABELS[it] ?: it }.toTypedArray()
        val cur = codes.indexOf(lang()).coerceAtLeast(0)
        AlertDialog.Builder(this).setTitle(tr("lang_title")).setSingleChoiceItems(items, cur) { dlg, which ->
            val chosen = codes[which]
            store.lang = chosen
            dlg.dismiss()
            web?.evaluateJavascript("try{if(window.GureumI18n)window.GureumI18n.set('$chosen',false);}catch(e){}", null)
            onPicked()
        }.setNegativeButton(tr("close"), null).show()
    }

    // ---------------------------------------------------------------- 짝짓기
    private fun showPair(msg: String = "") {
        down = false; host = ""
        val name = input(tr("phone_name_hint"), store.myName.ifEmpty { Link.cleanName(Build.MODEL ?: "", tr("my_phone")) })
        val paste = input("gureum://pair?…")
        setPane(column(
            logo(),
            label(tr("app"), 26f, true).apply { gravity = Gravity.CENTER_HORIZONTAL },
            button("🌐 " + tr("lang_btn"), false) { pickLang { showPair(msg) } },
            label(tr("pair_intro")),
            note(tr("pair_pc_req"), true),
            if (msg.isNotEmpty()) label(msg, 15f, true, BAD) else null,
            label(tr("pair_steps_title"), 17f, true),
            label(tr("pair_steps"), 15f),
            note(tr("phone_name_note")),
            name,
            button(tr("scan_qr"), true) { store.myName = Link.cleanName(name.text.toString(), tr("my_phone")); scan() },
            note(tr("paste_note")),
            paste,
            button(tr("pair_by_link"), false) {
                store.myName = Link.cleanName(name.text.toString(), tr("my_phone"))
                val l = Link.parse(paste.text.toString())
                if (l == null) showPair(tr("bad_link")) else pair(l)
            },
            note(tr("pair_footer") + " · v${BuildConfig.VERSION_NAME}")))
        nameBox = name
    }

    private fun scan() {
        try {
            IntentIntegrator(this).setDesiredBarcodeFormats(IntentIntegrator.QR_CODE).setPrompt(tr("qr_prompt"))
                .setBeepEnabled(false).setOrientationLocked(false).initiateScan()
        } catch (_: Exception) { showPair(tr("cam_err")) }
    }

    private fun handleLink(i: Intent?) {
        val t = i?.data?.toString() ?: return
        i.data = null
        if (!t.startsWith("gureum://pair")) return
        val l = Link.parse(t)
        val pc = store.pc()
        when {
            l == null -> AlertDialog.Builder(this).setMessage(BAD_LINK).setPositiveButton("확인", null).show()
            pc != null -> AlertDialog.Builder(this).setMessage("이미 '${pc.name}' 에 붙어 있어요. 다른 PC 에 붙이려면 폰 앱 설정에서 먼저 연결을 지워 주세요.").setPositiveButton("확인", null).show()
            else -> AlertDialog.Builder(this).setTitle("'${l.pc}' 에 붙일까요?")
                .setMessage("지금 내 PC 화면에 떠 있는 구름 QR 을 찍은 것이 맞을 때만 눌러 주세요. 모르는 곳에서 받은 링크라면 [아니요]를 눌러 주세요.")
                .setPositiveButton("붙이기") { _, _ -> pair(l) }.setNegativeButton("아니요", null).show()
        }
    }

    private fun pair(link: PairLink) {
        nameBox?.let { store.myName = Link.cleanName(it.text.toString(), "내 폰") }      // 폰 기본 카메라로 찍어 들어온 때도 적어 둔 이름을 쓴다
        val name = store.myName.ifEmpty { Link.cleanName(Build.MODEL ?: "", "내 폰") }
        val g = ++gen
        setPane(column(logo(), label("'${link.pc}' 화면에 뜬 카드에서\n[붙이기]를 눌러 주세요", 20f, true).apply { gravity = Gravity.CENTER_HORIZONTAL },
            note("PC 화면에 '$name' 이(가) 보이면 맞아요. 10분 안에 눌러 주세요."), button("그만", false) { gen++; showPair() }))
        io.execute {
            val gate = Gate(link.fp, link.port)
            var wait = ""; var h0 = ""; var err = ""
            for (h in link.hosts) {
                val r = gate.call(h, "POST", "/gate/pair", JSONObject().put("code", link.code).put("name", name).put("kind", "폰"))
                if (r.code == 200 && r.json?.optBoolean("ok") == true) { wait = r.json.optString("대기"); h0 = h; break }
                if (r.why == "지문다름") { err = MSG_FP; break }
                if (r.code != 0) { err = r.json?.optString("오류").orEmpty().ifEmpty { "붙이지 못했어요." }; break }   // PC 가 답했으면 다른 주소로 또 묻지 않는다
                err = MSG_OFF
            }
            if (wait.isEmpty()) return@execute post(g) { showPair(err) }
            val end = SystemClock.elapsedRealtime() + 11 * 60_000
            while (g == gen && SystemClock.elapsedRealtime() < end) {
                val r = gate.call(h0, "POST", "/gate/pair/wait", JSONObject().put("대기", wait), readMs = 40_000)
                val j = r.json
                if (r.why == "지문다름") return@execute post(g) { showPair(MSG_FP) }
                if (r.code != 200 || j == null) { try { Thread.sleep(1500) } catch (_: InterruptedException) { return@execute }; continue }
                when (j.optString("상태")) {
                    "기다림" -> continue
                    "붙음" -> {
                        val learned = hostsOf(j)
                        val pc = Pc(Link.cleanName(j.optString("PC"), link.pc), (link.hosts + learned).distinct().take(6), link.port, link.fp, j.optString("기기"))
                        val ok = pc.device.isNotEmpty() && j.optString("열쇠").length >= 20 && store.save(pc, j.optString("열쇠"))
                        return@execute post(g) {
                            if (!ok) showPair("이 폰의 안전한 저장소에 열쇠를 넣지 못해서 붙이지 않았어요. PC 의 기기 목록에서 방금 붙인 기기를 끊어 주세요.")
                            else { unlocked = true; host = h0; connect(false); askNews() }
                        }
                    }
                    else -> return@execute post(g) { showPair(j.optString("오류").ifEmpty { "붙이지 못했어요." }) }
                }
            }
            post(g) { showPair("시간이 지났어요. PC 에서 QR 을 다시 띄워 주세요.") }
        }
    }

    private fun post(g: Int, f: () -> Unit) { ui.post { if (g == gen && !isFinishing && !isDestroyed) f() } }

    private fun hostsOf(j: JSONObject?): List<String> {
        val a = j?.optJSONArray("주소들") ?: return emptyList()
        return (0 until a.length()).map { a.optString(it) }.filter { Link.homeAddr(it) }.take(6)
    }

    // ---------------------------------------------------------------- 잇기·지켜보기
    private class Found(val kind: String, val host: String = "")

    /** 아는 주소를 차례로 두드려 본다 → ok(주소) | 끊김 | 지문다름 | 꺼짐 */
    private fun probe(pc: Pc, token: String): Found {
        val gate = Gate(pc.fp, pc.port)
        var bad = false
        for (h in (listOf(host) + pc.hosts).filter { it.isNotEmpty() }.distinct()) {
            val r = gate.call(h, "GET", "/gate/hello", device = pc.device, token = token)
            if (r.code == 200 && r.json?.optBoolean("ok") == true) {
                News.heard(r.json.optLong("때"))
                val learned = hostsOf(r.json)
                if (learned.isNotEmpty()) store.hosts(learned)          // PC 주소가 바뀌었으면 새 주소를 배운다(집 안·테일스케일 주소만)
                return Found("ok", h)
            }
            if (r.code == 401) return Found("끊김")
            if (r.why == "지문다름") bad = true
        }
        return Found(if (bad) "지문다름" else "꺼짐")
    }

    private fun connect(silent: Boolean) {
        val pc = store.pc() ?: return showPair()
        val token = store.token()
        if (token == null) { forget(); return showPair("저장해 둔 연결을 열지 못했어요. 다시 붙여 주세요.") }
        if (busy) return
        if (!silent) setPane(column(logo(), label(tr("connecting", pc.name), 19f, true).apply { gravity = Gravity.CENTER_HORIZONTAL }))
        busy = true
        val g = gen
        io.execute {
            val f = try { probe(pc, token) } finally { busy = false }
            post(g) {
                when (f.kind) {
                    "ok" -> openWeb(pc, token, f.host)
                    "끊김" -> showGone(pc)
                    else -> showDown(pc, f.kind)
                }
            }
        }
    }

    private fun showDown(pc: Pc, why: String) {
        if (why == "지문다름") web?.loadUrl("about:blank")
        if (down && pane != null && pane?.tag == why) return
        down = true
        setPane(column(logo(),
            label(tr("down_title", pc.name), 20f, true).apply { gravity = Gravity.CENTER_HORIZONTAL },
            if (why == "지문다름") note(tr("msg_fp"), true) else label(tr("down_msg")),
            note(tr("retrying")),
            button(tr("retry_now"), true) { connect(true) },
            button(tr("app_settings"), false) { settings() }).apply { tag = why })
    }

    private fun showGone(pc: Pc) {
        down = false; host = ""; web?.loadUrl("about:blank")
        setPane(column(logo(), label(tr("gone_title", pc.name), 20f, true).apply { gravity = Gravity.CENTER_HORIZONTAL },
            label(tr("gone_msg")), button(tr("pair_again"), true) { forget(); showPair() }))
    }

    private val tick = object : Runnable {
        override fun run() {
            watch()
            ui.postDelayed(this, if (down) 4000L else 10_000L)
        }
    }

    /** 화면에 떠 있는 동안: 대표 PC 가 그대로 있는지 본다(주소가 바뀌었으면 옮겨 감 · PC 에서 끊었으면 알림 · 인증서가 달라졌으면 화면을 닫음).
     *  뒤에 있을 때는 보지 않는다 — 안드로이드 15부터는 화면에 없는 앱의 통신을 폰이 막는다. */
    private fun watch() {
        val pc = store.pc() ?: return
        if (!visible) return
        if (down) { if (!store.lock || unlocked) connect(true); return }
        val h = host
        if (h.isEmpty() || busy || !loaded) return
        val token = store.token() ?: return
        busy = true
        val g = gen
        io.execute {
            try {
                val gate = Gate(pc.fp, pc.port)
                val r = gate.call(h, "GET", "/gate/hello", device = pc.device, token = token)
                if (r.code == 200) { News.heard(r.json?.optLong("때") ?: 0L); return@execute }
                if (r.code == 401) return@execute post(g) { showGone(pc) }
                val f = probe(pc, token)
                post(g) {
                    when (f.kind) {
                        "ok" -> if (f.host != host) openWeb(pc, token, f.host)
                        "끊김" -> showGone(pc)
                        "지문다름" -> showDown(pc, "지문다름")
                    }                                   // 그냥 못 닿을 때는 웹 화면이 스스로 알리고, 다시 닿으면 스스로 이어 간다
                }
            } finally { busy = false }
        }
    }

    // ---------------------------------------------------------------- 웹 화면(대표 PC 의 구름)
    private fun isGate(u: Uri?): Boolean {
        val pc = store.pc() ?: return false
        return u != null && u.scheme == "https" && host.isNotEmpty() && u.host == host && u.port == pc.port
    }

    private fun certDer(c: SslCertificate?): ByteArray? = try {
        if (c == null) null else if (Build.VERSION.SDK_INT >= 29) c.x509Certificate?.encoded else SslCertificate.saveState(c)?.getByteArray("x509-certificate")
    } catch (_: Exception) { null }

    private fun openWeb(pc: Pc, token: String, h: String) {
        down = false; host = h; loaded = false; mainError = false
        val w = web ?: makeWeb()
        val cm = CookieManager.getInstance()
        cm.setAcceptCookie(true); cm.setAcceptThirdPartyCookies(w, false)
        cm.setCookie("https://$h:${pc.port}", "gureum_dev=${pc.device}.$token; Path=/; Secure; HttpOnly")
        w.loadUrl("https://$h:${pc.port}/")
    }

    private fun makeWeb(): WebView {
        val w = WebView(this)
        w.settings.apply {
            javaScriptEnabled = true; domStorageEnabled = true; mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false; allowContentAccess = false; setGeolocationEnabled(false); setSupportMultipleWindows(false)
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW; textZoom = 100
            userAgentString = userAgentString + " GureumPhone/" + BuildConfig.VERSION_NAME
        }
        w.setBackgroundColor(BG)
        w.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest): Boolean {
                val u = req.url
                if (u.scheme == "gureum") { if (u.host == "app" && req.isForMainFrame) settings(); return true }
                if (isGate(u)) return false
                if (req.isForMainFrame && req.hasGesture() && (u.scheme == "https" || u.scheme == "http"))
                    try { startActivity(Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE)) } catch (_: Exception) {}   // 바깥 링크는 폰 브라우저로
                return true                                                                                                         // 이 화면에는 대표 PC 주소만 뜬다
            }

            override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
                val pc = store.pc()
                val u = try { Uri.parse(error.url) } catch (_: Exception) { null }
                val der = certDer(error.certificate)
                if (pc != null && isGate(u) && der != null && Link.fingerprint(der) == pc.fp) handler.proceed()      // QR 로 받은 지문과 같은 인증서일 때만
                else { handler.cancel(); if (pc != null && isGate(u)) showDown(pc, "지문다름") }
            }

            override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) { mainError = false }

            override fun onReceivedError(view: WebView, req: WebResourceRequest, err: WebResourceError) {
                val pc = store.pc()
                if (req.isForMainFrame && pc != null && isGate(req.url)) { mainError = true; if (!(down && pane?.tag == "지문다름")) showDown(pc, "꺼짐") }
            }

            override fun onPageFinished(view: WebView, url: String?) {
                if (mainError || !isGate(try { Uri.parse(url) } catch (_: Exception) { null })) return
                loaded = true
                val chosen = store.lang
                if (chosen.isNotEmpty()) view.evaluateJavascript("try{if(window.GureumI18n)window.GureumI18n.set('$chosen',false);}catch(e){}", null)
                if (!store.lock || unlocked) setPane(null)
            }
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(req: PermissionRequest) {
                runOnUiThread {
                    if (!isGate(req.origin) || !req.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) return@runOnUiThread req.deny()   // 마이크만, 대표 PC 화면에만
                    if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) req.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                    else { pendingMic?.deny(); pendingMic = req; requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), REQ_MIC) }
                }
            }

            override fun onPermissionRequestCanceled(req: PermissionRequest) { if (pendingMic === req) pendingMic = null }

            override fun onShowFileChooser(view: WebView, cb: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
                fileCb?.onReceiveValue(null); fileCb = cb
                return try { startActivityForResult(p.createIntent(), REQ_FILE); true } catch (_: Exception) { fileCb = null; false }
            }
        }
        w.visibility = View.INVISIBLE
        root.addView(w, 0, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        web = w
        return w
    }

    override fun onRequestPermissionsResult(code: Int, perms: Array<out String>, res: IntArray) {
        super.onRequestPermissionsResult(code, perms, res)
        if (code == REQ_NOTI) {
            val ok = res.firstOrNull() == PackageManager.PERMISSION_GRANTED
            store.news = ok; News.sync(this)
            if (!ok) AlertDialog.Builder(this).setMessage("폰에서 구름의 알림을 허락하지 않아서 켜지 않았어요. 나중에 폰 앱 설정에서 다시 켤 수 있어요.").setPositiveButton("확인", null).show()
            return
        }
        if (code != REQ_MIC) return
        val req = pendingMic ?: return
        pendingMic = null
        if (res.firstOrNull() == PackageManager.PERMISSION_GRANTED) req.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) else req.deny()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(req: Int, res: Int, data: Intent?) {
        when (req) {
            REQ_FILE -> { fileCb?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(res, data)); fileCb = null }
            REQ_LOCK -> { asking = false; if (res == RESULT_OK) afterUnlock?.invoke(); afterUnlock = null }
            else -> {
                val r = IntentIntegrator.parseActivityResult(req, res, data)
                if (r == null) { @Suppress("DEPRECATION") super.onActivityResult(req, res, data); return }
                val t = r.contents ?: return
                if (store.pc() != null) return
                val l = Link.parse(t)
                if (l == null) showPair(BAD_LINK) else pair(l)
            }
        }
    }

    // ---------------------------------------------------------------- 앱 잠금·설정
    private fun showLock() {
        if (pane?.tag == "lock") return
        setPane(column(logo(), label(tr("locked_title"), 20f, true).apply { gravity = Gravity.CENTER_HORIZONTAL },
            button(tr("unlock_btn"), true) { askUnlock { unlocked = true; if (loaded && host.isNotEmpty()) setPane(null) else connect(false) } }).apply { tag = "lock" })
        pane?.post { if (pane?.tag == "lock" && visible) askUnlock { unlocked = true; if (loaded && host.isNotEmpty()) setPane(null) else connect(false) } }
    }

    /** 지문이나 폰의 화면 잠금(PIN·무늬·비밀번호)으로 본인 확인 */
    private fun askUnlock(ok: () -> Unit) {
        if (asking) return
        val km = getSystemService(KeyguardManager::class.java)
        if (!km.isDeviceSecure) { store.lock = false; secureFlag(); ok(); return }      // 폰의 화면 잠금을 없앴으면 앱 잠금도 걸 수 없다
        asking = true
        if (Build.VERSION.SDK_INT >= 30) {
            BiometricPrompt.Builder(this).setTitle("구름 잠금 풀기").setSubtitle("지문이나 폰의 화면 잠금으로 풀어요")
                .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_WEAK or BiometricManager.Authenticators.DEVICE_CREDENTIAL).build()
                .authenticate(CancellationSignal(), mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
                    override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult?) { asking = false; ok() }
                    override fun onAuthenticationError(code: Int, msg: CharSequence?) { asking = false }
                })
        } else {
            afterUnlock = ok
            @Suppress("DEPRECATION")
            val i = km.createConfirmDeviceCredentialIntent("구름 잠금 풀기", null)
            if (i == null) { asking = false; afterUnlock = null; ok() } else @Suppress("DEPRECATION") startActivityForResult(i, REQ_LOCK)
        }
    }

    private fun settings() {
        val pc = store.pc()
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(8), dp(20), dp(4)) }
        fun add(v: View) = col.addView(v, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        val d = AlertDialog.Builder(this).setTitle(tr("app_settings")).setView(ScrollView(this).apply { addView(col) }).setNegativeButton(tr("close"), null).create()
        add(label((if (pc != null) "PC: ${pc.name}\n" else "") + "${tr("phone_name_hint")}: ${store.myName.ifEmpty { "-" }}\nv${BuildConfig.VERSION_NAME}", 15f))
        add(button("🌐 " + tr("lang_btn"), false) { d.dismiss(); pickLang { if (pane != null && store.pc() == null) showPair() else settings() } })
        if (pc != null) {
            val on = store.news && News.allowed(this)
            add(button(if (on) tr("news_off") else tr("news_on"), false) { d.dismiss(); if (on) { store.news = false; News.sync(this); News.clear(this) } else newsOn() })
            add(note(tr("news_note")))
            if (on) add(button(if (store.newsTitles) tr("news_titles_off") else tr("news_titles_on"), false) {
                d.dismiss(); store.newsTitles = !store.newsTitles
                if (store.newsTitles) AlertDialog.Builder(this).setMessage("이제 알림에 '확인을 기다려요 · 메일 보내기'처럼 무슨 일인지 한 줄이 보여요(내용은 넣지 않아요). 폰의 잠금 화면 설정에 따라 잠긴 화면에도 보일 수 있어요.").setPositiveButton(tr("ok"), null).show()
            })
        }
        add(button(if (store.lock) tr("lock_off") else tr("lock_on"), false) {
            d.dismiss()
            val km = getSystemService(KeyguardManager::class.java)
            if (!store.lock && !km.isDeviceSecure) AlertDialog.Builder(this).setMessage("폰에 화면 잠금(PIN·무늬·지문)이 없어서 앱 잠금을 켤 수 없어요. 폰 설정에서 먼저 화면 잠금을 만들어 주세요.").setPositiveButton(tr("ok"), null).show()
            else askUnlock {                                                  // 켤 때도 끌 때도 본인 확인
                store.lock = !store.lock; unlocked = true; secureFlag()
                AlertDialog.Builder(this).setMessage(if (store.lock) "앱 잠금을 켰어요. 앱을 열 때와 1분 넘게 다른 곳에 다녀온 뒤에 물어봐요." else "앱 잠금을 껐어요.").setPositiveButton(tr("ok"), null).show()
            }
        })
        if (pc != null) {
            add(button(tr("reload"), false) { d.dismiss(); if (!store.lock || unlocked) connect(false) })
            add(button(tr("forget_btn"), false) {
                d.dismiss()
                AlertDialog.Builder(this).setTitle(tr("forget_title")).setMessage(tr("forget_msg"))
                    .setPositiveButton(tr("forget_ok")) { _, _ -> forget(); showPair() }.setNegativeButton(tr("cancel"), null).show()
            })
        }
        d.show()
    }

    /** 처음 붙였을 때 한 번 묻는다 */
    private fun askNews() {
        if (store.askedNews) return
        store.askedNews = true
        AlertDialog.Builder(this).setTitle("새 소식 알림 받기").setMessage("구름 앱을 닫아 두어도, 시킨 일의 답이 왔거나 구름이 확인을 기다릴 때 알려 드려요.\n\n" + NEWS_NOTE)
            .setPositiveButton("받기") { _, _ -> newsOn() }.setNegativeButton("안 받기", null).show()
    }

    private fun newsOn() {
        if (News.allowed(this)) { store.news = true; News.sync(this) }
        else if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTI)
    }

    private fun forget() {
        gen++; host = ""; down = false; loaded = false
        store.forget(); store.lock = false; secureFlag()
        News.sync(this); News.clear(this)
        CookieManager.getInstance().apply { removeAllCookies(null); flush() }
        WebStorage.getInstance().deleteAllData()
        web?.apply { loadUrl("about:blank"); clearHistory(); clearCache(true) }
    }

    private companion object {
        const val REQ_MIC = 71; const val REQ_FILE = 72; const val REQ_LOCK = 73; const val REQ_NOTI = 74
        const val NEWS_NOTE = "· 폰이 15분쯤마다 내 PC 에 물어보는 방식이라 15분 이상 늦을 수 있어요. 폰이 쉬는 동안에는 더 늦어요.\n· PC 가 꺼져 있거나, 폰이 같은 와이파이(또는 같은 테일스케일)에 없으면 오지 않아요.\n· 알림에는 내용을 넣지 않아요('구름에 새 소식이 있어요')."
        const val LOCK_AFTER_MS = 60_000L
        val BG = 0xFFF5F6FA.toInt(); val INK = 0xFF1D2030.toInt(); val SUB = 0xFF5C6275.toInt(); val MAIN = 0xFF5B5BD6.toInt(); val LINE = 0xFFD9DCE8.toInt(); val BAD = 0xFFC0392B.toInt()
        const val BAD_LINK = "구름의 연결 글(QR)이 아니거나, 집 안 주소가 아니에요. PC 의 구름에서 QR 을 다시 띄워 주세요."
        const val MSG_FP = "PC 의 인증서가 QR 로 받은 것과 달라서 잇지 않았어요. 화면도 열지 않았어요. PC 의 구름을 새로 깔았거나 옮겼다면, 연결을 지우고 QR 로 다시 붙여 주세요."
        const val MSG_OFF = "PC 에 닿지 못했어요. PC 의 구름에서 '폰·다른 기기 연결'이 켜져 있는지, 폰이 같은 와이파이에 있는지 확인해 주세요."
    }
}
