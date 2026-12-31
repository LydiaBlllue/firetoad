"""A statement is in the books once (update.py in_books, hold_conflicts, plan_checked; issue 268).

Two copies of one card statement in the same import were both recorded: a card's rows were
compared with the files on disk, never with what the same run had planned. Every case here is a
copy of the demo with statements taken out of the books and dropped back as tools/fixtures.py
renders them; "another copy" is the same page in a file with other bytes, as a bank's second
download is."""
import collections
import contextlib
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import _paths
import layout
import update

ROOT = _paths.ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import pypdf  # noqa: F401
except ImportError:
    pypdf = None


def rows_of(ws, name):
    with open(layout.path(ws, name), encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def put_rows(ws, name, rows, cols):
    with open(layout.path(ws, name), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def read(ws, name):
    with open(layout.path(ws, name), encoding="utf-8") as fh:
        return json.load(fh)


def write(ws, name, doc):
    with open(layout.path(ws, name), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)


def another_copy(src, dst):
    """The same statement in a file with other bytes."""
    with open(src, "rb") as a, open(dst, "wb") as b:
        b.write(a.read() + b"\n% downloaded again\n")


@unittest.skipUnless(pypdf, "pypdf is not installed")
class Once(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="firetoad-once-")
        cls.addClassCleanup(shutil.rmtree, cls.base, True)
        env = mock.patch.dict(os.environ, {"FIRETOAD_OFFLINE": "1", "FIRETOAD_AI_NO_KEYCHAIN": "1"})
        env.start()
        cls.addClassCleanup(env.stop)
        cls.demo = os.path.join(cls.base, "demo")
        for d in ("findata", "templates", "tools", "dashboards", "docs"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(cls.demo, d))
        out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fixtures.py"), cls.demo, os.path.join(cls.base, "pdf")],
                             capture_output=True, encoding="utf-8", check=True).stdout
        reg = read(cls.demo, "accounts.json")
        docs = {d["key"]: d for d in reg["documents"]}
        by_key = {a["key"]: a for a in reg["accounts"]}
        cls.made = collections.defaultdict(list)
        for m in json.loads(out):
            cls.made[m["parser"]].append(dict(m, acc=by_key[docs[m["doc"]]["covers"][0]], stamp=re.search(r"(\d{8})\.pdf$", m["file"]).group(1)))
        for v in cls.made.values():
            v.sort(key=lambda m: m["stamp"])

    def folder(self):
        ws = tempfile.mkdtemp(dir=self.base)
        shutil.copytree(self.demo, ws, dirs_exist_ok=True)
        for d in ("inbox", "archive"):
            os.makedirs(os.path.join(ws, d))
        return ws

    def card(self, i=-1):
        return self.made["bmo_mastercard"][i]

    def spent(self, ws, m):
        """The rows of the statement's own purchases, refunds included."""
        return [r for r in rows_of(ws, "spending.csv") if r["note"].endswith(f"[{m['acc']['spendTag']}/{m['stamp']}]")]

    def take_out(self, ws, m):
        """The statement as if it had never arrived."""
        tag = f"[{m['acc'].get('spendTag') or '~'}/{m['stamp']}]"
        rows = rows_of(ws, "spending.csv")
        put_rows(ws, "spending.csv", [r for r in rows if not r["note"].endswith(tag)], list(rows[0]))
        rows = rows_of(ws, "statements.csv")
        put_rows(ws, "statements.csv", [r for r in rows if not (r["account"] == m["acc"]["key"] and r["statement"].endswith(m["stamp"]))], list(rows[0]))
        if m["acc"].get("ledger"):
            rows = rows_of(ws, m["acc"]["ledger"])
            put_rows(ws, m["acc"]["ledger"], [r for r in rows if not r["statement"].endswith("/" + m["stamp"])], list(rows[0]))

    def drop(self, ws, m, name, again=False):
        (another_copy if again else shutil.copy)(m["file"], os.path.join(ws, "inbox", name))

    def go(self, ws):
        """The import, written. The page and the money checks after it are other tests' business."""
        with _paths.after_write():
            r = update.run(ws, write=True, say=lambda *a, **k: None)
        self.assertIn(r["rc"], (0, 2), r.get("lines"))
        return r

    def held(self, r):
        return {n: (r["held_t"][i] or {}).get("t") for i, (n, _) in enumerate(r["held"])}

    # ---------------------------------------------------------------- in one import
    def test_two_copies_of_a_card_statement_in_one_import_are_recorded_once(self):
        ws, m = self.folder(), self.card()
        full, all_rows = self.spent(ws, m), len(rows_of(ws, "spending.csv"))
        self.assertTrue(full)
        self.take_out(ws, m)
        self.drop(ws, m, "a.pdf"); self.drop(ws, m, "b.pdf", again=True)
        r = self.go(ws)
        key = lambda rows: sorted((x["date"], x["amount"], x["note"]) for x in rows)
        self.assertEqual(key(self.spent(ws, m)), key(full))
        self.assertEqual(len(rows_of(ws, "spending.csv")), all_rows)
        self.assertEqual(r["counts"]["statements"], 1)
        self.assertNotIn("statements_again", r["counts"])
        # the second copy is not imported: said beside the file it repeats, and in no count
        self.assertEqual((r["filed"], len(r["files"]), r["copies"]), (1, 1, [("b.pdf", "a.pdf")]))
        kept = [f for f in os.listdir(os.path.join(ws, "archive")) if f.endswith(("_a.pdf", "_b.pdf"))]
        self.assertEqual(len(kept), 2, "nothing the user added is lost")
        interest = [x for x in rows_of(ws, "card_interest.csv") if x["statement"].endswith(m["stamp"])]
        self.assertEqual(len(interest), 1)
        self.assertEqual(os.listdir(os.path.join(ws, "inbox")), [])

    def test_two_copies_of_a_chequing_statement_too(self):
        ws, m = self.folder(), next(m for m in reversed(self.made["bmo_banking"]) if m["acc"].get("ledger"))
        full = rows_of(ws, m["acc"]["ledger"])
        self.take_out(ws, m)
        self.drop(ws, m, "a.pdf"); self.drop(ws, m, "b.pdf", again=True)
        r = self.go(ws)
        self.assertEqual([x["balance"] for x in rows_of(ws, m["acc"]["ledger"])], [x["balance"] for x in full])
        self.assertEqual((r["counts"]["statements"], r["filed"], r["copies"]), (1, 1, [("b.pdf", "a.pdf")]))

    def test_a_byte_identical_copy_is_said_the_same_way(self):
        ws, m = self.folder(), self.card()
        self.take_out(ws, m)
        self.drop(ws, m, "May (1).pdf"); self.drop(ws, m, "May.pdf")       # the second download is the duplicate
        r = self.go(ws)
        self.assertEqual((r["counts"]["statements"], r["filed"], r["copies"]), (1, 1, [("May (1).pdf", "May.pdf")]))

    def test_two_copies_of_one_imported_before(self):
        """The first is "filed before", the second its duplicate; the books stay as they are."""
        ws, m = self.folder(), self.card()
        rows = rows_of(ws, "spending.csv")
        self.drop(ws, m, "a.pdf"); self.drop(ws, m, "b.pdf", again=True)
        r = self.go(ws)
        self.assertEqual(rows_of(ws, "spending.csv"), rows)
        self.assertEqual((r["counts"], r["filed"], r["copies"]), ({"statements_again": 1}, 1, [("b.pdf", "a.pdf")]))

    def changed(self, ws, m, name):
        """The same statement printing another amount, still adding up to its own totals."""
        real = update.identify.parse_file
        def parse(path, parser, spec=None):
            res = real(path, parser, spec)
            if os.path.basename(path) == name and parser == m["parser"]:
                row = next(r for r in res["rows"] if r["amount"] < 0)
                row["amount"] = round(row["amount"] - 5, 2)
                res["closing"] = round(res["closing"] + 5, 2)
            return res
        p = mock.patch.object(update.identify, "parse_file", parse)
        p.start(); self.addCleanup(p.stop)

    def test_two_versions_of_one_statement_wait_for_the_user(self):
        ws, m = self.folder(), self.card()
        self.take_out(ws, m)
        self.drop(ws, m, "a.pdf"); self.drop(ws, m, "b.pdf", again=True)
        self.changed(ws, m, "b.pdf")
        r = self.go(ws)
        self.assertEqual(self.held(r), {"a.pdf": "h_conflict", "b.pdf": "h_conflict_more"})
        a, b = r["held_t"][0]["versions"]
        self.assertEqual(r["held_t"][1]["first"], "a.pdf")          # the whole sentence once, under the first
        self.assertEqual((a["t"], a["file"], b["file"], a["n"]), ("h_version", "a.pdf", "b.pdf", b["n"]))
        value = lambda v: float(v["closing"].replace("$", "").replace(",", ""))
        self.assertAlmostEqual(value(b) - value(a), 5.0)
        self.assertEqual(self.spent(ws, m), [])
        self.assertEqual(sorted(os.listdir(os.path.join(ws, "inbox"))), ["a.pdf", "b.pdf"])

    def test_versions_with_the_same_totals_are_told_apart_by_an_entry(self):
        rows = lambda *last: (("2026-06-01", "CAFE", -450),) + last
        f = lambda n: [(n, {}, "2026-06-20")]
        said = update.version_lines({"side": "liability"}, {
            (860.32, rows(("2026-06-02", "BOOKS", -900), ("2026-06-03", "REFUND", 100))): f("a.pdf") + f("c.pdf"),
            (860.32, rows(("2026-06-02", "BOOKS", -700), ("2026-06-03", "REFUND", -100))): f("b.pdf")})
        self.assertEqual([(v["t"], v["file"], v["on"], v["what"], v["amount"]) for v in said],
                         [("h_version_row", "a.pdf, c.pdf", "2026-06-02", "BOOKS", "$9.00"), ("h_version_row", "b.pdf", "2026-06-02", "BOOKS", "$7.00")])

    # ---------------------------------------------------------------- against the books
    def test_one_imported_before_is_left_as_it_is(self):
        ws, m = self.folder(), self.card()
        before = rows_of(ws, "spending.csv")
        self.drop(ws, m, "a.pdf")
        r = self.go(ws)
        self.assertEqual(rows_of(ws, "spending.csv"), before)
        self.assertEqual(r["counts"], {"statements_again": 1})

    def test_one_whose_rows_are_gone_comes_back(self):
        ws, m = self.folder(), self.card()
        full = self.spent(ws, m)
        put_rows(ws, "spending.csv", [r for r in rows_of(ws, "spending.csv") if r not in full], list(full[0]))
        self.drop(ws, m, "a.pdf")
        self.go(ws)
        self.assertEqual(len(self.spent(ws, m)), len(full))

    def test_one_the_bank_corrected_waits_for_the_user(self):
        ws, m = self.folder(), self.card()
        before = rows_of(ws, "spending.csv")
        self.drop(ws, m, "a.pdf")
        self.changed(ws, m, "a.pdf")
        r = self.go(ws)
        self.assertEqual(self.held(r), {"a.pdf": "h_differs"})
        self.assertEqual(rows_of(ws, "spending.csv"), before)

    def test_a_statement_that_would_not_be_recorded_whole_is_not_recorded(self):
        ws, m, other = self.folder(), self.card(), self.made["bmo_mastercard"][-2]
        self.take_out(ws, m); self.take_out(ws, other)
        self.drop(ws, m, "a.pdf"); self.drop(ws, other, "b.pdf")
        real = update.plan_card
        def loses_a_row(ws_, plan, acc, doc, part, end):
            n = real(ws_, plan, acc, doc, part, end)
            if end.strftime("%Y%m%d") == m["stamp"]:
                plan.spend.pop()
            return n
        with mock.patch.object(update, "plan_card", loses_a_row):
            r = self.go(ws)
        self.assertEqual(self.held(r), {"a.pdf": "h_total"})
        self.assertEqual(self.spent(ws, m), [])
        self.assertTrue(self.spent(ws, other), "the other statement goes on")

    # ---------------------------------------------------------------- a bank's download
    def test_two_overlapping_card_downloads_add_each_purchase_once(self):
        ws = self.folder()
        w, plan = update.Workspace(ws), update.Plan()
        acc = next(a for a in w.accounts if a.get("spendTag") and a.get("side") == "liability")
        buy = lambda day, amt, what: {"date": day, "description": what, "amount": amt, "balance": None}
        ok = {"rule": "", "ok": True, "detail": ""}
        first = [buy("2030-01-02", -4.5, "CAFE"), buy("2030-01-02", -4.5, "CAFE"), buy("2030-01-03", -9.0, "BOOKS")]
        plan.spend = [[r["date"], f"{-r['amount']:.2f}", "CAD", "Other", f"{r['description']} [{acc['spendTag']}/20300103]"] for r in first[1:]]
        plan.rewards = [["2030-01-03", "20.00", "CAD", f"CASH BACK [{acc['spendTag']}/20300103]"]]
        part = update.csv_fit_part(w, plan, {"key": "x", "tags": ["X"], "covers": [acc["key"]]}, acc,
                                   {"rows": first + [buy("2030-01-03", 20.0, "CASH BACK"), buy("2030-01-04", -1.0, "PEN")], "reconcile": ok, "closing": None})
        self.assertEqual([(r["date"], r["description"]) for r in part["rows"]], [("2030-01-02", "CAFE"), ("2030-01-04", "PEN")])

    # ---------------------------------------------------------------- the books of an older version
    def migrate(self, ws):
        prof = read(ws, "profile.json"); prof["schema"] = 30
        write(ws, "profile.json", prof)
        import migrate_30to31
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(migrate_30to31.main(["", ws]), 0)
        self.assertEqual(read(ws, "profile.json")["schema"], 31)

    def doubled(self, archived=True):
        ws, m = self.folder(), self.card()
        mine, rows = self.spent(ws, m), rows_of(ws, "spending.csv")
        put_rows(ws, "spending.csv", rows + mine, list(rows[0]))
        put_rows(ws, "card_interest.csv", [{"date": "2026-01-01", "account": m["acc"]["key"], "statement": "X/1", "interest": "1.00"}] * 2,
                 ["date", "account", "statement", "interest"])
        if archived:
            tag = next(d for d in read(ws, "accounts.json")["documents"] if d["key"] == m["doc"])["tags"][0]
            shutil.copy(m["file"], os.path.join(ws, "archive", f"{m['stamp']}_{tag}_statement.pdf"))
        return ws, m, rows

    def test_the_migration_takes_out_the_second_copy(self):
        ws, m, rows = self.doubled()
        imports = len(read(ws, "imports.json")["imports"])
        self.migrate(ws)
        self.assertEqual(rows_of(ws, "spending.csv"), rows)
        self.assertEqual(len(rows_of(ws, "card_interest.csv")), 1)
        recs = read(ws, "imports.json")["imports"]
        self.assertEqual(len(recs), imports, "a correction is not an import")
        said = max(recs, key=lambda r: r["date"])["noticed"][0]
        self.assertEqual((said["t"], said["statements"][0]["upto"].replace("-", "")), ("upd.rec.once_fixed", m["stamp"]))
        total = sum(float(r["amount"]) for r in self.spent(ws, m))
        self.assertEqual(said["amount"], f"${total:,.2f}")
        self.migrate(ws)                                                    # again, from the start
        self.assertEqual(rows_of(ws, "spending.csv"), rows)

    def test_the_migration_says_a_corrected_month_again(self):
        """The newest record was written from the doubled books: the month's purchases in it, and
        whether they are over the everyday amount, are the corrected ones afterwards."""
        ws, m, rows = self.doubled()
        month = max(collections.Counter(r["date"][:7] for r in self.spent(ws, m)).items(), key=lambda x: x[1])[0]
        other = f"{int(month[:4]) - 1}{month[4:]}"
        doc = read(ws, "imports.json")
        newest = max(doc["imports"], key=lambda r: r["date"])
        say = lambda: update.purchases_line(update.Workspace(ws), month)
        doubled, untouched = say(), {"sev": "ok", "text": "x", "t": "upd.rec.purchases", "month": other, "amount": "$1", "everyday": "$2"}
        newest["noticed"] = [doubled, untouched]
        write(ws, "imports.json", doc)
        self.migrate(ws)
        noticed = max(read(ws, "imports.json")["imports"], key=lambda r: r["date"])["noticed"]
        self.assertEqual(noticed[1:], [say(), untouched])
        self.assertNotEqual(noticed[1]["amount"], doubled["amount"])

    def test_with_no_original_nothing_moves_and_the_user_is_told(self):
        ws, m, rows = self.doubled(archived=False)
        before = rows_of(ws, "spending.csv")
        self.migrate(ws)
        self.assertEqual(rows_of(ws, "spending.csv"), before)
        said = max(read(ws, "imports.json")["imports"], key=lambda r: r["date"])["noticed"][0]
        self.assertEqual((said["t"], said["sev"]), ("upd.rec.once_check", "warn"))

    def test_a_purchase_the_bank_printed_twice_stays(self):
        import migrate_30to31 as step
        row = lambda what: {"date": "2026-01-02", "amount": "5.00", "currency": "CAD", "category": "Other", "note": f"{what} [C1/20260120]"}
        acc = {"key": "c", "spendTag": "C1"}
        self.assertEqual(step.suspects([acc], [row("CAFE"), row("CAFE"), row("BOOKS")]), [])
        self.assertEqual(len(step.suspects([acc], [row("CAFE"), row("CAFE")])), 1)
        ws, m, _ = self.doubled()
        before = rows_of(ws, "spending.csv")
        twice = lambda self_, acc_, end: dict(real(self_, acc_, end), rows=real(self_, acc_, end)["rows"] * 2)
        real = step.Originals.find
        with mock.patch.object(step.Originals, "find", twice):
            self.migrate(ws)
        self.assertEqual(rows_of(ws, "spending.csv"), before)

    def test_a_refund_stays_as_often_as_the_statement_prints_it(self):
        import migrate_30to31 as step
        row = lambda amt: {"date": "2026-01-02", "amount": amt, "note": "CAFE [C1/20260120]"}
        left, gone = step.one_copy([row("5.00"), row("-2.00"), row("5.00")], "[C1/20260120]", collections.Counter({200: 1}))
        self.assertEqual(([r["amount"] for r in left], [r["amount"] for r in gone]), (["5.00", "-2.00"], ["5.00"]))
        left, _ = step.one_copy([row("5.00"), row("-2.00")] * 2, "[C1/20260120]", collections.Counter({200: 1}))
        self.assertEqual([r["amount"] for r in left], ["5.00", "-2.00"])


if __name__ == "__main__":
    unittest.main()
