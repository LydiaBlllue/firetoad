"""Put the skill script folders on sys.path, so a test can `import flows` the way the scripts do.

The scripts live under .claude/skills/<skill>/scripts/ and import each other by bare name after
adding their own folder; a test sits two levels away and has to do the same. Found from this
file, never by counting `..` from the current directory (CLAUDE.md, the hook.py incident).
"""
import os, sys

# Automatic updates are on by default (updates.py): a test that starts the app must not ask GitHub.
os.environ["FIRETOAD_OFFLINE"] = "1"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, ".claude", "skills")

for skill in ("update-dashboard", "workspace-checks", "setup"):
    p = os.path.join(SKILLS, skill, "scripts")
    if p not in sys.path:
        sys.path.insert(0, p)


def after_write(rebuild=(True, []), reseed=(True, ""), money=(True, [])):
    """The three steps every write ends with (afterwrite.py), faked: a test's workspace often has
    no page to rebuild, and a test about one verb is not a test of the rebuild. Each argument is
    what that step returns."""
    from unittest import mock
    import afterwrite
    return mock.patch.multiple(afterwrite, rebuild=mock.Mock(return_value=rebuild),
                               reseed=mock.Mock(return_value=reseed), money=mock.Mock(return_value=money))
