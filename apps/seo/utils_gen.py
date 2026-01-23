
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional
from slugify import slugify

def now_local() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def now_gmt() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

def s(x: Optional[str]) -> str:
    return (x or "").strip()

def slug(s_in: str) -> str:
    return slugify(s_in.strip())

def build_slug(pattern: str, *, state_abbr: str, state_slug: str, county_slug: str, city_slug: str) -> str:
    return pattern.format(
        state_abbr=state_abbr,
        state_slug=state_slug,
        county_slug=county_slug,
        city_slug=city_slug,
    ).strip().strip("/")

def parse_templates(content: str) -> Dict[str, Dict[str, str]]:
    """
    Parses content.txt-like format. Content is passed as string.
    """
    out: Dict[str, Dict[str, str]] = {}
    cur_kind: Optional[str] = None
    cur_section: Optional[str] = None
    buf: List[str] = []

    def flush():
        nonlocal buf, cur_section, cur_kind
        if cur_kind and cur_section is not None:
            out.setdefault(cur_kind, {})[cur_section] = "\n".join(buf).strip()
        buf = []

    lines = content.splitlines()
    for line in lines:
        tag = line.strip()
        # kind open/close
        m_open = re.fullmatch(r"\[(STATE|COUNTY|CITY)\]", tag)
        m_close = re.fullmatch(r"\[/(STATE|COUNTY|CITY)\]", tag)
        if m_open:
            flush()
            cur_kind = m_open.group(1)
            cur_section = None
            continue
        if m_close:
            flush()
            cur_kind = None
            cur_section = None
            continue

        # sections
        if tag == "[SEO_TITLE]":
            flush()
            cur_section = "title"
            continue
        if tag == "[/SEO_TITLE]":
            flush()
            cur_section = None
            continue
        if tag == "[SEO_DESCRIPTION]":
            flush()
            cur_section = "description"
            continue
        if tag == "[/SEO_DESCRIPTION]":
            flush()
            cur_section = None
            continue
        if tag == "[CONTENT]":
            flush()
            cur_section = "content"
            continue
        if tag == "[/CONTENT]":
            flush()
            cur_section = None
            continue

        if cur_kind and cur_section:
            buf.append(line)

    flush()
    return out

def render_template(tpl: str, ctx: Dict[str, str]) -> str:
    if not tpl:
        return ""
    try:
        return tpl.format(**ctx)
    except KeyError:
        return tpl

def html_ul(items: List[tuple[str, str]]) -> str:
    if not items:
        return "<p>No locations available.</p>"
    return "<ul>\n" + "\n".join(
        f'<li><a href="{url}">{label}</a></li>' for url, label in items
    ) + "\n</ul>"
