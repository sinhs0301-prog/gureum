// 구름 폰 앱 — 내 PC 의 구름(대표 PC)에 붙어 같은 화면·같은 대화를 쓴다. 만든 곳의 서버(중계)·구글 로그인·푸시 없음.
//   서명: 직접 만드는 사람이 자기 열쇠로(환경변수 GUREUM_KS_FILE · GUREUM_KS_PASS · GUREUM_KS_ALIAS). 없으면 서명 안 된 release.
plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "kr.kimbiseo.phone"; compileSdk = 36
    defaultConfig {
        applicationId = "kr.kimbiseo.phone"; minSdk = 26; targetSdk = 36
        versionCode = 12; versionName = "0.2.0"
    }
    val ksFile = System.getenv("GUREUM_KS_FILE") ?: ""
    if (ksFile.isNotEmpty()) signingConfigs { create("rel") {
        storeFile = file(ksFile); storePassword = System.getenv("GUREUM_KS_PASS"); keyAlias = System.getenv("GUREUM_KS_ALIAS"); keyPassword = System.getenv("GUREUM_KS_PASS") } }
    buildTypes { release { isMinifyEnabled = false; if (ksFile.isNotEmpty()) signingConfig = signingConfigs.getByName("rel") } }
    buildFeatures { buildConfig = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    lint { abortOnError = false }
}
kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
dependencies {
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")    // Apache-2.0 — 앱 안에서 QR 찍기
    implementation("androidx.core:core:1.15.0")                       // Apache-2.0 — QR 찍는 화면(위 부품)이 카메라 허락을 물을 때 쓴다
    testImplementation("junit:junit:4.13.2")
}
