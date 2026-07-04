from html.parser import HTMLParser
from urllib.parse import urlsplit

import nh3

_TRUSTED_IFRAME_HOSTS = ("www.youtube.com", "youtube-nocookie.com", "player.vimeo.com")

_ALLOWED_TAGS = {
    "p", "br", "strong", "em", "u", "s", "ul", "ol", "li", "a", "img",
    "h1", "h2", "h3", "h4", "blockquote", "code", "pre",
    "table", "thead", "tbody", "tr", "td", "th", "iframe",
}

_ALLOWED_ATTRIBUTES = {
    "a": {"href", "title", "target", "rel"},
    "img": {"src", "alt", "title"},
    "iframe": {"src", "width", "height", "frameborder", "allow", "allowfullscreen"},
}


def _is_trusted_iframe_host(hostname: str | None) -> bool:
    if not hostname:
        return False
    hostname = hostname.lower()
    return any(
        hostname == trusted or hostname.endswith("." + trusted)
        for trusted in _TRUSTED_IFRAME_HOSTS
    )


class _IframeFilter(HTMLParser):
    """Parses HTML and drops <iframe> elements whose src host is not trusted.

    Uses a real HTML tokenizer (stdlib html.parser) instead of regex/substring
    matching so that decoy query-string hosts, unclosed tags, and nested
    iframes cannot smuggle an untrusted iframe past the filter. Any other
    markup is passed through untouched (verbatim, via original tag text) for
    nh3.clean to sanitize afterwards.
    """

    # Stdlib HTMLParser treats "iframe" as a CDATA/rawtext element by default
    # (like <script>/<style>), so it stops tokenizing tags inside an <iframe>
    # until it sees the first literal "</iframe>". That would make a nested
    # <iframe> inside another <iframe> invisible to the tokenizer -- exactly
    # the bypass we need to defend against -- so we exclude "iframe" here to
    # force normal tag-by-tag tokenization of iframe content.
    CDATA_CONTENT_ELEMENTS = ("script", "style")

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._out: list[str] = []
        # Stack of booleans: True while inside an iframe element we are dropping.
        self._skip_depth = 0

    def _iframe_is_trusted(self, attrs: list[tuple[str, str | None]]) -> bool:
        src = None
        for name, value in attrs:
            if name.lower() == "src":
                src = value
                break
        if not src:
            return False
        try:
            hostname = urlsplit(src).hostname
        except ValueError:
            return False
        return _is_trusted_iframe_host(hostname)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "iframe":
            if self._iframe_is_trusted(attrs):
                self._out.append(self.get_starttag_text() or "")
            else:
                self._skip_depth += 1
            return
        if self._skip_depth:
            return
        self._out.append(self.get_starttag_text() or "")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "iframe":
            if self._iframe_is_trusted(attrs):
                self._out.append(self.get_starttag_text() or "")
            return
        if self._skip_depth:
            return
        self._out.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "iframe":
            if self._skip_depth:
                self._skip_depth -= 1
            else:
                self._out.append("</iframe>")
            return
        if self._skip_depth:
            return
        self._out.append(f"</{tag}>")

    def _emit_raw(self, data: str) -> None:
        if not self._skip_depth:
            self._out.append(data)

    def handle_data(self, data: str) -> None:
        self._emit_raw(data)

    def handle_entityref(self, name: str) -> None:
        self._emit_raw(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self._emit_raw(f"&#{name};")

    def handle_comment(self, data: str) -> None:
        self._emit_raw(f"<!--{data}-->")

    def get_output(self) -> str:
        return "".join(self._out)


def _clean_iframe_src(html: str) -> str:
    parser = _IframeFilter()
    parser.feed(html)
    parser.close()
    return parser.get_output()


def sanitize_html(raw_html: str) -> str:
    pre_cleaned = _clean_iframe_src(raw_html)
    return nh3.clean(
        pre_cleaned,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        link_rel=None,
    )
