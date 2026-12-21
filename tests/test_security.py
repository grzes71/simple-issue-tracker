import pytest
from app.core.markdown import render_markdown

def test_markdown_xss_protection():
    # 1. Script tag injection
    malicious_1 = "<script>alert('XSS')</script>Hello **World**"
    sanitized_1 = render_markdown(malicious_1)
    assert "<script>" not in sanitized_1
    assert "alert('XSS')" in sanitized_1 or "alert" in sanitized_1
    assert "<strong>World</strong>" in sanitized_1

    # 2. Img onerror injection
    malicious_2 = "<img src=x onerror=alert('hack')>Test"
    sanitized_2 = render_markdown(malicious_2)
    # The tag must not survive as markup; bleach may keep it as escaped text,
    # which is harmless (e.g. "&lt;img src=x onerror=...&gt;").
    assert "<img" not in sanitized_2

    # 3. Javascript: link protocol
    malicious_3 = "[Click me](javascript:alert(1))"
    sanitized_3 = render_markdown(malicious_3)
    assert "javascript:" not in sanitized_3

    # 4. Safe links get rel="nofollow noopener" and target="_blank"
    safe_link = "[Google](https://google.com)"
    rendered = render_markdown(safe_link)
    assert 'href="https://google.com"' in rendered
    assert 'rel="nofollow' in rendered
