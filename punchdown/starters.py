"""What a new document can start from instead of an empty page: (name, icon,
text). The words in them are there to be written over."""

HOW_TO = """## Before you start

- [ ] What has to be in place first

## Steps

1. First step
2. Second step

## Check that it worked

```sh
systemctl status name
```
"""

SETUP = """## What it does

One or two sentences.

## Install

```sh
apt install name
```

## Settings that matter

| Setting | Value | Why |
| --- | --- | --- |
| port | 8080 | 80 was taken |

## Files

- `/etc/name/config.yml`
"""

RUNBOOK = """> [!WARNING] When to use this
> What it looks like when this is the problem.

## Quick fix

1. First thing to try

## If that doesn't help

What to look at next.

## Undo

How to go back.
"""

TROUBLESHOOTING = """## What happened

What it looked like, and the exact error.

## Cause

What turned out to be wrong.

## Fix

```sh
command that fixed it
```

## How to notice it sooner

What to watch.
"""

CHANGES = """| Date | What changed | Why |
| --- | --- | --- |
| 2026-01-31 | Moved to a new disk | The old one was failing |
"""

STARTERS = [
    ("How-to", "list", HOW_TO),
    ("Setup notes", "settings", SETUP),
    ("Runbook", "callout-warning", RUNBOOK),
    ("Troubleshooting", "search", TROUBLESHOOTING),
    ("Change log", "table", CHANGES),
]
