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


def _clean_iframe_src(html: str) -> str:
    import re

    def _strip_untrusted(match: re.Match) -> str:
        tag = match.group(0)
        if any(host in tag for host in _TRUSTED_IFRAME_HOSTS):
            return tag
        return ""

    return re.sub(
        r"<iframe\b[^>]*>.*?</iframe>",
        _strip_untrusted,
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )


def sanitize_html(raw_html: str) -> str:
    pre_cleaned = _clean_iframe_src(raw_html)
    return nh3.clean(
        pre_cleaned,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        link_rel=None,
    )
