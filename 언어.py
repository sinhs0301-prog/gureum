"""다국어(한국어·영어·중국어·일본어) 설정·AI 응답 언어 안내.
지원 코드: ko(한국어, 기본) · en(English) · zh(中文) · ja(日本語).
기본값은 'ko' 이며, 사용자가 설정에서 바꾸면 화면 언어와 AI 응답 언어가 함께 바뀐다."""

지원 = ("ko", "en", "zh", "ja")

이름표 = {
    "ko": "한국어",
    "en": "English",
    "zh": "中文",
    "ja": "日本語",
}

비서이름표 = {
    "ko": "구름",
    "en": "Gureum",
    "zh": "Gureum",
    "ja": "Gureum",
}

_연결안내표 = {
    "ko": "아직 AI 모델이 연결되지 않았어요. 설정 → AI 모델에서 이미 돌리고 있는 내 AI 의 주소나 클라우드 AI 열쇠를 연결해 주세요.",
    "en": "No AI model is connected yet. Please open Settings → AI Models to connect your local AI server or a cloud AI API key.",
    "zh": "尚未连接 AI 模型。请打开「设置 → AI 模型」，连接您本地运行的 AI 地址或云端 AI API 密钥。",
    "ja": "まだ AI モデルが接続されていません。「設定 → AI モデル」からローカル AI のアドレスまたはクラウド AI の API キーを接続してください。",
}

_언어지시 = {
    "ko": "",
    "en": (
        "\n\n[Language Preference]\n"
        "- The user selected English in the app settings.\n"
        "- Reply in natural, warm, concise English unless the user explicitly writes in another language.\n"
        "- Refer to yourself as 'Gureum' when introducing yourself."
    ),
    "zh": (
        "\n\n[语言设置]\n"
        "- 用户在应用设置中选择了简体中文。\n"
        "- 除非用户明确使用其他语言提问，否则请用自然、亲切、简洁的简体中文回复。\n"
        "- 自我介绍时请称呼自己为「Gureum（云朵）」。"
    ),
    "ja": (
        "\n\n[言語設定]\n"
        "- ユーザーはアプリ設定で日本語を選択しています。\n"
        "- ユーザーが明示的に別の言語で話しかけない限り、自然で丁寧かつ分かりやすい日本語で答えてください。\n"
        "- 自己紹介するときは「Gureum（クルム）」と名乗ってください。"
    ),
}


def 정규화(val) -> str:
    """임의의 언어 문자열('en-US', 'zh-CN', 'ja', 'ko' 등)을 지원 코드 중 하나로 정리. 모르면 'ko'."""
    s = str(val or "").strip().lower().replace("_", "-")
    if not s:
        return "ko"
    head = s.split("-", 1)[0]
    if head in 지원:
        return head
    if s in ("korean", "한국어"):
        return "ko"
    if s in ("english", "영어"):
        return "en"
    if s in ("chinese", "中文", "중국어", "zh-hans", "zh-cn", "zh-tw"):
        return "zh"
    if s in ("japanese", "日本語", "일본어"):
        return "ja"
    return "ko"


def 유효한가(val) -> bool:
    s = str(val or "").strip().lower().replace("_", "-")
    return bool(s) and s.split("-", 1)[0] in 지원


def 현재(cfg) -> str:
    return 정규화((cfg or {}).get("언어"))


def 목록() -> list:
    return [{"값": k, "이름": 이름표[k]} for k in 지원]


def 비서이름(lang: str) -> str:
    return 비서이름표.get(정규화(lang), "구름")


def 연결안내(lang: str) -> str:
    return _연결안내표.get(정규화(lang), _연결안내표["ko"])


def 안내추가(lang: str) -> str:
    return _언어지시.get(정규화(lang), "")
