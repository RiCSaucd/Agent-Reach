# Hermes cron job examples (lead-gen)

Register these with Hermes’s built-in scheduler
([cron docs](https://hermes-agent.nousresearch.com/docs/user-guide/features/cron)).
Deliver output to your Telegram home chat.

Adjust times to your timezone. Keep caps in `~/.hermes/leadgen/icp.yaml`.

---

## 1) Morning prospecting (daily)

**Schedule:** every day at 09:00 local  
**Delivery:** Telegram home  
**sessionTarget:** isolated (recommended)

**Task prompt:**

```text
Use the lead-gen skill.

1. Load ~/.hermes/leadgen/icp.yaml and check remaining daily draft/send quota via
   python3 ~/.hermes/leadgen/scripts/prospect_store.py stats
2. Research up to caps.max_prospects_per_run new B2B prospects matching the ICP
   using Agent Reach (doctor --json first for multi-backend platforms).
3. Upsert into the prospect DB; skip duplicates and fit_score < min_fit_score.
4. Draft personalized outreach for new qualified prospects without exceeding
   max_drafts_per_day. Persist draft_id + body with set-status.
5. Post each draft to Telegram using the exact APPROVE/REJECT/EDIT protocol
   from the skill. Do NOT send anything.
6. End with a short quota summary.
```

---

## 2) Approval reminder (daily afternoon)

**Schedule:** every day at 16:00 local  
**Delivery:** Telegram home

**Task prompt:**

```text
Use the lead-gen skill summary mode.

List prospects with status drafted or waiting_approval (limit 20).
For each, one line: draft_id, name, company, fit_score.
Remind: reply APPROVE {draft_id} / REJECT {draft_id} / EDIT {draft_id}: notes.
Do not send outreach.
```

---

## 3) Weekly pipeline stats (Monday)

**Schedule:** every Monday at 09:30 local  
**Delivery:** Telegram home

**Task prompt:**

```text
Run: python3 ~/.hermes/leadgen/scripts/prospect_store.py stats

Summarize total, by_status, drafted_today, sent_today.
Note any bottlenecks (many drafted, few approved/sent).
Suggest 1–2 ICP or offer tweaks only if data supports them.
Do not research new leads in this job.
```

---

## How to register (Hermes CLI / chat)

Exact slash commands vary by Hermes version. Typical patterns:

- In Telegram/CLI: ask Hermes to “create a daily cron at 09:00 with this task: …”
- Or use the Desktop cron UI / `hermes` cron helpers if available in your build

After creating jobs, verify they appear in the scheduler and that delivery
targets your `/sethome` chat.

## Safety reminder for cron

Cron must **never** auto-send. Only the interactive `APPROVE {draft_id}` path
(and SMTP only when `send_mode: smtp_on_approve`) may send, still after human approval.
