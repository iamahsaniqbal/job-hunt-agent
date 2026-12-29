"""Job feeds that are public and meant to be read by programs. No logins and no scraping."""
import html
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlencode

from . import feeds
from .net import clean, fetch, fetch_json


def text(markup):
    markup = re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", html.unescape(markup or ""))
    plain = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0]+", " ", plain)).strip()


def day(value):
    """Any feed's date (ISO, RFC 822, or epoch in seconds or milliseconds) as YYYY-MM-DD, or ''."""
    try:
        if str(value).isdigit():
            seconds = int(value) / (1000 if int(value) > 10**11 else 1)
            return datetime.fromtimestamp(seconds, timezone.utc).date().isoformat()
        if re.match(r"\d{4}-\d\d-\d\d", str(value)):
            return str(value)[:10]
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return ""


def job(source, company, title, url, location="", salary="", posted="", description=""):
    found = {"source": source, "company": (company or "").strip(), "title": (title or "").strip(), "url": url or "",
             "location": location or "", "salary": salary or "", "posted": day(posted), "description": text(description)}
    return {name: clean(value) for name, value in found.items()}


def himalayas(query, opts):
    params = {"q": query, "sort": "recent"}
    if opts.get("country"):
        params["country"] = opts["country"]
    if opts.get("seniority"):
        params["seniority"] = opts["seniority"]
    found = []
    for j in fetch_json("https://himalayas.app/jobs/api/search?" + urlencode(params))["jobs"]:
        low, high = j.get("minSalary"), j.get("maxSalary")
        pay = f"{j.get('currency', '')} {low or '?'} - {high or '?'} {j.get('salaryPeriod', '')}".strip() if low or high else ""
        where = ", ".join(j.get("locationRestrictions") or []) or "Worldwide (as claimed by the listing)"
        found.append(job("Himalayas", j["companyName"], j["title"], j["guid"], where, pay, j.get("pubDate"), j.get("description")))
    return found


def remotive(_, opts):
    # Remotive asks for at most four reads a day, and for a link back and a credit when its jobs are shown.
    return [job("Remotive", j["company_name"], j["title"], j["url"], j.get("candidate_required_location"),
                j.get("salary"), j.get("publication_date"), j.get("description"))
            for j in fetch_json("https://remotive.com/api/remote-jobs")["jobs"]]


def weworkremotely(category, opts):
    found = []
    for item in ET.fromstring(fetch(f"https://weworkremotely.com/categories/{quote(category)}.rss")).iter("item"):
        company, _, title = item.findtext("title", "").partition(": ")
        found.append(job("WeWorkRemotely", company, title or company, item.findtext("guid"), item.findtext("region"),
                         "", item.findtext("pubDate"), item.findtext("description")))
    return found


def greenhouse(company, opts):
    data = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{quote(company)}/jobs?content=true")
    return [job("Greenhouse", j.get("company_name") or company, j["title"], j["absolute_url"],
                (j.get("location") or {}).get("name"), "", j.get("first_published") or j.get("updated_at"), j.get("content"))
            for j in data["jobs"]]


def lever(company, opts):
    found = []
    for j in fetch_json(f"https://api.lever.co/v0/postings/{quote(company)}?mode=json"):
        lists = "".join(f"<p>{part.get('text', '')}</p>{part.get('content', '')}" for part in j.get("lists") or [])
        found.append(job("Lever", company, j["text"], j["hostedUrl"], (j.get("categories") or {}).get("location"), "",
                         j.get("createdAt"), f"{j.get('description', '')}{lists}{j.get('additional', '')}"))
    return found


FEEDS = {"himalayas": himalayas, "remotive": remotive, "weworkremotely": weworkremotely,
         "greenhouse": greenhouse, "lever": lever}


def added(feed, _):
    return [job(feed["name"], j["company"], j["title"], j["link"], j["location"], j["salary"], j["posted"], j["description"])
            for j in feeds.read(feed)]


def fetch_all(cfg):
    """Read every feed in [sources] and [[feeds]]. Returns (jobs, {feed: error}); one broken feed never stops the others."""
    tasks = []
    for name, value in cfg["sources"].items():
        if name in FEEDS and value:
            tasks += [(f"{name} {q}".strip(), FEEDS[name], q) for q in (value if isinstance(value, list) else [""])]
    tasks += [(feed.get("name", "a feed without a name"), added, feed) for feed in cfg.get("feeds", [])]

    def read(task):
        try:
            return task[1](task[2], cfg.get("himalayas", {})), None
        except Exception as e:  # a feed can change shape at any time: report it and carry on
            return [], f"{type(e).__name__}: {e}"

    jobs, errors = [], {}
    with ThreadPoolExecutor(8) as pool:
        for (name, _, _), (found, error) in zip(tasks, pool.map(read, tasks)):
            jobs += found
            if error:
                errors[name] = error
    return jobs, errors


def has_words(phrase, title):
    """True if every word of the phrase is in the title, in any order: 'it support' matches 'Support Engineer, IT'."""
    return all(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", title, re.I) for w in phrase.split())


def wanted(j, search):
    """The cheap filter that runs before any model is asked: title words and age."""
    titles = search.get("titles", [])
    if titles and not any(has_words(t, j["title"]) for t in titles):
        return False
    if any(has_words(t, j["title"]) for t in search.get("exclude_titles", [])):
        return False
    oldest = (datetime.now(timezone.utc) - timedelta(days=search.get("max_age_days", 60))).date().isoformat()
    return not j["posted"] or j["posted"] >= oldest
