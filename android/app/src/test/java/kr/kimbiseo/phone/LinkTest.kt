package kr.kimbiseo.phone

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LinkTest {
    private val fp = "a".repeat(64)
    private fun ip(vararg o: Int) = o.joinToString(".")
    private fun link(h: String = ip(192, 168, 1, 20), p: String = "29190", c: String = "12345678", f: String = fp, v: String = "2") =
        "gureum://pair?v=$v&h=$h&p=$p&c=$c&f=$f&n=%EA%B1%B0%EC%8B%A4%20PC"

    @Test fun homeAddresses() {
        for (a in listOf(ip(10, 1, 2, 3), ip(172, 16, 0, 9), ip(172, 31, 255, 1), ip(192, 168, 1, 20), ip(100, 64, 0, 1), ip(100, 127, 255, 254))) assertTrue(a, Link.homeAddr(a))
        for (a in listOf(ip(8, 8, 8, 8), ip(172, 15, 0, 1), ip(172, 32, 0, 1), ip(192, 167, 1, 1), ip(100, 63, 0, 1), ip(100, 128, 0, 1), ip(127, 0, 0, 1), ip(169, 254, 1, 1),
                         "example.com", "", ip(1, 2, 3), ip(10, 0, 0, 256), ip(10, 0, 0) + ".0001", "::1")) assertFalse(a, Link.homeAddr(a))
    }

    @Test fun goodLink() {
        val p = Link.parse(link(h = ip(192, 168, 1, 20) + "," + ip(100, 100, 1, 2)))
        assertNotNull(p)
        assertEquals(listOf(ip(192, 168, 1, 20), ip(100, 100, 1, 2)), p!!.hosts)
        assertEquals(29190, p.port); assertEquals("12345678", p.code); assertEquals(fp, p.fp); assertEquals("거실 PC", p.pc)
    }

    @Test fun badLinks() {
        for (x in listOf(link(v = "1"), link(h = ip(8, 8, 8, 8)), link(h = "nappeun.example"), link(h = ip(192, 168, 1, 20) + "," + ip(8, 8, 8, 8)), link(p = "80"), link(p = "x"),
                         link(c = "1234"), link(f = "z".repeat(64)), link(f = "a".repeat(10)), link().replace("gureum://", "https://"), "", "아무 글", null))
            assertNull(x, Link.parse(x))
    }

    @Test fun fingerprintIsLowerHexSha256() {
        // 다른 길(큰 수 → 16진수, 앞자리 0 채움)로 만든 값과 같아야 한다. 값 자체는 적지 않는다(공개 전 검사가 긴 16진수를 열쇠로 봄).
        for (n in 0..300) {
            val data = ByteArray(n) { (it * 31 + n).toByte() }
            val want = java.math.BigInteger(1, java.security.MessageDigest.getInstance("SHA-256").digest(data)).toString(16).padStart(64, '0')
            val got = Link.fingerprint(data)
            assertEquals(want, got); assertEquals(64, got.length); assertTrue(got.all { it in "0123456789abcdef" })
        }
        assertFalse(Link.fingerprint(ByteArray(1)) == Link.fingerprint(ByteArray(2)))
    }

    @Test fun namesAreCleaned() {
        assertEquals("가상 b폰/b", Link.cleanName("가상 <b>폰</b>\n", "x"))
        assertEquals("x", Link.cleanName("<>", "x"))
    }
}
