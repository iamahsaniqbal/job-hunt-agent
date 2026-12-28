"""Optional: a one-way copy of the job list in a Notion database. jobs.db stays the original."""
from . import tracker
from .config import secret
from .net import NetError, fetch_json

API = "https://api.notion.com/v1"
COLUMNS = {
    "Company": {"title": {}}, "Position": {"rich_text": {}},
    "Stage": {"select": {"options": [{"name": s} for s in tracker.STAGES if s != "New"]}},
    "Fit": {"number": {}}, "Reason": {"rich_text": {}}, "Salary": {"rich_text": {}}, "Location": {"rich_text": {}},
    "Source": {"select": {}}, "Job URL": {"url": {}}, "Found": {"date": {}}, "Applied": {"date": {}}, "Note": {"rich_text": {}},
}


def call(path, body, method="POST"):
    return fetch_json(API + path, body=body, method=method, headers={
        "Authorization": f"Bearer {secret('NOTION_TOKEN')}", "Notion-Version": "2022-06-28"})


def create_database(page_id):
    return call("/databases", {"parent": {"type": "page_id", "page_id": page_id},
                               "title": [{"text": {"content": "Job applications"}}], "properties": COLUMNS})["id"]


def properties(j):
    def words(value):
        return [{"text": {"content": value[:2000]}}] if value else []

    def day(value):
        return {"date": {"start": value} if value else None}

    return {"Company": {"title": words(j["company"])}, "Position": {"rich_text": words(j["title"])},
            "Stage": {"select": {"name": j["stage"]}}, "Fit": {"number": j["fit"]},
            "Reason": {"rich_text": words(j["reason"])}, "Salary": {"rich_text": words(j["salary"])},
            "Location": {"rich_text": words(j["location"])}, "Job URL": {"url": j["url"] or None},
            "Source": {"select": {"name": j["source"][:100]} if j["source"] else None},
            "Found": day(j["found"]), "Applied": day(j["applied"]), "Note": {"rich_text": words(j["note"])}}


def sync(cfg, db):
    """Send every job that changed since the last copy. What fails stays marked and goes next time."""
    if not cfg["notion"].get("enabled"):
        return
    for row in db.execute("SELECT * FROM jobs WHERE notion_dirty=1 AND stage<>'New'").fetchall():
        try:
            if row["notion_id"]:
                page = call(f"/pages/{row['notion_id']}", {"properties": properties(row)}, "PATCH")
            else:
                page = call("/pages", {"parent": {"database_id": secret("NOTION_DATABASE_ID")}, "properties": properties(row)})
        except NetError as e:
            print(f"  Notion copy failed, will try again next time: {e}")
            return
        with db:
            db.execute("UPDATE jobs SET notion_id=?, notion_dirty=0 WHERE id=?", (page["id"], row["id"]))
