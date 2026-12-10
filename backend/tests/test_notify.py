from app.files.notify import added_preview


def test_preview_lists_only_new_lines():
    assert added_preview("a\nb", "a\nb\n\nc\n") == "+ c"


def test_preview_is_cut():
    out = added_preview("", "\n".join(str(i) for i in range(20))).splitlines()
    assert len(out) == 9 and out[-1] == "+ … (+12)"
