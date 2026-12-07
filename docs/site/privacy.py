"""privacy.py — 隐私与条款 / Privacy & Terms on the site, drawn from PRIVACY.md and PRIVACY.zh.md.

The maintainer, 2026-11-29: every user agreement in one document, and nothing technical on the pages.
The two Markdown files at the repository's root are that document; the app's Settings, the FAQ and
both READMEs say each point in one sentence and link here. This module only draws them, in the
site's own layout, at /privacy/ and /zh/privacy/: the words are never repeated in code.

The Markdown is the small part the two files use: #, ##, ### headings, paragraphs, "- " lists,
**bold**, *italic* and [links](to). A link to the other language's file becomes the other page;
any other file in the repository becomes its page on GitHub.
"""
import html
import os
import re

import path as road

e = html.escape
FILES = {"en": "PRIVACY.md", "zh": "PRIVACY.zh.md"}
DESC = {"en": "What FIRE Toad keeps on your Mac, the three features that can reach the internet and how to turn each off, the public market data it fetches, and the terms you use it under.",
        "zh": "FIRE蛙在你 Mac 上保存什么、有哪三项功能会连接互联网以及如何关闭、会获取哪些公开的市场数据，以及你使用它的条款。"}
CSS = """
.legal { max-width:760px; padding-bottom:56px; }
.art.legal h1 { margin:40px 0 6px; }
.legal h2 { font-size:22px; margin:34px 0 8px; }
.legal h3 { font-size:17px; margin:24px 0 6px; }
.legal p, .legal li { color:var(--ink-2); line-height:1.65; }
.legal li { margin:4px 0; }
.legal .when { color:var(--muted); font-size:14px; }
"""


def inline(s, lang, gh):
    s = e(s, quote=False)

    def link(m):
        text, to = m.group(1), m.group(2)
        if to in FILES.values():
            # the other language's page, from this one: /zh/privacy/ is one folder deeper
            href = ("../../privacy/" if lang == "zh" else "../zh/privacy/") if to != FILES[lang] else "./"
        elif re.match(r"^https?://", to):
            href = to
        else:
            href = f"{gh}/blob/main/{to}"
        return f'<a href="{e(href)}">{text}</a>'
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<i>\1</i>", s)
    return s


def to_html(md, lang, gh):
    """(title, body): the first # heading, and the rest as HTML."""
    title, out, para, items = "", [], [], []

    def flush():
        if para:
            text = (" " if lang == "en" else "").join(para)
            cls = ' class="when"' if not out and text.startswith("*") else ""
            out.append(f"<p{cls}>{inline(text, lang, gh)}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(x, lang, gh)}</li>" for x in items) + "</ul>")
            items.clear()
    for ln in md.splitlines():
        s = ln.strip()
        if not s:
            flush()
        elif s.startswith("# "):
            flush()
            title = s[2:].strip()
        elif s.startswith(("## ", "### ")):
            flush()
            n = 2 if s.startswith("## ") else 3
            out.append(f"<h{n}>{inline(s[n + 1:].strip(), lang, gh)}</h{n}>")
        elif s.startswith("- "):
            if para:
                flush()
            items.append(s[2:].strip())
        elif items and ln.startswith("  "):
            items[-1] += (" " if lang == "en" else "") + s
        else:
            para.append(s)
    flush()
    return title, "\n".join(out)


def page(lang, base, css, repo, gh, counter=""):
    with open(os.path.join(repo, FILES[lang]), encoding="utf-8") as fh:
        title, body = to_html(fh.read(), lang, gh)
    up = "../../" if lang == "zh" else "../"
    url = f"{base}/{'zh/' if lang == 'zh' else ''}privacy/"
    other = "../../privacy/" if lang == "zh" else "../zh/privacy/"
    return (road.head(lang, title, DESC[lang], url, f"{base}/privacy/", f"{base}/zh/privacy/", up, css + CSS, counter=counter)
            + road.top(lang, up, other, road.WORDS[lang]) + f"""
<main class="wrap"><div class="art legal">
  <h1>{e(title)}</h1>
{body}
</div></main>
</body>
</html>
""")


def build(dst, base, css, repo, gh, counter=""):
    """Write both pages under dst; return their addresses for the sitemap."""
    urls = []
    for lang in ("en", "zh"):
        d = os.path.join(dst, "zh" if lang == "zh" else "", "privacy")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(lang, base, css, repo, gh, counter))
        urls.append(f"{'zh/' if lang == 'zh' else ''}privacy/")
    return urls
