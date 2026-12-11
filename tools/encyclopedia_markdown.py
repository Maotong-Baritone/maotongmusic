"""Render approved Markdown and collect stable heading anchors for the article."""

import re
from urllib.parse import urlsplit


def web_url(value):
    if not value or any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        return False
    try:
        url = urlsplit(value)
        return url.scheme in {"https", "http"} and bool(url.hostname) and url.username is None
    except ValueError:
        return False


def render_markdown(body):
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark", {"html": False}).enable("table").disable("image")
    parser.validateLink = lambda url: web_url(url) or bool(re.fullmatch(r"#entry-heading-[1-9][0-9]*", url))
    environment = {}
    tokens = parser.parse(body, environment)
    toc = []
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            level = max(2, int(token.tag[1]))
            anchor = f"entry-heading-{len(toc) + 1}"
            token.tag = tokens[index + 2].tag = f"h{level}"
            token.attrSet("id", anchor)
            inline = tokens[index + 1]
            title = "".join(child.content for child in inline.children if child.type in {"text", "code_inline"})
            toc.append({"id": anchor, "title": title or inline.content, "level": level})
    return parser.renderer.render(tokens, parser.options, environment), toc
