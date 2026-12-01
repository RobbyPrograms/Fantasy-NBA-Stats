"""Optional ntfy.sh push notification."""

from __future__ import annotations

import urllib.error
import urllib.request


def send_ntfy(topic: str | None, title: str, message: str) -> None:
    if not topic:
        return
    url = f"https://ntfy.sh/{topic}"
    data = message.encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Title": title,
            "Content-Type": "text/plain; charset=utf-8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
        print(f"[ntfy] Sent notification to topic {topic!r}")
    except urllib.error.URLError as exc:
        print(f"[ntfy] Failed to send notification: {exc}")