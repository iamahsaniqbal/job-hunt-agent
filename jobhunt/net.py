"""One small HTTP helper, so the project needs nothing outside Python itself."""
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import SECRETS

RETRY = {429, 500, 502, 503, 504, 529}


class NetError(Exception):
    pass


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Keys stay with the site they are meant for: a redirect to another site is followed without our headers."""

    def redirect_request(self, request, fp, code, message, headers, address):
        new = super().redirect_request(request, fp, code, message, headers, address)
        before, after = urllib.parse.urlsplit(request.full_url), urllib.parse.urlsplit(address)
        if new and (before.scheme, before.netloc) != (after.scheme, after.netloc):
            if before.scheme == "https" and after.scheme != "https":
                raise NetError(f"{before.netloc} redirects to an address that is not secure")
            new.headers = {"User-agent": "job-hunt-agent"}
        return new


OPENER = urllib.request.build_opener(SafeRedirect)


def clean(text):
    """Without control characters: text from strangers could otherwise move the cursor or recolour the terminal."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)


def hide_secrets(text):
    """Some services repeat the key in their error message."""
    for value in sorted(filter(lambda v: len(v) > 5, SECRETS.values()), key=len, reverse=True):
        for form in (value, urllib.parse.quote(value, safe=""), urllib.parse.quote_plus(value)):
            text = text.replace(form, "***")
    return text


def fill(part, values):
    """Put values into {placeholders}, through lists and objects. One pass, so a value's own braces stay as they are."""
    if isinstance(part, str):
        return re.sub(r"\{(\w+)\}", lambda found: values.get(found[1], found[0]), part)
    if isinstance(part, dict):
        return {name: fill(value, values) for name, value in part.items()}
    return [fill(value, values) for value in part] if isinstance(part, list) else part


def fetch(url, body=None, headers=None, method=None, timeout=60, tries=3):
    """Return the response as text. `body` is sent as JSON. Errors name the host only: some URLs hold a token."""
    host = urllib.parse.urlsplit(url).netloc or "an address in your settings"
    headers = {"User-Agent": "job-hunt-agent", **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    for attempt in range(1, tries + 1):
        try:
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            with OPENER.open(request, timeout=timeout) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            with e:
                detail = clean(hide_secrets(e.read(5000).decode("utf-8", "replace")))[:500]
            if e.code not in RETRY or attempt == tries:
                raise NetError(f"{host} answered {e.code}: {detail}") from None
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 60) if wait.isdigit() else 2**attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            # A request with a body may have gone through before the connection dropped: don't repeat it.
            if data is not None or attempt == tries:
                raise NetError(f"could not reach {host}: {getattr(e, 'reason', e)}") from None
            time.sleep(2**attempt)
        except (ValueError, http.client.HTTPException) as e:
            # Python's own message would quote the address or key, so it must not be shown.
            raise NetError(f"{host}: the address or key looks mistyped, or the reply was broken ({type(e).__name__})") from None


def fetch_json(url, **kwargs):
    text = fetch(url, **kwargs)
    try:
        return json.loads(text)
    except ValueError:
        raise NetError(f"{urllib.parse.urlsplit(url).netloc} did not answer with JSON") from None
