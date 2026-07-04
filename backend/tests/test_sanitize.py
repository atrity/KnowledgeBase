from app.services.sanitize import sanitize_html


def test_sanitize_strips_script_tags():
    result = sanitize_html('<p>Hello</p><script>alert(1)</script>')
    assert "<script" not in result
    assert "<p>Hello</p>" in result


def test_sanitize_allows_tables():
    html = "<table><tr><td>Cell</td></tr></table>"
    result = sanitize_html(html)
    assert "<table>" in result
    assert "<td>Cell</td>" in result


def test_sanitize_allows_trusted_video_iframe():
    html = '<iframe src="https://www.youtube.com/embed/abc123"></iframe>'
    result = sanitize_html(html)
    assert "iframe" in result
    assert "youtube.com" in result


def test_sanitize_strips_untrusted_iframe():
    html = '<iframe src="https://evil.example.com/x"></iframe>'
    result = sanitize_html(html)
    assert "evil.example.com" not in result
