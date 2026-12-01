from ui.theme import CSS_FILE


def test_stylesheet_has_no_less_than_sign():
    assert "<" not in CSS_FILE.read_text()
