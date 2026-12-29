<p align="center">
  <img src="docs/images/hero.svg" width="100%" alt="A newspaper page of job adverts headed Situations Vacant. Pen strokes cross out every advert except one, which is circled: IT support engineer, remote. Title: Job Hunt Agent. Reads every ad. Crosses out the wrong ones. Circles yours.">
</p>

<p align="center">
  <a href="https://github.com/iamahsaniqbal/job-hunt-agent/actions/workflows/test.yml"><img src="https://github.com/iamahsaniqbal/job-hunt-agent/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-1b3fc4" alt="Python 3.11 or newer">
  <img src="https://img.shields.io/badge/pip%20install-nothing-1b3fc4" alt="No packages to install">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1b3fc4" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#start"><b>Start</b></a> ·
  <a href="#connect-any-ai"><b>Connect any AI</b></a> ·
  <a href="#connect-any-job-site"><b>any job site</b></a> ·
  <a href="#connect-any-agent"><b>any agent</b></a> ·
  <a href="docs/GUIDE.md"><b>Full guide</b></a>
</p>

Most job ads are not for you. They want ten years, another passport, or fifty dollars for a "starter kit". This program
reads them all on your own computer, compares each one with what you can really do, and keeps the few worth your time. Then
it builds a CV for each and helps your AI agent fill in the forms.

```console
$ ./job discover
Read 315 postings, 19 new ones match your search.
Judged 19 postings, saved 2. 0 left for next time.
  [12] 4/5  IT Support Engineer at Example Ltd: Meets every main requirement except Intune.
  [7]  3/5  Junior Sysadmin at Sample Studio: Good match on Linux and DNS, but asks for some VMware.

$ ./job apply 12
```

## How it works

```mermaid
flowchart LR
    A["<b>Find</b><br/>public job feeds"] --> B["<b>Sift</b><br/>titles and dates"]
    B --> C["<b>Read</b><br/>your AI scores 0 to 5"]
    C --> D["<b>Tailor</b><br/>a CV per job"]
    D --> E["<b>Apply</b><br/>you say yes, the agent types"]
    C -.-> F["<b>Tell you</b><br/>phone, email or Notion"]
    classDef step fill:#f5cdb9,stroke:#231815,color:#231815
    classDef you fill:#1b3fc4,stroke:#1b3fc4,color:#ffffff
    class A,B,C,D,F step
    class E you
```

| What you get | How |
|---|---|
| **It reads the whole ad** | Fit from 0 to 5 with a reason, the years they demand, and which skills you have and lack. |
| **It cannot lie on your CV** | The AI may only reorder your bullet points. The program refuses any other change, so every word stays yours. |
| **It spots the traps** | "Pay before you start", missing company names and hidden deal-breakers are filed away, with the reason. |
| **It shows what to learn** | Once a week and once a month: the skills employers asked for most, and the gaps that cost you the most jobs. |
| **It remembers** | Every job from New to Offer, on your computer, with an optional copy in Notion. |

## Start

You need Python 3.11 or newer. LaTeX is optional: it is only for making a CV per job.

```bash
git clone https://github.com/iamahsaniqbal/job-hunt-agent
cd job-hunt-agent
./job init       # makes your private files
./job connect    # connects your AI
```

Now write about yourself in `profile.md`, set your job titles in `config.toml`, and run:

```bash
./job check      # tests everything you connected
./job discover   # finds your first jobs
```

On Windows, write `python job` instead of `./job`.

## Connect any AI

`./job connect` asks which AI you want, takes your key, lists the models and tests the one you pick. Nothing is saved until
it answers.

```console
$ ./job connect
Which AI should read the job postings?

   1  OpenAI
   2  Claude (Anthropic)
   3  Google Gemini
   4  OpenRouter: hundreds of models, one key
   5  Groq
   6  DeepSeek
   7  Mistral
   8  xAI
   9  Together AI
  10  Ollama, on this computer: no key
  11  LM Studio, on this computer: no key
  12  Claude Code: no key
  13  Codex: no key
  14  Any other API: paste its address

Number: 14
Address (starts with https://): https://api.example.com/v1
```

- **Your service is not on the list?** Choose *Any other API* and paste its address. It works out whether the service speaks
  the OpenAI or the Anthropic format.
- **It speaks neither?** Describe the request in five lines of `config.toml`.
  [Here is how](docs/GUIDE.md#an-api-with-its-own-format).
- **You want to keep everything private?** Use Ollama or LM Studio, and nothing about you leaves your computer.
- **No key at all?** Let Claude Code or Codex do the reading, or skip this step and let your agent run the show.

## Connect any job site

Paste the address of a job API or an RSS feed. It finds the title, company and link by itself and shows you the first job
before it saves anything.

```console
$ ./job feed "https://www.arbeitnow.com/api/job-board-api"
Paste the API key (Enter if it needs none). It stays hidden:

Found 300 jobs. The first one:
  title        IT Support Engineer - End User Computing Support
  company      Future Cloud Technologies
  location     Ratingen
  posted       2026-12-29
  ...
Does this look right? [Y/n]
```

Himalayas, Remotive, We Work Remotely, and every company on Greenhouse or Lever are built in. Sites that need a key work too:
[here is how](docs/GUIDE.md#add-any-job-site).

## Connect any agent

**Agents with a terminal**, such as Claude Code, Codex, Gemini CLI or Cursor: open this folder and say what you want. They
read their [instructions](AGENTS.md) by themselves.

> Find new jobs for me, judge them, and show me the best five.

**Every other agent** connects through MCP, the common plug for AI tools:

<details>
<summary><b>Claude Code</b></summary>

```bash
claude mcp add jobhunt -- python3 /full/path/job-hunt-agent/job mcp
```
</details>

<details>
<summary><b>Codex</b></summary>

```bash
codex mcp add jobhunt -- python3 /full/path/job-hunt-agent/job mcp
```
</details>

<details>
<summary><b>Gemini CLI</b></summary>

```bash
gemini mcp add jobhunt python3 /full/path/job-hunt-agent/job mcp
```
</details>

<details>
<summary><b>Claude Desktop, Cursor, VS Code</b></summary>

```json
{
  "mcpServers": {
    "jobhunt": { "command": "python3", "args": ["/full/path/job-hunt-agent/job", "mcp"] }
  }
}
```

VS Code calls the outer word `servers` instead of `mcpServers`. The [guide](docs/GUIDE.md#4-connect-an-agent) says which
file to put it in.
</details>

## Connect the rest

| Part | What works |
|---|---|
| **Jobs you found yourself** | `./job add` takes any posting you paste in. |
| **Alerts** | Telegram, WhatsApp, Slack, Discord or email. If one fails, it tries the next. |
| **Notion** | One command creates the database, and your list is copied there. |
| **Schedule** | One hourly line. It does what is due and catches up after your computer was asleep. |

The [guide](docs/GUIDE.md) walks through each of them.

## Your data stays yours

- Your profile, CVs, keys and job list live in this folder and are ignored by git, so they cannot slip into a commit.
- Your profile and the ad go to the AI you chose, and nowhere else. With a local model they go nowhere.
- Alerts go only to the address in your own settings. Nothing written in a job ad can change that.

## Before you let it apply

- The agent is told to show you every form before it sends it, and to stop at passwords, sign-ups, CAPTCHAs and payments.
  That is an instruction, not a lock, so stay near the screen.
- Some sites, LinkedIn among them, forbid automated use and may restrict your account. Read their terms first.
- An AI can misjudge an ad. Read it yourself before you apply.

<details>
<summary><b>What has been tested, honestly</b></summary>

- **For real, on Linux:** the built-in job feeds and six added by address, Claude Code as the model, OpenRouter's model list, an agent over MCP, and the CV
  builder.
- **Against a stand-in server:** the API formats, Notion and the alerts.
- **On Windows and macOS:** only the automatic tests.
- **Not yet:** a full application sent from start to finish with this public version.
- **Written from their documentation, not run here:** the Codex and Gemini CLI commands.

If something breaks for you, please [open an issue](https://github.com/iamahsaniqbal/job-hunt-agent/issues).
</details>

## Help build it

Ideas, bug reports and pull requests are welcome. Run `python3 -m unittest` before you send one. [MIT license](LICENSE).
