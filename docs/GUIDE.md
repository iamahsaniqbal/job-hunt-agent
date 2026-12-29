# Guide

1. [Install](#1-install)
2. [Tell it about you](#2-tell-it-about-you)
3. [Connect a model](#3-connect-a-model)
4. [Connect an agent](#4-connect-an-agent)
5. [Let the agent apply](#5-let-the-agent-apply)
6. [Use your own CV](#6-use-your-own-cv)
7. [Alerts](#7-alerts)
8. [Notion](#8-notion)
9. [Run it by itself](#9-run-it-by-itself)
10. [Daily use](#10-daily-use)
11. [When something does not work](#11-when-something-does-not-work)

## 1. Install

You need Python 3.11 or newer (`python3 --version`).

```bash
git clone https://github.com/iamahsaniqbal/job-hunt-agent
cd job-hunt-agent
./job init
```

On Windows, write `python job` wherever this guide says `./job`.

LaTeX is optional. You need it only if you want a CV per job; see [step 6](#6-use-your-own-cv).

## 2. Tell it about you

`./job init` made two files for you. Neither is ever uploaded to GitHub.

- **`profile.md`** is what the AI knows about you. Replace Alex Example with yourself. Be exact: what is not written there
  counts as "no". The last part holds your answers for application forms.
- **`config.toml`** holds the search: job titles, years of experience, feeds. To follow a company, take the name from its
  careers address (`job-boards.greenhouse.io/`**`name`** or `jobs.lever.co/`**`name`**) and add it to `greenhouse` or `lever`.

You can also open the folder in your agent and say: *"Interview me and fill in profile.md and config.toml."*

### Add any job site

Any site with a job API or an RSS feed can be added by its address. No code is needed:

```bash
./job feed "https://www.arbeitnow.com/api/job-board-api"
```

It reads the address, works out which field is the title, the company and so on, shows you the first job, and saves the feed
once you say that it looks right. Put the address in quotes. If the site gave you a key, paste it when asked:

- The key is normally sent as `Authorization: Bearer <key>`.
- Another header: `./job feed "https://..." --header "X-Api-Key: {key}"`
- In the address itself: `./job feed "https://...?app_key={key}"`. Write `{key}` like that, and paste the real key when asked.

If it picks the wrong field, name it yourself in `config.toml`. Every line except `name` and `url` is optional:

```toml
[[feeds]]
name = "My job site"
url = "https://api.example.com/search?q=support"
jobs = "data.results"            # where the list of jobs is in the reply
title = "position.title"
company = "employer.name"
link = "apply_url"
location = "office"
salary = "pay"
posted = "created"
description = "text"
```

Only the first page of a reply is read, so ask for the newest jobs first if the site lets you. Check that the site allows
this kind of use.

## 3. Connect a model

The model reads each posting and decides if it fits. The easy way:

```bash
./job connect
```

Pick a service, paste your key (it stays hidden) and choose a model. It is tested first, and saved only if it answers. For a
service that is not on the list, choose *Any other API* and paste its address. Run it again whenever you want to switch; your
old settings stay in `config.toml` as comments.

The rest of this step is for people who would rather write the settings themselves, under `[model]` in `config.toml`.

### Any API that speaks the OpenAI format

```toml
[model]
provider = "openai"
base_url = "https://openrouter.ai/api/v1"
model = "the-model-name-from-their-list"
api_key_env = "OPENROUTER_API_KEY"
```

Then put the key in `.env`, under the same name: `OPENROUTER_API_KEY=...`

| Service | `base_url` |
|---|---|
| OpenAI | `https://api.openai.com/v1` |
| OpenRouter (hundreds of models with one key) | `https://openrouter.ai/api/v1` |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai` |
| Groq | `https://api.groq.com/openai/v1` |
| DeepSeek | `https://api.deepseek.com` |
| Mistral | `https://api.mistral.ai/v1` |
| xAI | `https://api.x.ai/v1` |
| Together AI | `https://api.together.xyz/v1` |
| Ollama, on your computer | `http://localhost:11434/v1` (no `api_key_env`) |
| LM Studio, on your computer | `http://localhost:1234/v1` (no `api_key_env`) |

Anything else that offers `/chat/completions` works the same way.

### Claude

```toml
[model]
provider = "anthropic"
model = "claude-opus-5-6"
api_key_env = "ANTHROPIC_API_KEY"
```

Any current Claude model name works here. Claude Opus 5.6 needs 30-day data retention on your account.

### An agent you already have, with no API key

```toml
[model]
provider = "command"
command = 'claude -p --safe-mode --tools ""'
```

The program starts this command in an empty folder, gives it the prompt on standard input, and reads what it prints. For
Codex, the command is:

```toml
command = "codex exec --sandbox read-only --skip-git-repo-check --ignore-user-config --disable shell_tool --disable unified_exec --disable apps --disable plugins -c web_search=disabled -"
```

Postings are written by strangers, so both commands switch the agent's tools off. If you use another agent, do the same;
otherwise a posting with hidden instructions could make it read files on your computer.

### An API with its own format

If a service speaks neither the OpenAI nor the Anthropic format, describe its request yourself:

```toml
[model]
provider = "custom"
url = "https://api.example.com/generate"
headers = { "X-Api-Key" = "{key}" }
body = { "model" = "{model}", "input" = "{prompt}" }
answer = "output.0.text"
model = "the-model-name"
api_key_env = "MODEL_API_KEY"
```

- `{key}`, `{model}` and `{prompt}` are filled in for you, in the address, the headers and the body.
- `answer` is the path to the text in the reply. `output.0.text` means: open `output`, take the first item, read its `text`.
- The key goes in `.env` as `MODEL_API_KEY=...`

The service must answer in one piece, as JSON. Streaming replies are not supported.

### No model at all

Skip this step and let your agent do the reading, as in step 4.

Now run `./job check`. It tests the feeds, the model, your CV, the alerts and Notion, and names whatever is wrong.

## 4. Connect an agent

### Agents with a terminal

Open the folder in your agent (Claude Code, Codex, Gemini CLI, Cursor and others). They read `AGENTS.md`, `CLAUDE.md` or
`GEMINI.md` on their own, so you can just say:

> Find new jobs for me, judge them, and show me the best five.

### Any agent, through MCP

MCP is the common plug for AI agents. The server is `./job mcp`. Use the **full path** to the folder.

```bash
claude mcp add jobhunt -- python3 /full/path/job-hunt-agent/job mcp      # Claude Code
codex mcp add jobhunt -- python3 /full/path/job-hunt-agent/job mcp       # Codex
gemini mcp add jobhunt python3 /full/path/job-hunt-agent/job mcp         # Gemini CLI
```

Claude Desktop (`claude_desktop_config.json`) and Cursor (`.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "jobhunt": { "command": "python3", "args": ["/full/path/job-hunt-agent/job", "mcp"] }
  }
}
```

VS Code (`.vscode/mcp.json`) is the same, except that the outer word is `servers` instead of `mcpServers`.

The agent then gets these tools: `get_profile`, `find_jobs`, `list_jobs`, `get_job`, `add_job`, `update_job`,
`cv_bullets`, `build_cv`, `skills_report` and `notify_me`.

## 5. Let the agent apply

Filling in forms needs an agent that can use a browser. If yours cannot, give it one with
[Playwright MCP](https://github.com/microsoft/playwright-mcp) (needs Node.js):

```bash
claude mcp add playwright npx @playwright/mcp@latest
codex mcp add playwright -- npx @playwright/mcp@latest
gemini mcp add playwright npx @playwright/mcp@latest
```

Name your agent in `config.toml`:

```toml
[agent]
command = "claude"      # or "codex", or "gemini -i"
```

Then run:

```bash
./job apply 12 15       # these two jobs
./job apply             # the best saved ones
```

The agent opens the form, uploads the CV it built, fills in the answers from your profile, and shows you the result before
it sends anything. It hands over to you for passwords, new accounts, CAPTCHAs and agreements. These are instructions to the
agent, not a lock, so stay near the screen, and keep your agent's own permission prompts on.

Check each site's terms first. LinkedIn, for one, forbids automated use and may restrict your account.

## 6. Use your own CV

Each CV is a folder under `cv/`, listed in `config.toml`:

```toml
[cv.tracks]
support = "IT support and helpdesk roles"
developer = "software and web development roles"
```

- **You have a PDF:** save it as `cv/support/cv.pdf`. It is used as it is.
- **You want a CV per job:** use the LaTeX example in `cv/general/`. Edit `resume_content.tex`, and keep each point as one
  `\item`. The AI puts the most relevant points first and cannot change a word. A CV longer than `max_pages` is refused.

To install LaTeX: `sudo apt install texlive-latex-extra` on Ubuntu or Debian, [MacTeX](https://tug.org/mactex/) on macOS,
[MiKTeX](https://miktex.org/) on Windows.

## 7. Alerts

List the channels in `config.toml`. They are tried in order until one works. If all of them fail, the message is kept and
sent later by `./job cron`.

```toml
[notify]
channels = ["telegram", "email"]
```

Put the details in `.env`:

- **telegram** is the easiest. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token. Send your bot a
  message, then open `https://api.telegram.org/bot<token>/getUpdates` to find your chat id.
- **webhook** is a Slack or Discord incoming webhook address.
- **email** uses SSL on port 465. For Gmail, create an [app password](https://myaccount.google.com/apppasswords).
- **whatsapp** needs a gateway you host yourself: [OpenWA](https://github.com/rmyndharis/OpenWA). It is not an official
  WhatsApp service, so use a number you can afford to lose.

Test with `./job notify "hello"`.

## 8. Notion

1. Create an integration at [notion.so/my-integrations](https://www.notion.so/my-integrations) and put its secret in `.env`
   as `NOTION_TOKEN`.
2. In Notion, open the page that should hold the list. In its menu, choose *Connections* and add your integration.
3. Copy the page's id (the 32 characters at the end of its address) and run `./job notion-setup <page id>`.
4. Add the line it prints to `.env`, and set `enabled = true` under `[notion]`.

This is a one-way copy. Change stages with `./job set` or through your agent, not in Notion.

## 9. Run it by itself

Run `./job cron` every hour. It does only what is due: the search, the weekly and monthly skills summary, and messages that
could not be sent. If your computer was asleep, it catches up.

Linux and macOS, with `crontab -e`:

```
0 * * * * cd /full/path/job-hunt-agent && python3 job cron >> cron.log 2>&1
```

If your model is a command such as `claude`, write its full path in `config.toml` (`which claude` shows it), because cron
does not know your usual paths.

On Windows, make a Task Scheduler task that runs `python job cron` in this folder every hour.

Scheduled runs only search and report. They never apply to anything.

## 10. Daily use

```bash
./job list --stage Saved                      # what is worth a look
./job show 12                                 # the whole posting
./job set 12 Applied --note "asked for 1 month notice"
./job set 12 Interview
./job skills --days 30                        # what to learn next
./job add --company "Acme" --title "IT Support" --url https://... --text posting.txt
```

With `--text -` you can paste the posting instead; end with Ctrl+D.

## 11. When something does not work

Start with `./job check`.

| You see | Do this |
|---|---|
| `answered 401` | The key in `.env` is wrong, or its name differs from `api_key_env` |
| `answered 404` from the model | Wrong `base_url` or model name |
| `answered 429` | You hit the service's limit. Lower `max_judged_per_run`, or wait; unread jobs stay in New |
| `did not give a usable answer twice` | The model is too small to follow the format. Try a bigger one |
| 0 postings match your titles | Use shorter, broader phrases in `titles` |
| Everything is Not pursuing | Read the reasons with `./job show`. Often `profile.md` is too thin |
| `pdflatex is not installed` | See step 6, or use a finished `cv.pdf` |
