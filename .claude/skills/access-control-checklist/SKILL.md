---
name: access-control-checklist
description: Diagnostic procedures for IDOR/BOLA, privilege escalation (horizontal & vertical), and business logic bypass vulnerabilities in web applications, plus the dast-harness evidence/reporting discipline (baseline+attack+control, severity vs confidence, Probe) these findings must satisfy in this repo. Use when testing whether a server enforces authorization on objects, roles, or multi-step workflows.
---

# Access Control Diagnostic Procedures

Two check families below — what to test. For how to report it in this repo, see "Reporting discipline" at the end; it mirrors `dast-harness/AGENT_GUIDE.md`, which is the authoritative source if the two ever disagree.

Both families hinge on one question: is the restriction enforced **server-side**, on every request, or only implied by the UI / trusted from the client?

## Family 1 — IDOR / BOLA / Privilege Escalation

### Check 1 — Enumerate object references
List every endpoint that takes an object identifier as input: path param (`/user/:id`), query param, body field, or opaque token/cookie value. In dast-harness terms, this is exactly recon's `RequestSeed`s filtered to `location == "path"`.

### Check 2 — Static check for ownership enforcement
For each endpoint, read the handler. Look for a line that ties the object being accessed to the *authenticated* identity, not just "is logged in":
- Good sign: `if resource.user_id != session.user.id: abort(403)`
- Bad sign: handler fetches by id with no ownership comparison at all
- Ambiguous: check exists but is inconsistent across GET/PUT/DELETE — verify all verbs, not just one

### Check 3 — Horizontal escalation (same role, different object)
With identity A authenticated, note an object id belonging to A. With identity B (different account, same privilege level), request A's object id. If B can read/modify/delete it, that's IDOR/BOLA — pending the control check below.

### Check 4 — Vertical escalation (lower role reaching higher-role functionality)
With a low-privilege identity:
- Try direct access to admin-only routes even if not linked from the low-priv UI
- Try role/parameter tampering: a hidden `role`/`is_admin` field, or a client-supplied header/claim the server trusts instead of the server-side session role (this exact pattern — trusting a header like `X-Admin` — is a known real bug class, not a hypothetical one)
- Try endpoints where role is checked only in the UI layer, not the API layer

### Check 5 — Indirect object reference / mass assignment
Sequential, guessable ids make Check 3 trivial to script across a range. Also check whether update endpoints accept extra fields beyond what the form exposes (mass assignment).

### Using code-intelligence tools
Where available, use go-to-definition/find-references to jump from a route to its handler and any authorization middleware it calls, and to find all callers of a shared "get resource by id" helper — if the helper doesn't enforce ownership, every caller inherits the gap.

## Family 2 — Business Logic Bypass

Harder to grep for — these are violations of an intended *process*, not a missing permission check. Reason from the workflow, not the code alone. Note: dast-harness's contract vocabulary doesn't have a dedicated `category` for this yet (see agent definition) — file under `category="idor"` with descriptive tags until/unless the vocabulary is extended.

### Check 1 — Map the intended workflow
Identify the sequence of steps expected (cart → address → payment → confirm; draft → submit → review → approve). Note which step is supposed to gate the next.

### Check 2 — Step-skipping / out-of-order execution
Call a later-stage endpoint directly without completing earlier steps. If the server accepts it, that's a state-machine enforcement gap.

### Check 3 — Client-trusted values
Identify any value the client sends that should be server-computed: price, discount %, quantity, shipping cost. Tamper with it — does the server recompute/validate, or trust the client's number?

### Check 4 — Repeat / race / limit bypass
For anything meant to happen once (coupon redemption, vote, reward claim) or within a limit: test simple repetition first (resubmit the same request — is it rejected the second time?), then concurrent/parallel requests for a true TOCTOU race if repetition alone doesn't reveal the gap.

### Check 5 — Negative / boundary values
Quantity = -1, 0, or extreme; past dates in future-only fields; empty/null where a value is assumed present.

## Reporting discipline (dast-harness contract)

This is what `dast-harness/AGENT_GUIDE.md` actually enforces via `Agent.finish()` / `validate_result()` — follow it exactly when your work is meant to land in `dast_harness/agent_kit/idor.py`.

- **Evidence is baseline + attack + control, not a single request.** For IDOR specifically: own-object access (baseline, 200) → neighbor-object access under the same identity (attack) → same attack URL unauthenticated (control). The control call is what tells you "no authorization" apart from "no authentication at all" — a 401/403 control means CONFIRMED; anything else means the finding needs re-examining, not just a confidence downgrade.
- **`severity` (how bad if real) and `confidence` (how sure it's real) are separate fields — never conflate them.** A HIGH-severity, TENTATIVE-confidence finding is a normal, valid combination.
- **If `confidence` is below `CONFIRMED`, the `rationale` must say why** — a future reader has to be able to reproduce your judgment, not just trust it.
- **Deliberately withheld payloads (destructive/extraction) go in `Probe.withheld`, not into a lowered `confidence`.** Choosing not to fire a payload for safety is not evidentiary weakness.
- **`skipped` must be reported, not silently dropped.** "Didn't find it" and "didn't get to look" are different claims — collapsing them into a 0-finding report misrepresents coverage.
- **Category/vocabulary is closed** (`exposure`, `information-disclosure`, `misconfiguration`, `idor`, `injection`; `target_kind`: `object-id`/`parameter`/`endpoint`/`header`/`path`). Don't invent new values inline — extend `contract.py` via PR if a real gap exists.
