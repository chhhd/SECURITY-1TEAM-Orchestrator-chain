#!/usr/bin/env python3
"""SubagentStop hook: append one row per finished subagent to logs/agent-results.csv.

Reads the hook payload JSON from stdin (session_id, transcript_path,
hook_event_name, ...). Best-effort: the exact transcript JSONL schema can
shift between Claude Code versions, so every extraction is wrapped so a
parsing miss degrades to an empty field instead of failing the hook.
"""
import csv
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
LOG_DIR = os.path.join(ROOT, "logs")
LOG_PATH = os.path.join(LOG_DIR, "agent-results.csv")
FIELDS = ["timestamp", "session_id", "event", "agent_name", "model",
          "result_excerpt", "had_evidence", "transcript_path"]


def last_subagent_message(transcript_path):
    """Best-effort scrape of the transcript JSONL for the last assistant
    message, used as a stand-in for the subagent's returned summary."""
    if not transcript_path or not os.path.exists(transcript_path):
        return "", ""
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return "", ""

    for line in reversed(lines[-50:]):
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        message = record.get("message", {})
        model = message.get("model", "")
        content = message.get("content", "")
        if isinstance(content, list):
            text_parts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
            content = "\n".join(text_parts)
        if content:
            return str(content)[:300].replace("\n", " "), model
    return "", ""


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        payload = {}

    session_id = payload.get("session_id", "")
    event = payload.get("hook_event_name", "SubagentStop")
    transcript_path = payload.get("transcript_path", "")

    excerpt, model = last_subagent_message(transcript_path)
    had_evidence = "yes" if ("evidence" in excerpt.lower() or "confirmed" in excerpt.lower()) else "unknown"

    os.makedirs(LOG_DIR, exist_ok=True)
    is_new = not os.path.exists(LOG_PATH)
    with open(LOG_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "event": event,
            "agent_name": "",  # not exposed in the hook payload as of writing; fill in manually if needed
            "model": model,
            "result_excerpt": excerpt,
            "had_evidence": had_evidence,
            "transcript_path": transcript_path,
        })


if __name__ == "__main__":
    main()
