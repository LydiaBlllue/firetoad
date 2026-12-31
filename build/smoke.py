r"""smoke.py — the installed app, tried the way a user goes through it (2026-12-13).

    python build/smoke.py --app "%LOCALAPPDATA%\Programs\FIRE Toad\FIRE Toad.exe"
    python build/smoke.py            # python app.py from this checkout, the same steps

The unit tests and the selftest run the tool's scripts from a checkout, in a terminal. The first
install on Windows 11 stopped at "Make a folder" all the same: the packaged app had no terminal,
its output was in the system's code page, and the setup's first "→" could not be written there.
Only the app itself, installed, meets that. So this starts it — on a new folder, with its output a
pipe and nothing set to say UTF-8, the way it ran — and goes through what the maintainer did by
hand, over the app's own HTTP routes (the same the panel posts to):

  1. the app makes the folder and says where it is serving
  2. the setup with no file: four accounts typed, as on the wizard's screens
  3. the chequing account's first statement attached to the typed account, then imported
  4. a setting changed (the import day)
  5. a file added by mistake removed (it goes to the Recycle Bin / Trash)
  6. the dashboard served, no bug flagged, nothing logged as an error

The statement is a synthetic one, rendered from the demo user's ledgers by tools/fixtures.py; no
one's data is used. The app runs with FIRETOAD_OFFLINE and FIRETOAD_AI_NO_KEYCHAIN: nothing is sent
and no key is looked for. Exit 0 when every step held, 1 with the steps that did not.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "local-app", "scripts"))
import applog  # noqa: E402  where the app's system log is

TYPED = [{"inst": "BMO", "name": "Everyday chequing", "kind": "Chequing", "balance": "1,200.50"},
         {"inst": "Typed bank", "name": "Visa", "kind": "Credit card", "balance": "340"},
         {"inst": "Typed broker", "name": "TFSA", "kind": "TFSA", "balance": "8000"},
         {"inst": "Home", "name": "House", "kind": "Property", "balance": "450000"}]


def answers():
    return {"user": "Sam Lee", "born": "", "importDay": 1, "accounts": [], "added": [dict(x) for x in TYPED],
            "money": {"takeHome": "4000", "invest": "", "everyday": "1500", "planBase": "", "committed": [], "pensions": []},
            "goal": ""}


def statement(out):
    """The newest synthetic statement of the demo's chequing account (tools/fixtures.py)."""
    r = subprocess.run([sys.executable, os.path.join(TOOL, "tools", "fixtures.py"), TOOL, out],
                       capture_output=True, encoding="utf-8", errors="replace")
    try:
        made = json.loads(r.stdout)
    except ValueError:
        return None
    chq = sorted((m for m in made if m["parser"] == "bmo_banking" and m["doc"].startswith("Chequing")),
                 key=lambda m: m["file"])
    return chq[-1] if chq else None


class Run:
    def __init__(self, cmd, ws, wait=180):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}   # as a double-click has it
        env.update(FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")
        self.out = []
        # no encoding named for the app: the pipe is the system's, as it was; read here as bytes
        self.proc = subprocess.Popen(cmd + [ws, "--make", "--no-browser", "--forget", "--port", "0"],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        self.url = None
        got = threading.Event()

        def read():
            for raw in iter(self.proc.stdout.readline, b""):
                line = raw.decode("utf-8", errors="replace").rstrip()
                self.out.append(line)
                m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/", line)
                if m and not self.url:
                    self.url = m.group(1)
                    got.set()
            got.set()
        threading.Thread(target=read, daemon=True).start()
        got.wait(wait)

    def req(self, method, path, body=None):
        rq = urllib.request.Request(self.url + path, method=method,
                                    data=json.dumps(body).encode("utf-8") if body is not None else None,
                                    headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(rq, timeout=300) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if "json" in resp.headers.get("Content-Type", "") else raw)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def job(self, st):
        """A verb that answers 202 runs in the background: its lines and result when it is done."""
        if st != 202:
            return {}
        for _ in range(1200):
            _, body = self.req("GET", "/api/job")
            job = body.get("data") or {}
            if job.get("done"):
                return job
            time.sleep(0.5)
        return {"error": {"text": "still running after ten minutes"}}

    def stop(self):
        self.proc.kill()
        self.proc.wait()


def last(job, n=3):
    return " | ".join(l.strip() for l in (job.get("lines") or [])[-n:])[:300]


def remove_one(app, ws, done):
    junk = os.path.join(ws, "inbox", "added-by-mistake.csv")
    with open(junk, "w", encoding="utf-8") as f:
        f.write("Date,Description,Amount\n")
    st, body = app.req("POST", "/api/trash", {"file": "added-by-mistake.csv"})
    if st != 200 or os.path.exists(junk):
        return [f"5. POST /api/trash: {st}, the file {'is still there' if os.path.exists(junk) else 'is gone'} "
                + str(body.get("error") or "")[:160]]
    done.append("5. a file added by mistake removed from inbox/ into the Recycle Bin")
    return []


def smoke(cmd, base):
    ws = os.path.join(base, "FIRE Toad")
    log_at = os.path.getsize(applog.log_path()) if os.path.exists(applog.log_path()) else 0
    stmt = statement(os.path.join(base, "statements"))
    done, bad = [], []
    app = Run(cmd, ws)
    try:
        # 1. the folder made, the address said
        if not app.url:
            return done, ["1. the app said no address: " + " | ".join(app.out[-6:])[:400]]
        done.append("1. the app made the folder and serves it")

        # 2. the setup with no file
        st, body = app.req("GET", "/api/setup")
        if st != 200 or not (body.get("data") or {}).get("screens"):
            return done, [f"2. GET /api/setup drew no screens ({st})"]
        job = app.job(app.req("POST", "/api/setup", {"answers": answers()})[0])
        res = job.get("result") or {}
        if job.get("error") or job.get("report") or not res.get("written"):
            return done, ["2. the setup stopped: " + ((job.get("report") or {}).get("code") or "") + " " + last(job)]
        if not any("USER.md" in l for l in job.get("lines") or []):
            bad.append("2. the setup's lines do not say USER.md was made (they go to the panel now)")
        done.append(f"2. the setup with {len(TYPED)} typed accounts and no file")

        # 3. the first statement attached, and imported with it
        if not stmt:
            bad.append("3. no statement could be rendered (tools/fixtures.py)")
        else:
            name = os.path.basename(stmt["file"])
            shutil.copy(stmt["file"], os.path.join(ws, "inbox", name))
            reg = json.load(open(os.path.join(ws, "findata", "register", "accounts.json"), encoding="utf-8"))
            key = next(a["key"] for a in reg["accounts"] if a["kind"] == "Chequing")
            st, body = app.req("GET", "/api/account")
            found = (body.get("data") or {}).get("found") or []
            if st != 200 or not any(f.get("file") == name for f in found):
                bad.append(f"3. GET /api/account did not offer {name} ({st})")
            else:
                job = app.job(app.req("POST", "/api/account", {"file": name, "choice": "attach:" + key})[0])
                if job.get("error") or job.get("report") or (job.get("result") or {}).get("done") != "attached":
                    bad.append("3. attaching the statement stopped: " + last(job))
                else:
                    # attaching imports nothing by itself: the month's one Import button does (#282)
                    job = app.job(app.req("POST", "/api/import", {"write": True})[0])
                    res = job.get("result") or {}
                    if job.get("error") or job.get("report") or res.get("rc") not in (None, 0) or not res.get("written"):
                        bad.append("3. importing the attached statement stopped: " + last(job))
                    else:
                        with open(os.path.join(ws, "findata", "ledgers", "banks.json"), encoding="utf-8") as fh:
                            got = [b.get("balance") for b in json.load(fh).get("assets", [])]
                        if stmt["closing"] in got:
                            done.append(f"3. the chequing statement attached and imported (closing {stmt['closing']:,.2f})")
                        else:
                            bad.append(f"3. imported, but banks.json has no balance of {stmt['closing']:,.2f}: {got}")

        # 4. a setting changed
        st, body = app.req("POST", "/api/setting", {"key": "importDay", "value": 15})
        prof = json.load(open(os.path.join(ws, "findata", "register", "profile.json"), encoding="utf-8"))
        if st != 200 or prof.get("importDay") != 15:
            bad.append(f"4. POST /api/setting importDay 15: {st}, profile.json has {prof.get('importDay')} "
                       + str(body.get("error") or "")[:160])
        else:
            done.append("4. the import day changed to 15")

        # 5. a file added by mistake, removed — on Windows only: on a Mac it would go to the Trash
        # of whoever runs this, and the CI's Recycle Bin is nobody's
        if sys.platform.startswith("win"):
            bad += remove_one(app, ws, done)
        else:
            done.append("5. not tried here: removing a file puts it in this computer's Trash")

        # 6. the dashboard served, no bug flagged, nothing logged as an error
        st, page = app.req("GET", "/")
        if st != 200 or b"<html" not in (page if isinstance(page, bytes) else b"").lower()[:4000]:
            bad.append(f"6. the dashboard was not served ({st})")
        st, body = app.req("GET", "/api/status")
        flag = (body.get("data") or {}).get("bug")
        if flag:
            bad.append(f"6. a bug is flagged: {flag.get('code')} {flag.get('message') or ''}"[:300])
        if not [b for b in bad if b.startswith("6.")]:
            done.append("6. the dashboard served, no bug flagged")
    finally:
        app.stop()
    if os.path.exists(applog.log_path()):
        with open(applog.log_path(), encoding="utf-8", errors="replace") as f:
            f.seek(log_at)
            errors = [l.rstrip() for l in f if " ERROR " in l or "Traceback" in l]
        if errors:
            bad.append("the system log has errors: " + " | ".join(errors[:3])[:400])
    return done, bad


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--app", help="the installed app to try (default: python app.py from this checkout)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # its own ✓ and ✗, on a Windows pipe too
    cmd = [a.app] if a.app else [sys.executable, os.path.join(TOOL, "app.py")]
    base = tempfile.mkdtemp(prefix="firetoad-smoke-")
    try:
        done, bad = smoke(cmd, base)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    for line in done:
        print("  ✓ " + line)
    for line in bad:
        print("  ✗ " + line)
    if bad and os.path.exists(applog.log_path()):
        print("\n  the end of " + applog.log_path() + ":")
        with open(applog.log_path(), encoding="utf-8", errors="replace") as f:
            print("".join(f.readlines()[-40:]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
