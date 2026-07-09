from collections.abc import Iterable
from html.parser import HTMLParser
from urllib.parse import urlsplit

import nh3

_TRUSTED_IFRAME_HOSTS = ("www.youtube.com", "youtube-nocookie.com", "player.vimeo.com")

_ALLOWED_TAGS = {
    "p", "br", "strong", "em", "u", "s", "ul", "ol", "li", "a", "img",
    "h1", "h2", "h3", "h4", "blockquote", "code", "pre",
    "table", "thead", "tbody", "tr", "td", "th", "iframe", "video",
}

_ALLOWED_ATTRIBUTES = {
    "a": {"href", "title", "target", "rel"},
    "img": {"src", "alt", "title"},
    "iframe": {"src", "width", "height", "frameborder", "allow", "allowfullscreen"},
    "video": {"src", "controls", "controlslist", "disablepictureinpicture", "width", "height", "poster", "preload"},
}


def _is_trusted_iframe_host(hostname: str | None, extra_hosts: tuple[str, ...] = ()) -> bool:
    if not hostname:
        return False
    hostname = hostname.lower()
    return any(
        hostname == trusted or hostname.endswith("." + trusted)
        for trusted in (*_TRUSTED_IFRAME_HOSTS, *extra_hosts)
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

    def __init__(self, extra_hosts: Iterable[str] = ()) -> None:
        super().__init__(convert_charrefs=False)
        self._extra_hosts = tuple(h.lower() for h in extra_hosts)
        self._out: list[str] = []
        # Stack with one entry per currently-open <iframe>, holding whether
        # THAT iframe (by itself, ignoring ancestors) was trusted. Using a
        # stack instead of a flat counter means a nested trusted iframe's
        # closing tag can never accidentally cancel out an ancestor
        # untrusted iframe's suppression -- each level pops exactly its own
        # entry.
        self._iframe_stack: list[bool] = []

    def _is_suppressed(self) -> bool:
        # Content is suppressed whenever we are nested inside ANY untrusted
        # iframe, even if the innermost iframe on the stack is itself
        # trusted -- the whole subtree lies inside the untrusted boundary.
        return any(not trusted for trusted in self._iframe_stack)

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
        return _is_trusted_iframe_host(hostname, self._extra_hosts)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "iframe":
            trusted = self._iframe_is_trusted(attrs)
            suppressed_by_ancestor = self._is_suppressed()
            self._iframe_stack.append(trusted)
            if trusted and not suppressed_by_ancestor:
                self._out.append(self.get_starttag_text() or "")
            return
        if self._is_suppressed():
            return
        self._out.append(self.get_starttag_text() or "")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "iframe":
            # Real browsers do NOT treat "<iframe .../>" as self-closing; the
            # trailing slash is ignored as a parse error and the iframe stays
            # open until a literal "</iframe>" or EOF, trapping everything
            # after it as (non-rendered) fallback content. Legitimate video
            # embeds never use this self-closing form, so rather than trying
            # to correctly honor trust for a syntax real embeds don't need,
            # we universally suppress it: push an untrusted entry onto the
            # stack (so following content stays suppressed until a real
            # closing tag/EOF) and never emit the tag itself.
            self._iframe_stack.append(False)
            return
        if self._is_suppressed():
            return
        self._out.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "iframe":
            if self._iframe_stack:
                trusted = self._iframe_stack.pop()
                if trusted and not self._is_suppressed():
                    self._out.append("</iframe>")
            else:
                # Stray closing tag with no matching open iframe on our
                # stack; treat as top-level content (mirrors prior behavior).
                self._out.append("</iframe>")
            return
        if self._is_suppressed():
            return
        self._out.append(f"</{tag}>")

    def _emit_raw(self, data: str) -> None:
        if not self._is_suppressed():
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


def _clean_iframe_src(html: str, extra_hosts: Iterable[str] = ()) -> str:
    parser = _IframeFilter(extra_hosts)
    parser.feed(html)
    parser.close()
    return parser.get_output()


def sanitize_html(raw_html: str, extra_iframe_hosts: Iterable[str] = ()) -> str:
    pre_cleaned = _clean_iframe_src(raw_html, extra_iframe_hosts)
    return nh3.clean(
        pre_cleaned,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        link_rel=None,
    )
