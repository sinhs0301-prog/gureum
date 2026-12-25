package kr.kimbiseo.phone

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

class I18nTest {
    @Test
    fun resolvesSavedAndLocaleLanguages() {
        assertEquals("ko", I18n.resolve("ko", Locale.US))
        assertEquals("en", I18n.resolve("en-US", Locale.KOREA))
        assertEquals("zh", I18n.resolve("zh-CN", Locale.US))
        assertEquals("ja", I18n.resolve("ja-JP", Locale.US))
        assertEquals("ko", I18n.resolve("", Locale.KOREA))
        assertEquals("ja", I18n.resolve("", Locale.JAPAN))
        assertEquals("zh", I18n.resolve("", Locale.SIMPLIFIED_CHINESE))
        assertEquals("en", I18n.resolve("", Locale.FRANCE))
    }

    @Test
    fun allFourLanguagesProvideCoreStrings() {
        for (code in I18n.CODES) {
            assertTrue(I18n.t(code, "scan_qr").isNotEmpty())
            assertTrue(I18n.t(code, "app_settings").isNotEmpty())
            assertTrue(I18n.t(code, "connecting", "MyPC").contains("MyPC"))
        }
    }
}
