"""Job feeds the user adds by address: any API that answers with JSON, or any RSS feed. Finds the fields by itself."""
import html
import json
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

from .config import UserError, secret
from .net import fetch, fill

# What job APIs call each field, most telling name first. A feed can override any of them in config.toml.
NAMES = {
    "title": "jobTitle job_title title position role name",
    "company": "company_name companyName company employer_name employerName employer organization hiringOrganization",
    "link": "url link job_url jobUrl job_apply_link apply_url applyUrl redirect_url absolute_url hostedUrl refs guid",
    "location": "location locations jobGeo job_location jobLocation candidate_required_location region city job_city country",
    "salary": "salary salary_range salaryRange compensation",
    "posted": "pubDate publication_date date_posted datePosted published_at published posted_at posted created_at createdAt created first_published date updated_at",
    "description": "jobDescription job_description description contents content body summary",
}


def plain(value):
    """The text inside a value: many APIs wrap a company or a place in an object or a list."""
    if isinstance(value, dict):
        inside = next((value[k] for k in ("display_name", "name", "title", "landing_page", "text") if value.get(k)), "")
        return plain(inside)
    if isinstance(value, list):
        return ", ".join(filter(None, map(plain, value)))
    return "" if value is None or isinstance(value, bool) else html.unescape(str(value)).strip()


def walk(value, path):
    for step in path.split("."):
        value = value[int(step)] if isinstance(value, list) else value[step]
    return value


def lists(value):
    """Every list of objects anywhere in a reply."""
    if isinstance(value, list) and any(isinstance(v, dict) for v in value):
        yield [v for v in value if isinstance(v, dict)]
    for child in value.values() if isinstance(value, dict) else value if isinstance(value, list) else []:
        yield from lists(child)


def field(row, name, feed):
    if feed.get(name):
        try:
            return plain(walk(row, feed[name]))
        except (KeyError, IndexError, ValueError, TypeError):
            return ""
    lower = {key.lower(): value for key, value in row.items()}
    return next(filter(None, (plain(lower.get(n.lower())) for n in NAMES[name].split())), "")


def rows(text, feed):
    text = text.lstrip()
    if text.startswith("<"):
        try:
            tree = ET.fromstring(text)
        except ET.ParseError:
            try:  # many feeds forget to write "&" as "&amp;"
                tree = ET.fromstring(re.sub(r"&(?!#?\w+;)", "&amp;", text))
            except ET.ParseError:
                raise UserError("the address answers with a web page, not with a job API or an RSS feed") from None
        return [{tag.tag.rpartition("}")[2]: tag.text for tag in item} for item in tree.iter("item")]
    try:
        reply = json.loads(text)
    except ValueError:
        raise UserError("the address answers with neither JSON nor RSS") from None
    if "jobs" in feed:
        try:
            return walk(reply, feed["jobs"]) if feed["jobs"] else reply
        except (KeyError, IndexError, ValueError, TypeError):
            raise UserError(f"there is nothing at jobs = \"{feed['jobs']}\" in the reply") from None

    def looks_like_jobs(found):
        return sum(bool(field(r, "title", feed) and field(r, "link", feed)) for r in found)

    return max(lists(reply), key=looks_like_jobs, default=[])


def read(feed):
    """The postings of one feed, as plain dictionaries."""
    values = {"key": secret(feed["api_key_env"]) if feed.get("api_key_env") else ""}
    found = []
    for row in rows(fetch(fill(feed["url"], values), headers=fill(feed.get("headers", {}), values)), feed):
        j = {name: field(row, name, feed) for name in NAMES}
        if not j["company"]:  # RSS feeds often write "Job title at Company"
            title, at, company = j["title"].rpartition(" at ")
            j |= {"title": title, "company": company} if at else {"company": f"unknown, from {feed['name']}"}
        if j["title"] and re.match(r"https?://", j["link"]):
            found.append(j)
    if not found:
        raise UserError("no jobs with a title and a link were found in the reply; see 'Add any job site' in docs/GUIDE.md")
    return found


def name_of(address):
    return urlsplit(address).netloc.rpartition("@")[2].removeprefix("www.").removeprefix("api.")
