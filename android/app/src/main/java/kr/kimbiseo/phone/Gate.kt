package kr.kimbiseo.phone

import org.json.JSONObject
import java.net.URL
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLException
import javax.net.ssl.X509TrustManager

/** 대표 PC 의 문(기기 관문)에 말 걸기. PC 가 스스로 만든 인증서라서, QR 로 받은 지문과 같은 인증서일 때만 잇는다. */
class Gate(private val fp: String, private val port: Int) {
    /** code: HTTP 상태(이어지지 못하면 0) · why: "" | "꺼짐" | "지문다름" */
    class Res(val code: Int, val json: JSONObject?, val why: String)

    private val factory by lazy {
        val tm = object : X509TrustManager {
            override fun checkClientTrusted(chain: Array<out X509Certificate>?, authType: String?) = throw CertificateException("no")
            override fun checkServerTrusted(chain: Array<out X509Certificate>?, authType: String?) {
                val leaf = chain?.firstOrNull() ?: throw CertificateException(MISMATCH)
                if (Link.fingerprint(leaf.encoded) != fp) throw CertificateException(MISMATCH)
            }
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
        }
        SSLContext.getInstance("TLS").apply { init(null, arrayOf(tm), SecureRandom()) }.socketFactory
    }

    fun call(host: String, method: String, path: String, body: JSONObject? = null, device: String? = null, token: String? = null, readMs: Int = 8000): Res {
        if (!Link.homeAddr(host)) return Res(0, null, "꺼짐")
        var c: HttpsURLConnection? = null
        try {
            c = URL("https://$host:$port$path").openConnection() as HttpsURLConnection
            c.sslSocketFactory = factory
            c.setHostnameVerifier { _, session ->            // 이름 대신 인증서 지문으로 확인한다(주소가 숫자라 이름이 없음)
                try { Link.fingerprint(session.peerCertificates[0].encoded) == fp } catch (_: Exception) { false }
            }
            c.connectTimeout = 4000; c.readTimeout = readMs; c.requestMethod = method; c.useCaches = false; c.instanceFollowRedirects = false
            if (device != null && token != null) { c.setRequestProperty("X-Gureum-Device", device); c.setRequestProperty("X-Gureum-Token", token) }
            if (body != null) {
                c.doOutput = true; c.setRequestProperty("Content-Type", "application/json")
                c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = c.responseCode
            val text = (if (code in 200..299) c.inputStream else c.errorStream)?.use { String(it.readBytes().take(1 shl 20).toByteArray(), Charsets.UTF_8) } ?: ""
            return Res(code, try { JSONObject(text) } catch (_: Exception) { null }, "")
        } catch (e: SSLException) {
            var t: Throwable? = e
            while (t != null) { if (t is CertificateException && t.message == MISMATCH) return Res(0, null, "지문다름"); t = t.cause }
            return Res(0, null, "꺼짐")
        } catch (_: Exception) {
            return Res(0, null, "꺼짐")
        } finally { c?.disconnect() }
    }

    private companion object { const val MISMATCH = "fingerprint-mismatch" }
}
