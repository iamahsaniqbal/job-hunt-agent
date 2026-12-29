import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys

from . import connect, cv, mcp, model, notify, notion, pipeline, skills, sources, tracker
from .config import HOME, REPO, UserError, init, load, profile
from .net import clean


class CleanOutput:
    """Everything the program prints passes here, because job postings, services and models can all send control characters."""

    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        return self.stream.write(clean(text))

    def __getattr__(self, name):
        return getattr(self.stream, name)


def words(value):
    return [w.strip() for w in value.split(",") if w.strip()]


def parser():
    p = argparse.ArgumentParser(prog="job", description="Finds jobs, judges them against your profile, builds CVs and keeps track.")
    s = p.add_subparsers(dest="command", required=True, metavar="command")
    s.add_parser("init", help="create your private settings files (never overwrites)")
    s.add_parser("connect", help="connect an AI: any API, a local model, or an agent you already have")
    c = s.add_parser("feed", help="add any job site by the address of its API or RSS feed")
    c.add_argument("address", nargs="?", help="write {key} where a key belongs, if the site wants it in the address")
    c.add_argument("--header", help='how the site wants its key, like "X-Api-Key: {key}"; normally a Bearer header')
    s.add_parser("check", help="test every connection you have set up")
    s.add_parser("discover", help="find, judge, build CVs and report: the whole pipeline")
    s.add_parser("fetch", help="only read the feeds; an agent can judge the new postings")
    s.add_parser("cron", help="run this every hour; it does whatever is due")
    c = s.add_parser("list", help="show the job list")
    c.add_argument("--stage", help=", ".join(tracker.STAGES))
    c = s.add_parser("show", help="show one job with its full posting")
    c.add_argument("id", type=int)
    c = s.add_parser("add", help="add a job you found yourself")
    for name in ("company", "title"):
        c.add_argument(f"--{name}", required=True)
    for name in ("url", "location", "salary"):
        c.add_argument(f"--{name}", default="")
    c.add_argument("--text", type=argparse.FileType(encoding="utf-8"), help="file with the posting text, or - to paste it")
    c = s.add_parser("set", help="change a job's stage or store a judgement")
    c.add_argument("id", type=int)
    c.add_argument("stage", help=", ".join(tracker.STAGES))
    c.add_argument("--fit", type=int, choices=range(6))
    for name in ("reason", "note", "salary", "track"):
        c.add_argument(f"--{name}")
    c.add_argument("--have", dest="skills_have", type=words, help="skills asked for that you have, comma separated")
    c.add_argument("--missing", dest="skills_missing", type=words, help="skills asked for that you lack")
    c = s.add_parser("cv", help="build the CV for a job")
    c.add_argument("id", type=int)
    c.add_argument("--bullets", action="store_true", help="show the numbered bullet points instead")
    c.add_argument("--order", type=json.loads, help='bullet order chosen by you or an agent, like \'{"0": [2, 0, 1]}\'')
    c = s.add_parser("apply", help="start your agent to fill in applications")
    c.add_argument("ids", type=int, nargs="*", help="job numbers; leave out for the best saved jobs")
    c = s.add_parser("skills", help="which skills postings ask for")
    c.add_argument("--days", type=int, default=7)
    c = s.add_parser("notify", help="send yourself a message")
    c.add_argument("message")
    c = s.add_parser("notion-setup", help="create the Notion database inside a page you shared with your integration")
    c.add_argument("page_id")
    s.add_parser("mcp", help="run as an MCP server, for agents")
    return p


def check(cfg, db):
    """Test each part that is set up. Returns True if all of them work."""
    good = True

    def report(name, test):
        nonlocal good
        try:
            print(f"  ok      {name}: {test()}")
        except Exception as e:
            good = False
            print(f"  PROBLEM {name}: {e}")

    def feeds():
        jobs, errors = sources.fetch_all(cfg)
        if errors:
            raise UserError(str(errors))
        return f"{len(jobs)} postings, {sum(sources.wanted(j, cfg['search']) for j in jobs)} match your titles"

    def channels():
        sent, problems = notify.send(cfg, "Job hunt: test message. Notifications work.")
        if not sent:
            raise UserError("; ".join(problems))
        return f"sent by {sent}" + (f" (after trying {'; '.join(problems)})" if problems else "")

    def notion_access():
        pages = notion.call(f"/databases/{notion.secret('NOTION_DATABASE_ID')}", None, "GET")["properties"]
        lacking = notion.COLUMNS.keys() - pages.keys()
        if lacking:
            raise UserError(f"the database has no column called {', '.join(sorted(lacking))}")
        return "database found"

    report("profile", lambda: f"{len(profile().split())} words" if "Alex Example" not in profile()
           else (_ for _ in ()).throw(UserError("profile.md still describes Alex Example; write your own")))
    report("job feeds", feeds)
    if model.configured(cfg):
        report("model", lambda: "answered " + repr(model.ask(cfg, "Reply with the single word: ready").strip()[:40]))
    else:
        print("  -       model: none yet. Run ./job connect, or let your agent judge the postings")
    for track in cfg["cv"].get("tracks", {}) if cfg["cv"].get("enabled", True) else []:
        sample = {"id": 0, "company": "check", "title": track, "track": track, "description": ""}
        report(f"CV '{track}'", lambda: cv.build(cfg, sample, {}))
    report("notifications", channels) if cfg["notify"].get("channels") else print("  -       notifications: none set up")
    report("Notion", notion_access) if cfg["notion"].get("enabled") else print("  -       Notion: off")
    return good


def run(args):
    if args.command == "init":
        made = init()
        print("Created " + ", ".join(made) if made else "Everything is already there.")
        print("Next: write about yourself in profile.md, set your search in config.toml, then run ./job connect")
        return
    if args.command == "mcp":
        return mcp.serve()
    cfg, db = load(), tracker.connect()
    if args.command == "connect":
        return connect.run(cfg)
    if args.command == "feed":
        return connect.add_feed(cfg, args.address, args.header)
    if args.command == "check":
        return 0 if check(cfg, db) else 1
    if args.command == "discover":
        pipeline.discover(cfg, db)
    elif args.command == "fetch":
        pipeline.fetch(cfg, db)
    elif args.command == "cron":
        pipeline.cron(cfg, db)
    elif args.command == "list":
        for j in tracker.rows(db, args.stage):
            fit = "-" if j["fit"] is None else j["fit"]
            print(f"[{j['id']}] {fit}/5  {j['stage']:<12}  {j['title']} at {j['company']} ({j['location'][:40]})")
    elif args.command == "show":
        for name, value in tracker.get(db, args.id).items():
            if value not in (None, "", "[]") and name not in ("key", "notion_id", "notion_dirty"):
                print(f"{name}: {value}")
    elif args.command == "add":
        j = {"company": args.company, "title": args.title, "url": args.url, "location": args.location, "salary": args.salary,
             "source": "Added by hand", "description": args.text.read() if args.text else ""}
        if tracker.seen(db, j):
            raise UserError("This job is already on the list")
        job_id = tracker.add(db, j)
        if model.configured(cfg) and j["description"]:
            verdict = model.judge(cfg, profile(), tracker.get(db, job_id))
            tracker.update(db, job_id, **verdict)
            print(f"[{job_id}] {verdict['stage']}, {verdict['fit']}/5: {verdict['reason']}")
            notion.sync(cfg, db)
        else:
            print(f"[{job_id}] added as New")
    elif args.command == "set":
        names = ("stage", "fit", "reason", "note", "salary", "track", "skills_have", "skills_missing")
        tracker.update(db, args.id, **{n: getattr(args, n) for n in names if getattr(args, n) is not None})
        print(f"[{args.id}] is now {tracker.get(db, args.id)['stage']}")
        notion.sync(cfg, db)
    elif args.command == "cv":
        j = tracker.get(db, args.id)
        if args.bullets:
            tex = (cv.track_dir(cfg, j["track"]) / "resume_content.tex").read_text(encoding="utf-8")
            for n, part in enumerate(cv.bullets(tex)):
                for i, bullet in enumerate(part):
                    print(f"list {n}, bullet {i}: {bullet.strip()}")
        else:
            print(pipeline.make_cv(cfg, db, j, args.order))
    elif args.command == "apply":
        command = shlex.split(cfg["agent"].get("command", ""))
        if not command:
            raise UserError('Set command under [agent] in config.toml, for example: command = "claude"')
        which = f"jobs {', '.join(map(str, args.ids))}" if args.ids else "the best-fitting jobs in the Saved stage"
        prompt = f"Read AGENTS.md and {HOME / 'profile.md'}, then follow the 'Apply' section of AGENTS.md for {which}."
        program = shutil.which(command[0])
        if not program:
            raise UserError(f"Command not found: {command[0]}")
        return subprocess.call([program, *command[1:], prompt], cwd=REPO)
    elif args.command == "skills":
        print(skills.report(db, args.days))
    elif args.command == "notify":
        sent, problems = notify.send(cfg, args.message)
        if not sent:
            raise UserError("Not sent. " + ("; ".join(problems) or "Set channels under [notify] in config.toml"))
        print(f"Sent by {sent}")
    elif args.command == "notion-setup":
        print("Add this line to .env, then set enabled = true under [notion]:")
        print(f"NOTION_DATABASE_ID={notion.create_database(args.page_id)}")


def main():
    """Run one command; problems the user can fix come out as one line."""
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8", errors="replace")  # Windows would otherwise trip over names like "Łódź"
    os.environ["PYTHON_COLORS"] = "0"  # Python's own colours are control characters too
    sys.stdout, sys.stderr = CleanOutput(sys.stdout), CleanOutput(sys.stderr)
    try:
        sys.exit(run(parser().parse_args()))
    except pipeline.FAILURES as e:
        sys.exit(f"Problem: {e}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("Stopped.")
