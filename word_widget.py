"""Render vocabulary cards for the web application."""

from html import escape
from pathlib import PurePosixPath
from urllib.parse import quote, urlsplit


def _text(value):
    return escape(str(value) if value is not None else "", quote=True)


def _media_html(value, word):
    if not isinstance(value, str) or not value:
        return ""
    path = value.replace("\\", "/")
    try:
        parsed = urlsplit(path)
        if parsed.scheme.lower() in ("http", "https") and parsed.hostname:
            url = path
            media_path = parsed.path
        elif not parsed.scheme and not parsed.netloc:
            parts = path.split("/")
            if parts[0].lower() not in ("media", "audio") or any(
                part in (".", "..") for part in parts
            ):
                return '<p class="error">Unsupported media location.</p>'
            url = "/" + "/".join(quote(part, safe="") for part in parts)
            media_path = path
        else:
            return '<p class="error">Unsupported media location.</p>'
    except ValueError:
        return '<p class="error">Invalid media location.</p>'

    if parsed.hostname and parsed.hostname.lower() == "drive.google.com":
        from video_play import _drive_direct_link

        direct = _drive_direct_link(url)
        if direct:
            return (
                f'<video src="{_text(direct)}" aria-label="Video for {_text(word)}" controls preload="none"></video>'
                f'<a href="{_text(url)}" target="_blank" rel="noopener noreferrer">Open Google Drive link</a>'
            )

    extension = PurePosixPath(media_path).suffix.lower()
    safe_url = _text(url)
    if extension in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg"):
        return f'<img src="{safe_url}" alt="Illustration for {_text(word)}" loading="lazy">'
    if extension in (".mp4", ".webm", ".ogg"):
        return f'<video src="{safe_url}" aria-label="Video for {_text(word)}" controls preload="none"></video>'
    if extension in (".mp3", ".wav", ".m4a"):
        return f'<audio src="{safe_url}" aria-label="Audio for {_text(word)}" controls preload="none"></audio>'
    return f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">Open media</a>'


def create_word_widget(entry: dict, editable_expressions=True, current_level=None) -> str:
    """Return an escaped HTML card; browser code supplies audio and edit actions."""
    word = entry["word"]
    parts = [
        '<article><div class="card-heading"><h2>',
        f'<span class="field-label">Word:</span> {_text(word)}</h2>',
        '<span data-widget-audio="word"></span>',
    ]
    if entry.get("category"):
        parts.append(f'<p><strong class="field-label">Category:</strong> {_text(entry["category"])}</p>')
    parts.append("</div>")
    parts.append(_media_html(entry.get("media") or entry.get("video"), word))
    if entry.get("meaning"):
        parts.append(f'<p><strong class="field-label">Meaning:</strong> {_text(entry["meaning"])}</p>')
    if entry.get("phrase"):
        parts.append(f'<p><strong class="field-label">Phrase:</strong> {_text(entry["phrase"])}</p>')
        parts.append('<span data-widget-audio="phrase"></span>')

    expressions = entry.get("expressions")
    if isinstance(expressions, list) and expressions:
        parts.append('<p><strong class="field-label">Expressions:</strong></p><ul>')
        parts.extend(f"<li>{_text(expression)}</li>" for expression in expressions)
        parts.append("</ul>")
    if editable_expressions and str(current_level) not in ("learned", "mailed"):
        parts.append('<button type="button" data-widget-edit>Edit word</button>')
    parts.append("</article>")
    return "".join(parts)
