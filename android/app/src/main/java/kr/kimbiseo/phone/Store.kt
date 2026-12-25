package kr.kimbiseo.phone

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** 붙은 PC 하나의 정보. 열쇠는 여기 없다(Store.token) */
data class Pc(val name: String, val hosts: List<String>, val port: Int, val fp: String, val device: String)

/** 이 폰에 두는 것: 붙은 PC(이름·주소·지문·기기 번호), 잠근 열쇠, 앱 잠금 여부. 열쇠는 안드로이드 키 저장소의 키로 잠가서만 둔다. */
class Store(ctx: Context) {
    private val sp = ctx.getSharedPreferences("gureum", Context.MODE_PRIVATE)

    fun pc(): Pc? {
        val fp = sp.getString("fp", "") ?: ""
        val hosts = (sp.getString("hosts", "") ?: "").split(",").filter { it.isNotEmpty() }
        if (fp.length != 64 || hosts.isEmpty() || !sp.contains("token")) return null
        return Pc(sp.getString("pc", "내 PC") ?: "내 PC", hosts, sp.getInt("port", 0), fp, sp.getString("device", "") ?: "")
    }

    fun token(): String? = open(sp.getString("token", "") ?: "")

    /** 잠그지 못하면 저장하지 않는다(false) */
    fun save(pc: Pc, token: String): Boolean {
        val sealed = seal(token) ?: return false
        if (open(sealed) != token) return false
        return sp.edit().putString("pc", pc.name).putString("hosts", pc.hosts.joinToString(",")).putInt("port", pc.port)
            .putString("fp", pc.fp).putString("device", pc.device).putString("token", sealed).commit()
    }

    fun hosts(h: List<String>) { if (h.isNotEmpty()) sp.edit().putString("hosts", h.joinToString(",")).apply() }

    fun forget() {
        sp.edit().remove("pc").remove("hosts").remove("port").remove("fp").remove("device").remove("token").remove("news").remove("askedNews").remove("newsAfter").commit()
        try { KeyStore.getInstance(KS).apply { load(null) }.deleteEntry(ALIAS) } catch (_: Exception) {}
    }

    var lock: Boolean
        get() = sp.getBoolean("lock", false)
        set(v) { sp.edit().putBoolean("lock", v).apply() }
    /** 새 소식 알림: 켰는가 · 물어봤는가 · 알림에 무슨 일인지 보일까 · 여기까지는 봤음(PC 시계, 1/1000초) */
    var news: Boolean
        get() = sp.getBoolean("news", false)
        set(v) { sp.edit().putBoolean("news", v).apply() }
    var askedNews: Boolean
        get() = sp.getBoolean("askedNews", false)
        set(v) { sp.edit().putBoolean("askedNews", v).apply() }
    var newsTitles: Boolean
        get() = sp.getBoolean("newsTitles", false)
        set(v) { sp.edit().putBoolean("newsTitles", v).apply() }
    var newsAfter: Long
        get() = sp.getLong("newsAfter", 0L)
        set(v) { sp.edit().putLong("newsAfter", v).commit() }
    var myName: String
        get() = sp.getString("my", "") ?: ""
        set(v) { sp.edit().putString("my", v).apply() }
    var lang: String
        get() = sp.getString("lang", "") ?: ""
        set(v) { sp.edit().putString("lang", v).apply() }

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance(KS).apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, KS)
        g.init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build())
        return g.generateKey()
    }

    private fun seal(s: String): String? = try {
        val c = Cipher.getInstance(AES).apply { init(Cipher.ENCRYPT_MODE, key()) }
        Base64.encodeToString(c.iv + c.doFinal(s.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
    } catch (_: Exception) { null }

    private fun open(b64: String): String? = try {
        val raw = Base64.decode(b64, Base64.NO_WRAP)
        val c = Cipher.getInstance(AES).apply { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, raw, 0, 12)) }
        String(c.doFinal(raw, 12, raw.size - 12), Charsets.UTF_8)
    } catch (_: Exception) { null }

    private companion object { const val KS = "AndroidKeyStore"; const val ALIAS = "gureum_device_key"; const val AES = "AES/GCM/NoPadding" }
}
