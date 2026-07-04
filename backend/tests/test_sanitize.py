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


def test_sanitize_strips_iframe_with_decoy_trusted_substring():
    """A trusted hostname appearing only in a query string must not fool the filter."""
    html = '<iframe src="https://evil.com/?x=www.youtube.com"></iframe>'
    result = sanitize_html(html)
    assert "evil.com" not in result


def test_sanitize_strips_unclosed_untrusted_iframe():
    """An iframe with no closing tag must still be stripped, not auto-balanced through."""
    html = '<p>before</p><iframe src="https://evil.com/malicious">'
    result = sanitize_html(html)
    assert "evil.com" not in result


def test_sanitize_strips_nested_untrusted_iframe_inside_trusted_one():
    """A nested untrusted iframe must not ride through inside a trusted outer iframe."""
    html = (
        '<iframe src="https://www.youtube.com/embed/1">'
        '<iframe src="https://evil.example.com/x"></iframe>'
        "</iframe>"
    )
    result = sanitize_html(html)
    assert "evil.example.com" not in result
    assert "youtube.com" in result


def test_sanitize_strips_trailing_content_after_nested_trusted_iframe_inside_untrusted_one():
    """A trusted iframe nested inside an untrusted outer iframe must not act as a
    depth-counter decoy that lets trailing content (e.g. a phishing link) escape
    the untrusted outer iframe's suppression boundary."""
    html = (
        '<iframe src="https://evil.com/malicious">'
        '<iframe src="https://www.youtube.com/embed/1"></iframe>'
        '<a href="https://phishing-evil.com/">Urgent verify account</a>'
        "</iframe>"
    )
    result = sanitize_html(html)
    assert "phishing-evil.com" not in result
    assert "Urgent verify account" not in result
    assert "evil.com" not in result
    assert "youtube.com" not in result
    assert "<a" not in result
    assert "<iframe" not in result


def test_sanitize_strips_trailing_content_after_selfclosing_untrusted_iframe():
    """A self-closing "<iframe ... />" is NOT treated as self-closing by real
    browsers -- the trailing slash is ignored and the iframe stays open,
    trapping everything after it until a literal closing tag or EOF. Trailing
    markup (e.g. a phishing link) must not escape that suppression boundary."""
    html = (
        '<iframe src="https://evil.com/malicious" />'
        '<a href="https://phishing-evil.com/">Urgent verify account</a>'
    )
    result = sanitize_html(html)
    assert "phishing-evil.com" not in result
    assert "Urgent verify account" not in result
    assert "evil.com" not in result
    assert "<a" not in result
    assert "<iframe" not in result


def test_sanitize_allows_trusted_video_iframe_not_selfclosing_form():
    """Legitimate video embeds use the normal open/close form, not the
    self-closing syntax, and must remain unaffected by universally
    suppressing self-closing "<iframe />" tags."""
    html = '<iframe src="https://www.youtube.com/embed/abc123"></iframe>'
    result = sanitize_html(html)
    assert "iframe" in result
    assert "youtube.com" in result
