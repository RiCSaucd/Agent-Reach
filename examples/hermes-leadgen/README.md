# Hermes Lead-Gen Agent on VPS

24/7 **lead gen / outbound** kit for [Hermes Agent](https://github.com/NousResearch/hermes-agent) + [Agent Reach](https://github.com/Panniantong/Agent-Reach).

The agent **researches prospects**, **drafts** personalized outreach, and **never sends** until you **Approve** in Telegram.

This does not guarantee revenue. It produces a qualified outreach pipeline; closes depend on your offer and follow-up.

## What you get

| Path | Role |
|------|------|
| [`config/icp.example.yaml`](config/icp.example.yaml) | ICP, offer, caps, send mode |
| [`config/env.example`](config/env.example) | Secrets template |
| [`skills/lead-gen/`](skills/lead-gen/) | Hermes skill (research → draft → approval) |
| [`scripts/bootstrap_vps.sh`](scripts/bootstrap_vps.sh) | Install Hermes, Agent Reach, leadgen dirs, systemd unit |
| [`scripts/prospect_store.py`](scripts/prospect_store.py) | SQLite upsert / dedupe / draft status CLI |
| [`cron/jobs.example.md`](cron/jobs.example.md) | Hermes cron prompts |
| [`docker-compose.yml`](docker-compose.yml) | Optional Compose stub |

## Architecture

```text
Hermes cron  →  Agent Reach research  →  prospects.db
                     ↓
              draft outreach
                     ↓
         Telegram Approve / Reject / Edit
                     ↓
         send only on Approve (or copy/paste if approval_only)
```

## Prerequisites

- Ubuntu (or similar) VPS, ~1–2 GB RAM
- LLM API access (Nous Portal, OpenRouter, OpenAI, Anthropic, etc.)
- Telegram bot token from [@BotFather](https://t.me/BotFather)
- Optional: Exa API key for stronger web search via Agent Reach / mcporter
- Optional: SMTP if `send_mode: smtp_on_approve`

## Quick start (VPS)

```bash
# 1) Copy this kit onto the VPS (or clone Agent Reach and use this folder)
git clone https://github.com/Panniantong/Agent-Reach.git
cd Agent-Reach/examples/hermes-leadgen

# 2) Bootstrap (installs Hermes + Agent Reach + systemd unit skeleton)
bash scripts/bootstrap_vps.sh

# 3) Configure
cp config/icp.example.yaml ~/.hermes/leadgen/icp.yaml
cp config/env.example ~/.hermes/leadgen/.env
# Edit both files with your offer, ICP, and secrets

# 4) Hermes model + Telegram gateway
source ~/.bashrc   # or ~/.zshrc
hermes setup       # or: hermes setup --portal
hermes gateway setup
hermes gateway start

# 5) Enable systemd so gateway survives reboot
sudo systemctl enable --now hermes-gateway.service

# 6) Install the skill
mkdir -p ~/.hermes/skills
cp -R skills/lead-gen ~/.hermes/skills/lead-gen

# 7) Init the prospect DB
python3 scripts/prospect_store.py init

# 8) Register cron jobs from cron/jobs.example.md inside Hermes
#    (Hermes built-in scheduler — see upstream cron docs)
```

Full Agent Reach install details: [`docs/install.md`](../../docs/install.md).

```bash
# Typical Agent Reach path if not using bootstrap:
pipx install https://github.com/Panniantong/agent-reach/archive/main.zip
agent-reach install --env=auto
agent-reach doctor
```

## Daily loop

1. Morning cron runs the lead-gen skill.
2. Hermes finds prospects matching `icp.yaml` via Agent Reach (Exa, LinkedIn, Twitter, Reddit, web as configured).
3. New contacts are upserted into `~/.hermes/leadgen/prospects.db` (duplicates skipped).
4. Drafts are posted to your Telegram home chat with clear **Approve / Reject / Edit** instructions.
5. On Approve only: if `send_mode: smtp_on_approve`, send via SMTP; otherwise show final text for you to send manually.
6. Evening/weekly cron posts pipeline stats (`drafted`, `approved`, `sent`, `rejected`).

## Hard rules (enforced in the skill)

- Never send without explicit Telegram approval for **that** draft id.
- Respect `caps.max_drafts_per_day` and `caps.max_sends_per_day`.
- No credential stuffing; no unofficial LinkedIn scrape hacks — use Agent Reach documented backends and Cookie-Editor exports only where Agent Reach already supports them.
- Email drafts include truthful subjects, physical address, and unsubscribe language (see skill references).

## Prospect store CLI

```bash
export LEADGEN_DB_PATH=~/.hermes/leadgen/prospects.db

python3 scripts/prospect_store.py init
python3 scripts/prospect_store.py upsert --email a@b.com --name "Ada" --company "Acme" --role "CEO" --source exa --fit-score 8
python3 scripts/prospect_store.py list --status new
python3 scripts/prospect_store.py set-status --id 1 --status drafted --draft-id d_1001
python3 scripts/prospect_store.py stats
```

## Security

- Keep `~/.hermes/leadgen/.env` mode `600`.
- Do not commit real tokens, cookies, or SMTP passwords.
- Restrict Telegram DM pairing to your user id.

## Upstream docs

- Hermes: https://hermes-agent.nousresearch.com/docs/
- Hermes messaging gateway: https://hermes-agent.nousresearch.com/docs/user-guide/messaging
- Hermes cron: https://hermes-agent.nousresearch.com/docs/user-guide/features/cron
- Hermes skills: https://hermes-agent.nousresearch.com/docs/user-guide/features/skills
- Agent Reach install: https://raw.githubusercontent.com/Panniantong/agent-reach/main/docs/install.md
