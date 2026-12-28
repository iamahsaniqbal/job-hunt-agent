# job-hunt-agent

Finds jobs, reads every posting against your real profile, builds a CV for the good ones, keeps track of them, and
helps your AI agent fill in the applications. It runs on your own computer, with **any AI model** and **any AI agent**.

```
job feeds ──► title filter ──► model reads each posting ──► your job list ──► CV per job ──► you + your agent apply
(5 public)    (free, instant)  (any API, any agent,          (SQLite,          (bullets       (browser, with your
                                or a local model)             Notion copy)      reordered)     approval)
                                          │
                                          └──► alerts on Telegram, WhatsApp, Slack, Discord or email
```

## Start in five minutes

You need Python 3.11 or newer. There is nothing to install with pip.

```bash
git clone https://github.com/iamahsaniqbal/job-hunt-agent
cd job-hunt-agent
./job init        # makes your private files: profile.md, config.toml, .env and cv/
```

1. Write about yourself in `profile.md`.
2. Set your job titles in `config.toml`, and pick a model there (next section).
3. Run `./job check` to test it all, then `./job discover`.

On Windows, write `python job` instead of `./job`.

The full walk-through is in **[docs/GUIDE.md](docs/GUIDE.md)**.

## Connect any AI

| You have | Do this |
|---|---|
| An API key for OpenAI, OpenRouter, Gemini, Groq, DeepSeek, Mistral or similar | `provider = "openai"` with that service's address |
| A Claude API key | `provider = "anthropic"` |
| A model on your own computer (Ollama, LM Studio) | `provider = "openai"` with a `localhost` address; no key, nothing leaves your machine |
| Claude Code, Codex or another command-line agent, and no API key | `provider = "command"` |
| Any agent, and you want it to run everything | Open this folder in it. It reads [AGENTS.md](AGENTS.md) by itself |
| A desktop app without a terminal (Claude Desktop, Cursor, VS Code) | Add `./job mcp` as an MCP server |

## What it does

- **Finds** jobs on Himalayas, Remotive, We Work Remotely, and the Greenhouse and Lever pages of companies you name.
  These are public feeds, so there is no login and no scraping. `./job add` takes anything you found elsewhere.
- **Judges** each posting: fit from 0 to 5, a reason, years demanded, and the skills you have and lack.
- **Builds a CV** per job. The model may only change the *order* of your bullet points. The program enforces that, so a
  tailored CV can never claim something you did not write.
- **Tracks** every job from New to Offer, with an optional copy in Notion.
- **Tells you** when something good turns up, and which skills to learn next, once a week and once a month.
- **Applies** with you: `./job apply` starts your agent, which fills in forms from your profile and asks before sending.

## Your data

- `profile.md`, `config.toml`, `.env`, `cv/`, `applications/` and `jobs.db` stay on your computer and are ignored by git.
- Your profile and the posting go to whichever model you choose. Use a local model if you want to keep them to yourself.
- Alerts go only to the address in your `.env`. Nothing in a job posting can change that.

## Good to know

- Some job sites, LinkedIn among them, forbid automated use and may restrict your account. Read their terms before you
  let an agent loose there.
- The agent instructions tell agents to stop at passwords, sign-ups, CAPTCHAs and payments. Those are yours to do.
- Judgements come from a model, so they can be wrong. Read a posting before you apply.
- Tried for real: the job feeds, Claude Code as the model, an agent over MCP, and the LaTeX build, on Linux. Tested only
  against a stand-in server: the API formats, Notion and the alerts. On Windows and macOS only the automatic tests have run.
  Reports are welcome.

## License

[MIT](LICENSE)
