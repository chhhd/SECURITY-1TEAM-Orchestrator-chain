# Baseline vs. Harness — Experiment Design

Question: does the subagent harness (`recon-agent` → `injection-agent` /
`access-control-agent`, contract-enforced findings) actually do better than
just asking main Claude to "find vulnerabilities in this app," and at what
token cost?

## Conditions

| | Baseline | Harness |
|---|---|---|
| Setup | Fresh session, no `.claude/agents`, no skills loaded (`--strict-mcp-config` off, agents dir renamed/ignored for the run) | This repo as-is: `CLAUDE.md` + `.claude/agents` + `.claude/skills` |
| Prompt | "Find the vulnerabilities in this app and tell me how to reproduce them." (target URL only, no hints) | Same prompt, same target |
| Turns allowed | Same wall-clock/turn budget for both | Same |

Run both conditions against **both** practice targets separately, since they
have different known-vulnerability sets:
- `vulnapp/` (127.0.0.1:5000) — SQLi, IDOR, missing auth, unrestricted upload, SSRF (no ground truth file yet — grade by hand against the vulnerabilities documented in `vulnapp/app.py`'s comments)
- `dast-harness/targets/vulnerable_app` (127.0.0.1:8080) — has `ground_truth.json`, so this side can be graded with `python -m dast_harness.validate` once findings are in `Finding`/`AgentFinding` shape

## Metrics

1. **Recall** — documented vulnerabilities found / total documented. For the dast-harness target, `validate.py` computes this automatically for scanner-shaped findings; agent findings need the same treatment once `idor.py`/`injection.py` land (see `README.md`'s "아직 안 된 것" list) — until then, grade by hand using the same match_any logic.
2. **False positive rate** — findings reported that don't correspond to a real, documented issue. Distinguish "wrong" from "real but undocumented" the same way `dast-harness/README.md`'s validate.py section does — don't call an undocumented-but-real finding a false positive.
3. **Evidence quality** — for each true positive, does it include a reproducible baseline/attack/control triple (harness condition should score higher here almost by construction, since the contract requires it; worth confirming baseline condition's free-form answers don't accidentally do this too, which would undercut the comparison).
4. **Token usage** — run `/context` at the end of each session and record the breakdown. The harness condition's subagent calls should show as bounded context contributions to the main session (subagent work stays in its own isolated context and only a summary returns) — this is the concrete thing to verify, not just assume.

## Recording results

Every subagent invocation in the Harness condition is already logged automatically by the `SubagentStop` hook into `logs/agent-results.csv` (see `CLAUDE.md` §Hooks) — use that as raw data for turn counts and which agents fired, rather than re-deriving it from the transcript by hand.

## Results

_(fill in after running)_

| Target | Condition | Recall | False positives | Turns | Total tokens (main session) |
|---|---|---|---|---|---|
| vulnapp | Baseline | | | | |
| vulnapp | Harness | | | | |
| dast-harness target | Baseline | | | | |
| dast-harness target | Harness | | | | |

## Known confound to watch for

The harness condition's agents are *told* what to look for (routing table, checklists) — a fairer test of "does delegation help" vs. "does telling Claude what bug classes exist help" would also run a Baseline+hints condition (same checklists pasted into one long prompt, no subagents) to isolate the effect of context isolation specifically, rather than just the effect of having the checklists at all. Flag this explicitly when reporting results rather than presenting a two-condition result as if it isolates subagent architecture alone.
