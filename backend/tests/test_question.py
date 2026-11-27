from app.question import detect_question, option_keys


def test_detect_choice_inline_options():
    detected = detect_question(
        "She ______ the letter carefully. A. glanced  B. scanned  C. studied"
    )
    assert detected["type"] == "choice"
    assert detected["stem"] == "She ______ the letter carefully."
    assert detected["options"] == ["glanced", "scanned", "studied"]


def test_short_question():
    detected = detect_question("求函数 f(x)=x³ 的导数。")
    assert detected["type"] == "short"
    assert detected["options"] == []


def test_option_keys_multi_select():
    options = ["甲", "乙", "丙", "丁"]
    assert option_keys("AC", options) == ["A", "C"]
    assert option_keys("A、C", options) == ["A", "C"]
    assert option_keys("选 A 和 C", options) == ["A", "C"]
    assert option_keys("B. scanned", ["glanced", "scanned", "studied"]) == ["B"]
    assert option_keys("scanned", ["glanced", "scanned", "studied"]) == ["B"]
