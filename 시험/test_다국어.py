"""다국어(ko · en · zh · ja) 단위 시험 — 본체 모듈·화면 사전·4개 국어 README·안드로이드 리소스 확인."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import 언어


def test_normalize_and_list():
    assert 언어.지원 == ("ko", "en", "zh", "ja")
    assert 언어.정규화("ko-KR") == "ko"
    assert 언어.정규화("en_US") == "en"
    assert 언어.정규화("zh-CN") == "zh"
    assert 언어.정규화("ja-JP") == "ja"
    assert 언어.정규화("unknown") == "ko"
    assert 언어.유효한가("en") and 언어.유효한가("zh-CN") and 언어.유효한가("ja")
    assert not 언어.유효한가("fr") and not 언어.유효한가("")
    items = 언어.목록()
    assert [x["값"] for x in items] == ["ko", "en", "zh", "ja"]
    assert 언어.현재({"언어": "ja"}) == "ja"
    assert 언어.현재({}) == "ko"


def test_prompt_and_messages():
    assert 언어.안내추가("ko") == ""
    assert "English" in 언어.안내추가("en")
    assert "简体中文" in 언어.안내추가("zh")
    assert "日本語" in 언어.안내추가("ja")
    for code in 언어.지원:
        assert len(언어.연결안내(code)) > 10
        assert len(언어.비서이름(code)) >= 2


def test_frontend_and_readmes():
    i18n_js = os.path.join(ROOT, "화면", "i18n.js")
    assert os.path.isfile(i18n_js)
    txt = open(i18n_js, encoding="utf-8").read()
    for token in ('"ko"', '"en"', '"zh"', '"ja"', "/api/lang", "GureumI18n"):
        assert token in txt, f"missing {token} in i18n.js"
    idx = open(os.path.join(ROOT, "화면", "index.html"), encoding="utf-8").read()
    assert "/ui/i18n.js" in idx
    for name in ("README.md", "README.ko.md", "README.zh.md", "README.ja.md"):
        p = os.path.join(ROOT, name)
        assert os.path.isfile(p), f"missing {name}"
        content = open(p, encoding="utf-8").read()
        assert "Gureum" in content or "구름" in content


def test_android_multilingual_files():
    base = os.path.join(ROOT, "android", "app", "src", "main")
    for rel in (
        os.path.join("java", "kr", "kimbiseo", "phone", "I18n.kt"),
        os.path.join("res", "values", "strings.xml"),
        os.path.join("res", "values-ko", "strings.xml"),
        os.path.join("res", "values-zh-rCN", "strings.xml"),
        os.path.join("res", "values-ja", "strings.xml"),
    ):
        assert os.path.isfile(os.path.join(base, rel)), f"missing android file {rel}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tests = [test_normalize_and_list, test_prompt_and_messages, test_frontend_and_readmes, test_android_multilingual_files]
    fail = 0
    for fn in tests:
        try:
            fn()
            print(f"통과 {fn.__name__}")
        except Exception as e:
            fail += 1
            print(f"실패 {fn.__name__}: {e!r}")
    print(f"실패 {fail}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
