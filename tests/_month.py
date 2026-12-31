"""The import page (panel.month) of a folder, as the server sends it, for the tests that read it."""
import os
import re
import sys

import _paths

for _skill in ("local-app", "monthly-import"):
    sys.path.insert(0, os.path.join(_paths.SKILLS, _skill, "scripts"))
import panel  # noqa: E402

NOTHING = {"statements": [], "exports": [], "screenshots": [], "balances": [], "stated": [], "inbox": 0, "unnamed": [],
           "today": "2026-12-22", "importDay": 1}


def month(root, lang="zh", look=None, st=None, q=None, job=None, via=None, done=False):
    return panel.month("/t/x", root, st or NOTHING, q, None, job, lang, look, via, done)


def files(html):
    """How many files the Import button takes, and how many wait for an answer."""
    m = re.search(r'id="go"[^>]*>\D*(\d+)', html)
    return (int(m.group(1)) if m else 0, html.count('data-check-file="asks"'))


def row(html, name):
    """One file's own part of the page."""
    parts = re.split(r'(?=<div class="file )', html)
    return next(p for p in parts if p.startswith('<div class="file ') and p.split("</span>")[0].split("<span>")[1].startswith(name))
