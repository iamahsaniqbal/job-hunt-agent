"""The scheduled work: find postings, judge them, build CVs, report."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from . import cv, model, notify, notion, skills, sources, tracker
from .config import HOME, UserError, profile
from .net import NetError

FAILURES = (UserError, NetError, model.ModelError)


def fetch(cfg, db):
    """Read the feeds and store unseen postings as New. Returns (how many, feeds that have now failed twice running)."""
    jobs, errors = sources.fetch_all(cfg)
    added = 0
    for j in jobs:
        if j["company"] and j["title"] and sources.wanted(j, cfg["search"]) and not tracker.seen(db, j):
            tracker.add(db, j)
            added += 1
    broken = []
    for row in db.execute("SELECT key FROM state WHERE key LIKE 'failed:%'").fetchall():
        if row["key"].removeprefix("failed:") not in errors:
            tracker.state(db, row["key"], 0)
    for feed, error in errors.items():
        print(f"  {feed} could not be read: {error}")
        count = int(tracker.state(db, f"failed:{feed}") or 0) + 1
        tracker.state(db, f"failed:{feed}", count)
        if count == 2:
            broken.append(feed)
    print(f"Read {len(jobs)} postings, {added} new ones match your search.")
    return added, broken


def score(cfg, db):
    """Judge the New postings with the model. Returns (saved jobs, problems). Unjudged ones stay New for next time."""
    new = sorted(tracker.rows(db, "New"), key=lambda j: j["posted"], reverse=True)
    batch = new[:cfg["search"].get("max_judged_per_run", 25)]
    me = profile()

    def judge(j):
        try:
            return model.judge(cfg, me, j)
        except (NetError, model.ModelError) as e:
            return str(e)

    with ThreadPoolExecutor(4) as pool:
        verdicts = list(pool.map(judge, batch))
    saved, problems = [], []
    for j, verdict in zip(batch, verdicts):
        if isinstance(verdict, str):
            problems.append(verdict)
            continue
        tracker.update(db, j["id"], **verdict)
        if verdict["stage"] == "Saved":
            saved.append(tracker.get(db, j["id"]))
    for problem in sorted(set(problems)):
        print(f"  the model failed on {problems.count(problem)} posting(s): {problem}")
    print(f"Judged {len(batch) - len(problems)} postings, saved {len(saved)}. {len(new) - len(batch) + len(problems)} left for next time.")
    if batch and len(problems) == len(batch):
        raise model.ModelError(f"the model could not judge any posting: {problems[0]}")
    return saved, problems


def make_cv(cfg, db, j, order=None):
    path = cv.build(cfg, j, order)
    tracker.update(db, j["id"], cv=str(path))
    return path


def discover(cfg, db):
    added, broken = fetch(cfg, db)
    news = [f"{feed} has failed twice in a row" for feed in broken]
    if not model.configured(cfg):
        print("No model is set up, so the new postings wait for your agent: ./job list --stage New")
        if added:
            news.insert(0, f"{added} new posting(s) are waiting for your agent to judge them")
    else:
        saved, _ = score(cfg, db)
        failed = 0
        for j in saved if cfg["cv"].get("enabled", True) else []:
            try:
                make_cv(cfg, db, j)
            except FAILURES as e:
                failed += 1
                print(f"  no CV for job {j['id']}: {e}")
        saved.sort(key=lambda j: -j["fit"])
        for j in saved:
            print(f"  [{j['id']}] {j['fit']}/5  {j['title']} at {j['company']}: {j['reason']}")
        if saved:
            best = saved[0]
            news.insert(0, f"{len(saved)} new job(s) saved, best {best['fit']}/5: {best['title']} at {best['company']}")
        if failed:
            news.append(f"{failed} CV(s) could not be built")
    notion.sync(cfg, db)
    if news:
        notify.send_or_keep(cfg, db, "Job hunt: " + ". ".join(news) + ".")


def due(db, name, hours, first_run):
    """True if `hours` have passed since the last success. `first_run` is the answer when it has never run."""
    last = tracker.state(db, f"last:{name}")
    if last is None:
        if not first_run:
            tracker.state(db, f"last:{name}", datetime.now().isoformat())
        return first_run
    return datetime.now() - datetime.fromisoformat(last) >= timedelta(hours=hours)


def cron(cfg, db):
    """Run hourly. Does only what is due, so a computer that was asleep catches up by itself."""
    lock = HOME / ".cron.lock"
    if lock.exists() and time.time() - lock.stat().st_mtime > 3 * 3600:
        lock.unlink()  # left behind by a run that was killed
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        print("Another run is still going.")
        return
    try:
        notify.flush(cfg, db)
        plan = cfg["schedule"]
        if due(db, "discover", plan.get("discover_every_hours", 8), first_run=True):
            print(f"{datetime.now():%Y-%m-%d %H:%M} looking for jobs")
            try:
                discover(cfg, db)
                tracker.state(db, "last:discover", datetime.now().isoformat())
            except Exception as e:
                # Tell the user once a day, not every hour.
                if due(db, "failure-notice", 24, first_run=True):
                    notify.send_or_keep(cfg, db, f"Job hunt: the scheduled search failed. {e}")
                    tracker.state(db, "last:failure-notice", datetime.now().isoformat())
                raise
        for name, days in (("weekly", 7), ("monthly", 30)):
            if plan.get(f"{name}_skills") and due(db, name, days * 24, first_run=False):
                notify.send_or_keep(cfg, db, skills.report(db, days))
                tracker.state(db, f"last:{name}", datetime.now().isoformat())
    finally:
        lock.unlink(missing_ok=True)
