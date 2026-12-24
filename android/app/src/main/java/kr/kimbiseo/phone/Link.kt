package kr.kimbiseo.phone

import java.net.URLDecoder
import java.security.MessageDigest

/** PC 가 QR(연결 글)로 건네는 것: 주소들·포트·한 번 쓰는 코드·인증서 지문·PC 이름 */
data class PairLink(val hosts: List<String>, val port: Int, val code: String, val fp: String, val pc: String)

object Link {
    /** 집 안 주소(10.x · 172.16~31.x · 192.168.x)나 테일스케일 주소(100.64~127.x)인가. 그 밖의 주소로는 붙지 않는다. */
    fun homeAddr(ip: String): Boolean {
        val p = ip.trim().split(".")
        if (p.size != 4) return false
        val o = p.map { it.toIntOrNull() ?: return false }
        if (o.any { it !in 0..255 } || p.any { it.length > 3 }) return false
        return o[0] == 10 || (o[0] == 172 && o[1] in 16..31) || (o[0] == 192 && o[1] == 168) || (o[0] == 100 && o[1] in 64..127)
    }

    fun parse(text: String?, ok: (String) -> Boolean = ::homeAddr): PairLink? {
        val t = (text ?: "").trim()
        if (!t.startsWith("gureum://pair?")) return null
        val q = HashMap<String, String>()
        for (kv in t.substringAfter("?").split("&")) {
            val i = kv.indexOf('=')
            if (i > 0) q[kv.substring(0, i)] = try { URLDecoder.decode(kv.substring(i + 1), "UTF-8") } catch (_: Exception) { return null }
        }
        if (q["v"] != "2") return null
        val hosts = (q["h"] ?: "").split(",").map { it.trim() }.filter { it.isNotEmpty() }.take(6)
        val port = (q["p"] ?: "").toIntOrNull() ?: return null
        val code = (q["c"] ?: "").filter { it.isDigit() }
        val fp = (q["f"] ?: "").lowercase()
        if (hosts.isEmpty() || !hosts.all(ok) || port !in 1024..65535 || code.length != 8) return null
        if (fp.length != 64 || fp.any { it !in "0123456789abcdef" }) return null
        return PairLink(hosts, port, code, fp, cleanName(q["n"] ?: "", "내 PC"))
    }

    fun cleanName(s: String, d: String): String =
        s.filter { !it.isISOControl() && it !in "<>&\"'`\\" }.trim().take(30).ifEmpty { d }

    /** 인증서(DER)의 SHA-256 지문(소문자 16진수) — PC 가 QR 에 넣은 것과 같은 꼴 */
    fun fingerprint(der: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(der).joinToString("") { "%02x".format(it) }
}
