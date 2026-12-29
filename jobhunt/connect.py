"""./job connect and ./job feed: connect an AI or a job site. Both test it first, then write config.toml and .env."""
import getpass
import hashlib
import json
import re
import sys
import tomllib
from urllib.parse import urlsplit

from . import config, feeds, model, sources
from .config import HOME, UserError
from .net import NetError, fetch_json

# Shown name, provider, address or command, and what its key is called in .env ("" = needs no key)
SERVICES = [
    ("OpenAI", "openai", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    ("Claude (Anthropic)", "anthropic", "https://api.anthropic.com", "ANTHROPIC_API_KEY"),
    ("Google Gemini", "openai", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    ("OpenRouter: hundreds of models, one key", "openai", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    ("Groq", "openai", "https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    ("DeepSeek", "openai", "https://api.deepseek.com", "DEEPSEEK_API_KEY"),
    ("Mistral", "openai", "https://api.mistral.ai/v1", "MISTRAL_API_KEY"),
    ("xAI", "openai", "https://api.x.ai/v1", "XAI_API_KEY"),
    ("Together AI", "openai", "https://api.together.xyz/v1", "TOGETHER_API_KEY"),
    ("Ollama, on this computer: no key", "openai", "http://localhost:11434/v1", ""),
    ("LM Studio, on this computer: no key", "openai", "http://localhost:1234/v1", ""),
    ("Claude Code: no key", "command", 'claude -p --safe-mode --tools ""', ""),
    # Both agents run with their tools off, because job postings are written by strangers.
    ("Codex: no key", "command", "codex exec --sandbox read-only --skip-git-repo-check --ignore-user-config --disable shell_tool"
     " --disable unified_exec --disable apps --disable plugins -c web_search=disabled -", ""),
    ("Any other API: paste its address", "openai", "", ""),
]
SETTINGS = ("provider", "base_url", "model", "api_key_env", "command", "url", "headers", "body", "answer")


def key_name_for(address):
    """A name of its own for each address, so a saved key is never sent to a different service.

    The readable part alone is not enough: api.example.com and api-example.com would look the same.
    """
    parts = urlsplit(address.lower())
    host = parts.netloc.rpartition("@")[2]
    mark = hashlib.sha256(f"{parts.scheme}://{host}".encode()).hexdigest()[:12]
    return re.sub(r"\W+", "_", f"{host}_{mark}_key", flags=re.ASCII).upper()


def ask_key(name, optional):
    saved = " (Enter keeps the saved one)" if config.SECRETS.get(name) else " (Enter if it needs none)" if optional else ""
    prompt = f"Paste the API key{saved}. It stays hidden: "
    return (getpass.getpass(prompt) if sys.stdin.isatty() else input(prompt)).strip()


def ask_address(typed=None):
    address = (typed or input("Address (starts with https://): ")).strip()
    if not re.match(r"https?://[^\s/]+", address):
        raise UserError("That is not a web address. It should look like https://api.example.com/v1")
    return address


def list_models(settings, key):
    if settings["provider"] == "anthropic":
        url, headers = settings["base_url"] + "/v1/models?limit=1000", {"x-api-key": key, "anthropic-version": model.ANTHROPIC_VERSION}
    else:
        url, headers = settings["base_url"] + "/models", {"Authorization": f"Bearer {key}"} if key else {}
    return sorted(entry["id"] for entry in fetch_json(url, headers=headers, timeout=20)["data"])


def choose_model(names):
    def show(some):
        print("".join(f"  {n}\n" for n in some[:30]) + (f"  ...and {len(some) - 30} more" if len(some) > 30 else ""))

    if names:
        show(names)
    while True:
        text = input("Model name" + (", or part of it to search: " if names else ": ")).strip()
        hits = [n for n in names if text.lower() in n.lower()]
        if not text:
            continue
        if text in names or not names:
            return text
        if len(hits) == 1:
            print(f"  Using {hits[0]}")
            return hits[0]
        if hits:
            show(hits)
        elif input(f"  {text} is not on their list. Use it anyway? [y/N] ").strip().lower() == "y":
            return text


def with_model(text, settings):
    """config.toml with a new [model]. Old active settings there become comments; everything else stays as it was."""
    before, header, after = re.split(r"(?m)^(\[model\][^\n]*\n)", text, maxsplit=1) if re.search(r"(?m)^\[model\]", text) else (text + "\n", "[model]\n", "")
    end = re.search(r"(?m)^\[", after)
    section, rest = (after[:end.start()], after[end.start():]) if end else (after, "")
    section = re.sub(rf"(?m)^(?=(?:{'|'.join(SETTINGS)})\s*=)", "# ", section)
    new = before + header + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in settings.items()) + section + rest
    try:
        old, parsed = tomllib.loads(text), tomllib.loads(new)
        if {**old, "model": 0} == {**parsed, "model": 0} and settings.items() <= parsed["model"].items():
            return new
    except tomllib.TOMLDecodeError:
        pass
    raise UserError("config.toml could not be changed safely. Put this under [model] yourself:\n"
                    + "\n".join(f"{k} = {json.dumps(v)}" for k, v in settings.items()))


def save_key(name, key):
    path = HOME / ".env"
    if not path.exists():
        path.touch(0o600)
    text = path.read_text(encoding="utf-8")
    line = f"{name}={key}"
    if re.search(rf"(?m)^{name}=", text):
        text = re.sub(rf"(?m)^{name}=.*$", lambda _: line, text)
    else:
        text = text.rstrip("\n") + f"\n{line}\n"
    path.write_text(text, encoding="utf-8")


def run(cfg):
    print("Which AI should read the job postings?\n")
    for n, service in enumerate(SERVICES, 1):
        print(f"  {n:>2}  {service[0]}")
    choice = input("\nNumber: ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(SERVICES):
        raise UserError(f"Type a number from 1 to {len(SERVICES)}")
    _, provider, address, key_name = SERVICES[int(choice) - 1]

    key = ""
    if provider == "command":
        attempts = [{"provider": provider, "command": address}]
    else:
        unknown = not address
        if unknown:
            address = re.sub(r"/(chat/completions|messages|models)?/*$", "", ask_address())
            key_name = key_name_for(address)
        if key_name:
            key = ask_key(key_name, optional=unknown)
            if key:
                config.SECRETS[key_name] = key
        settings = {"provider": provider, "base_url": address}
        try:
            names = list_models(settings, config.SECRETS.get(key_name, ""))
        except (NetError, KeyError, TypeError) as e:
            print(f"  Their list of models could not be read ({e}), so type the name yourself.")
            names = []
        settings["model"] = choose_model(names)
        if config.SECRETS.get(key_name):
            settings["api_key_env"] = key_name
        attempts = [settings]
        if unknown:  # it may speak Anthropic's format instead
            attempts.append({**settings, "provider": "anthropic", "base_url": address.removesuffix("/v1")})

    problems = []
    for settings in attempts:
        print("Testing...")
        try:
            answer = model.ask({**cfg, "model": settings}, "Reply with the single word: ready")
            break
        except (NetError, model.ModelError, UserError) as e:
            problems.append(str(e))
    else:
        hint = "\nIf this API has a format of its own, see 'An API with its own format' in docs/GUIDE.md." if len(attempts) > 1 else ""
        raise UserError("It did not work, so nothing was saved.\n  " + "\n  ".join(problems) + hint)

    path = HOME / "config.toml"
    path.write_text(with_model(path.read_text(encoding="utf-8"), settings), encoding="utf-8")
    if key:
        save_key(key_name, key)
    print(f"It answered: {answer.strip()[:60]}\nSaved. Next: ./job discover")


def add_feed(cfg, address=None, header=None):
    """Add a job site by the address of its API or RSS feed."""
    address = ask_address(address)
    taken = [f.get("name") for f in cfg.get("feeds", [])]
    name = base = feeds.name_of(address)
    while name in taken:
        name = f"{base} {taken.index(name) + 2}"
    feed = {"name": name, "url": address}
    if any(f.get("url") == address for f in cfg.get("feeds", [])):
        raise UserError("This feed is already in config.toml")
    key_name = key_name_for(address)
    key = ask_key(key_name, optional=True)
    if key:
        config.SECRETS[key_name] = key
    if config.SECRETS.get(key_name):
        feed["api_key_env"] = key_name
        if "{key}" not in address:  # the key travels in a header unless the address has a place for it
            name, colon, value = (header or "Authorization: Bearer {key}").partition(":")
            if not colon or "{key}" not in value:
                raise UserError('The header should look like this: "X-Api-Key: {key}"')
            feed["headers"] = {name.strip(): value.strip()}
    try:
        found = sources.added(feed, None)
    except (NetError, UserError) as e:
        raise UserError(f"It did not work, so nothing was saved: {e}") from None

    print(f"\nFound {len(found)} jobs. The first one:")
    for name in ("title", "company", "location", "salary", "posted", "url", "description"):
        print(f"  {name:<12} {found[0][name][:90].replace(chr(10), ' ') or '(nothing)'}")
    print(f"{sum(sources.wanted(j, cfg['search']) for j in found)} of them match your titles.")
    if input("Does this look right? [Y/n] ").strip().lower() in ("n", "no"):
        print("Nothing was saved. To name the fields yourself, see 'Add any job site' in docs/GUIDE.md.")
        return
    headers = feed.pop("headers", None)
    block = "\n[[feeds]]\n" + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in feed.items())
    if headers:
        block += "headers = { " + ", ".join(f"{json.dumps(k)} = {json.dumps(v)}" for k, v in headers.items()) + " }\n"
    path = HOME / "config.toml"
    new = path.read_text(encoding="utf-8").rstrip("\n") + "\n" + block
    tomllib.loads(new)
    path.write_text(new, encoding="utf-8")
    if key:
        save_key(key_name, key)
    print("Saved. ./job discover reads it from now on.")
