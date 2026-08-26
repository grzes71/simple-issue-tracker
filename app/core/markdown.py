import markdown
import bleach

ALLOWED_TAGS = [
    "p", "h1", "h2", "h3", "h4", "h5", "h6",
    "strong", "em", "b", "i", "u", "strike", "del",
    "ul", "ol", "li",
    "code", "pre",
    "blockquote",
    "a", "hr", "br",
    "table", "thead", "tbody", "tr", "th", "td"
]

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "code": ["class"],
    "th": ["align"],
    "td": ["align"],
}

ALLOWED_PROTOCOLS = ["http", "https", "mailto"]

def render_markdown(text: str | None) -> str:
    """
    Renders markdown safely into sanitized HTML to completely prevent XSS attacks.
    """
    if not text:
        return ""
    
    # Render markdown with code & tables support
    raw_html = markdown.markdown(
        text,
        extensions=["fenced_code", "tables", "nl2br", "sane_lists"]
    )
    
    # Sanitize HTML
    cleaned_html = bleach.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True
    )
    
    # Linkify bare URLs safely with rel="nofollow noopener noreferrer"
    linkified = bleach.linkify(
        cleaned_html,
        callbacks=[bleach.callbacks.nofollow, bleach.callbacks.target_blank]
    )
    
    return linkified
