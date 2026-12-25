package kr.kimbiseo.phone

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.SystemClock
import android.util.Log

/** 폰이 정해 주는 때에 깨어나 대표 PC 에 새 소식이 있는지 묻는 일. 폰이 15분에 한 번쯤 부르고, 폰이 쉬는 동안에는 더 늦게 부른다. */
class NewsJob : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        Thread {
            try { News.check(applicationContext) } catch (_: Exception) {}
            jobFinished(p, false)
        }.start()
        return true
    }

    override fun onStopJob(p: JobParameters) = false
}

/** 새 소식 알림 — 우리 서버를 거치지 않는다. 폰이 내 PC 의 문에 '내가 본 뒤로 새 소식이 몇 건인가'만 묻고(인증서 지문 확인은 똑같이),
 *  있으면 알림을 띄운다. 알림에는 내용을 넣지 않는다. PC 가 꺼져 있거나 닿지 않으면 아무것도 하지 않는다. */
object News {
    private const val JOB = 4101
    private const val NOTE = 1
    private const val CH = "news"
    private const val EVERY_MS = 15 * 60_000L
    const val TAG = "GureumNews"
    @Volatile var visible = false                  // 구름 화면이 떠 있는 동안에는 알리지 않는다
    @Volatile private var clockAt = 0L             // PC 시계를 마지막으로 들은 때(폰이 켜진 뒤 흐른 시간)
    @Volatile private var clockPc = 0L

    fun allowed(ctx: Context) = Build.VERSION.SDK_INT < 33 || ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    /** 켜 두었고 붙은 PC 가 있으면 일을 걸어 둔다(이미 걸려 있으면 그대로 둔다 — 다시 걸면 기다린 시간이 처음부터 다시 간다) */
    fun sync(ctx: Context) {
        val store = Store(ctx)
        val js = ctx.getSystemService(JobScheduler::class.java) ?: return
        if (!store.news || store.pc() == null || !allowed(ctx)) { js.cancel(JOB); return }
        if (js.getPendingJob(JOB) != null) return
        val ok = try {
            js.schedule(JobInfo.Builder(JOB, ComponentName(ctx, NewsJob::class.java)).setPeriodic(EVERY_MS)
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build()) == JobScheduler.RESULT_SUCCESS
        } catch (_: Exception) { false }
        Log.i(TAG, "schedule $ok")
    }

    /** 구름 화면이 PC 에 닿았을 때 들은 PC 시계 — 화면에서 이미 본 것은 알리지 않으려고 적어 둔다 */
    fun heard(pcMs: Long) { if (pcMs > 0) { clockPc = pcMs; clockAt = SystemClock.elapsedRealtime() } }

    /** 화면을 떠날 때: 여기까지는 봤다고 적는다 */
    fun left(ctx: Context) {
        visible = false
        if (clockPc <= 0) return
        val store = Store(ctx)
        val now = clockPc + (SystemClock.elapsedRealtime() - clockAt)
        if (now > store.newsAfter) store.newsAfter = now
    }

    fun clear(ctx: Context) { ctx.getSystemService(NotificationManager::class.java)?.cancel(NOTE) }

    /** → 알린 건수(-1 = 묻지 못했거나 꺼 둠) */
    fun check(ctx: Context): Int {
        val store = Store(ctx)
        val pc = store.pc()
        if (!store.news || pc == null) return -1
        val token = store.token() ?: return -1
        val gate = Gate(pc.fp, pc.port)
        val t0 = SystemClock.elapsedRealtime()
        for (h in pc.hosts) {
            val r = gate.call(h, "GET", "/gate/news?after=" + store.newsAfter, device = pc.device, token = token, readMs = 6000)
            val j = r.json
            if (r.code == 200 && j != null && j.optBoolean("ok")) {
                val n = j.optInt("개수")
                val end = j.optLong("끝")
                val fresh = n > 0 && end > store.newsAfter
                if (end > store.newsAfter) store.newsAfter = end
                Log.i(TAG, "check ok n=$n fresh=$fresh visible=$visible ms=" + (SystemClock.elapsedRealtime() - t0))
                if (!fresh || visible) return 0
                val a = j.optJSONArray("제목")
                show(ctx, n, if (store.newsTitles && a != null) (0 until a.length()).map { a.optString(it) } else emptyList())
                return n
            }
            if (r.code == 401) ctx.getSystemService(JobScheduler::class.java)?.cancel(JOB)      // PC 에서 이 폰을 끊었다 — 더 묻지 않는다
            if (r.code != 0 || r.why == "지문다름") { Log.i(TAG, "check stop code=${r.code} why=${r.why}"); return -1 }
        }
        Log.i(TAG, "check unreachable ms=" + (SystemClock.elapsedRealtime() - t0))
        return -1
    }

    private fun show(ctx: Context, n: Int, titles: List<String>) {
        if (!allowed(ctx)) return
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
        val lang = I18n.resolve(Store(ctx).lang)
        val appTitle = I18n.t(lang, "app")
        nm.createNotificationChannel(NotificationChannel(CH, I18n.t(lang, "news_ch"), NotificationManager.IMPORTANCE_DEFAULT))
        val open = PendingIntent.getActivity(ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val plain = I18n.t(lang, "news_plain") + (if (n > 1) " · $n" else "")
        fun base(text: String) = Notification.Builder(ctx, CH).setSmallIcon(R.drawable.ic_news).setContentTitle(appTitle).setContentText(text)
            .setContentIntent(open).setAutoCancel(true).setOnlyAlertOnce(false)
        val b = base(if (titles.isEmpty()) plain else titles.joinToString(" / "))
        if (titles.isNotEmpty()) {                 // 무슨 일인지 보이게 켠 때: 잠금 화면에는 건수만 보이게 한다(폰 설정이 '내용 숨기기'일 때)
            b.setStyle(Notification.BigTextStyle().bigText(titles.joinToString("\n")))
            b.setVisibility(Notification.VISIBILITY_PRIVATE).setPublicVersion(base(plain).build())
        } else b.setVisibility(Notification.VISIBILITY_PUBLIC)
        nm.notify(NOTE, b.build())
    }
}
