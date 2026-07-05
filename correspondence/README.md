# Correspondence

Outbound email **drafts** (Markdown) prepared for Tanish to review and send.
Concord never sends anything itself - external sends are a locked sign-off
seam (b); a human sends.

## Conventions

- One file per email: `YYYY-MM-DD-short-topic.md`.
- Drafts are just that - **drafts**. A file here does NOT mean it was sent.
- The authoritative **send-log** (what was sent, when, by whom, and what it is
  now awaiting) lives in `docs/WORKLOG.md` **section 2 (External-comms / send
  state)** - the single home for that state. Update it when a draft is sent.
- This folder is **tracked** in git (for the audit trail) but is **exempt
  from the ASCII / source gates** (see `scripts/preship.py` EXCLUDE_DIRS): the
  contents are outbound prose, not source, so emails may use rich typography.
