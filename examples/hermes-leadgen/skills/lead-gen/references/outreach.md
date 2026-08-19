# Outreach tone, templates, and compliance

## Tone

- Peer-to-peer, specific, short (`tone.max_words` from ICP, usually ≤120 words).
- Lead with a concrete observation about their company or public work.
- One clear CTA (`offer.cta`). Soft ask beats hard pitch.
- Avoid hype, fake flattery, multi-paragraph autobiographies, and attachments.

## Personalization checklist

Before drafting, you must have **at least one** grounded signal:

- Recent hire / product launch / funding / post / talk / repo / hiring page
- Specific problem statement matching the offer

If you cannot find a real signal, **do not draft** — mark notes and skip.

## Email template

```text
Subject: {specific observation or mutual context} — {short relevance}

Hi {first_name},

{1–2 sentences: observation + why it matters}

{1 sentence: what you offer + proof point}

{CTA question}

{sender_name}
{sender_title}, {sender_company}

---
{sender_company}
{physical_address}
If this isn't relevant, reply "unsubscribe" and I won't email again.
```

Rules:

- Subject must be truthful (no bait).
- Always include physical address + unsubscribe line (CAN-SPAM baseline).
- One CTA; no calendar-spam dumps of times unless they asked.

## LinkedIn note template

```text
Hi {first_name} — noticed {specific observation}. We help {peer companies} with {outcome}. Open to a short compare-notes chat?
```

Keep under ~280 characters when possible for connection notes; longer OK for InMail if configured.

## Approval protocol (Telegram)

Always use exact tokens so cron + human replies stay machine-parseable:

- `APPROVE d_YYYYMMDD_NNN`
- `REJECT d_YYYYMMDD_NNN`
- `EDIT d_YYYYMMDD_NNN: ...`
- `SENT d_YYYYMMDD_NNN` (human confirms manual send when `approval_only`)

Never treat emoji reactions, “ok”, or “lgtm” as approval unless they include the
`APPROVE` token and draft id.

## Send modes

| `channels.send_mode` | Behavior after `APPROVE` |
|----------------------|--------------------------|
| `approval_only` | Do not SMTP/API-send. Re-post final copy; ask human to send; mark `sent` on `SENT {draft_id}`. |
| `smtp_on_approve` | Send once via SMTP using `SMTP_*` env vars; mark `sent` or `failed` with error note. Cap with `max_sends_per_day`. |

## Anti-patterns

- “Hope this email finds you well”
- “I came across your profile and was impressed”
- Claiming mutual connections you do not have
- Scraped emails from unofficial dumps
- More than one follow-up in the same daily run without new signal

## Follow-ups

Only draft a follow-up if:

1. Prior message status is `sent`
2. ≥3 business days elapsed (store notes / human confirms)
3. New public signal exists **or** a single short bump referencing the original

Still requires a new `draft_id` and Telegram `APPROVE`.
