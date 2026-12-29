"""One small HTTP helper, so the project needs nothing outside Python itself."""
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

RETRY = {429, 500, 502, 503, 504, 529}


class NetError(Exception):
    pass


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
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            with e:
                detail = e.read(500).decode("utf-8", "replace")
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
