"""tools/migrate.py and the migrate_<n>to<n+1> steps — a workspace at an older schema reaches the
tool's, and the money still adds up when it gets there.

A migration runs once, on a user's real data, with no way back. Nothing else tests the chain
end to end. Each folder under tests/fixtures/ is the demo user's findata/ as a release left it
(`schema9/`: the first public commit; `schema18/`: release 1.0.0), and every test here copies
one to a temporary folder — the fixtures themselves are never written.

When rebuild.py's SCHEMA goes up, this file needs nothing: `Chain` runs the new step over every
fixture, and `CurrentDemo` fails until demo.py writes the new schema. Add a fixture for each
schema a release shipped — that is the only schema a real user can be at.
"""
import glob, hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
import _paths
import layout

ROOT = _paths.ROOT
MIGRATE = os.path.join(ROOT, "tools", "migrate.py")
CHECK = os.path.join(ROOT, ".claude", "skills", "workspace-checks", "scripts", "check_data.py")
REBUILD = os.path.join(ROOT, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py")
FIXTURES = sorted(glob.glob(os.path.join(ROOT, "tests", "fixtures", "schema*")),
                  key=lambda p: int(os.path.basename(p)[6:]))


def tool_schema():
    sys.path.insert(0, os.path.dirname(MIGRATE))
    import migrate
    return migrate.tool_schema()


def workspace_from(findata_parent):
    """A temporary workspace with a copy of that findata/, empty archive/ and dashboards/, and the
    tool's templates (so the page can be built from the migrated data)."""
    ws = tempfile.mkdtemp()
    shutil.copytree(os.path.join(findata_parent, "findata"), os.path.join(ws, "findata"))
    os.makedirs(os.path.join(ws, "archive")); os.makedirs(os.path.join(ws, "dashboards"))
    shutil.copytree(os.path.join(ROOT, "templates"), os.path.join(ws, "templates"))
    return ws


def run(*cmd, cwd=None):
    p = subprocess.run([sys.executable, *cmd], cwd=cwd, capture_output=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr)


def read_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write_json(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f)


def schema_of(ws):
    return read_json(layout.path(ws, "profile.json")).get("schema")


def digest(folder):
    h = hashlib.sha256()
    for dp, _, fs in sorted(os.walk(folder)):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            with open(p, "rb") as f:
                h.update(os.path.relpath(p, folder).encode()); h.update(f.read())
    return h.hexdigest()


class Chain(unittest.TestCase):
    """Every fixture reaches the tool's schema, reconciles, and builds a page."""

    def test_fixtures_exist(self):
        self.assertTrue(FIXTURES, "tests/fixtures/schema<N>/findata is missing")

    def test_each_fixture_migrates_to_the_tool_schema(self):
        want = tool_schema()
        for fx in FIXTURES:
            with self.subTest(fixture=os.path.basename(fx)):
                ws = workspace_from(fx)
                rc, out = run(MIGRATE, ws)
                self.assertEqual(rc, 0, out)
                self.assertEqual(schema_of(ws), want)
                self.assertTrue(layout.is_split(ws), "findata/ is not in its three folders")

    def test_the_migrated_money_reconciles(self):
        for fx in FIXTURES:
            with self.subTest(fixture=os.path.basename(fx)):
                ws = workspace_from(fx)
                run(MIGRATE, ws)
                rc, out = run(CHECK, ws, "--money")
                self.assertEqual(rc, 0, out)

    def test_the_migrated_data_builds_a_page(self):
        for fx in FIXTURES:
            with self.subTest(fixture=os.path.basename(fx)):
                ws = workspace_from(fx)
                run(MIGRATE, ws)
                rc, out = run(REBUILD, ws, "--write")
                self.assertEqual(rc, 0, out)
                self.assertTrue(glob.glob(os.path.join(ws, "dashboards", "*.html")))

    def test_a_second_run_changes_nothing(self):
        for fx in FIXTURES:
            with self.subTest(fixture=os.path.basename(fx)):
                ws = workspace_from(fx)
                run(MIGRATE, ws)
                before = digest(os.path.join(ws, "findata"))
                rc, out = run(MIGRATE, ws)
                self.assertEqual(rc, 0, out)
                self.assertIn("Nothing to do", out)
                self.assertEqual(digest(os.path.join(ws, "findata")), before)


    def test_no_owner_is_left_in_the_migrated_data(self):
        """Schema 24 calls the person using the app the user: the profile key, the rate source
        and every note the tool wrote. Nothing in a migrated findata/ says owner."""
        for fx in FIXTURES:
            with self.subTest(fixture=os.path.basename(fx)):
                ws = workspace_from(fx)
                run(MIGRATE, ws)
                prof = read_json(layout.path(ws, "profile.json"))
                self.assertIn("user", prof); self.assertNotIn("owner", prof)
                for dp, _, fs in os.walk(os.path.join(ws, "findata")):
                    for name in fs:
                        if name.endswith(".json"):
                            text = open(os.path.join(dp, name), encoding="utf-8").read()
                            self.assertNotRegex(text, r'"owner"|\bthe owner\b|source owner', name)


class CurrentDemo(unittest.TestCase):

    def test_the_shipped_demo_is_already_at_the_tool_schema(self):
        # demo.py writes the schema by hand; forgetting it ships a demo every clone has to migrate.
        self.assertEqual(schema_of(ROOT), tool_schema())
        rc, out = run(MIGRATE, ROOT)
        self.assertEqual(rc, 0); self.assertIn("Nothing to do", out)

    def test_every_step_from_the_oldest_fixture_has_a_script(self):
        oldest = int(os.path.basename(FIXTURES[0])[6:])
        for n in range(oldest, tool_schema()):
            self.assertTrue(os.path.exists(os.path.join(ROOT, "tools", f"migrate_{n}to{n + 1}.py")), f"migrate_{n}to{n + 1}.py")


class Refusals(unittest.TestCase):

    def test_a_schema_with_no_step_script_is_refused_not_guessed(self):
        ws = workspace_from(FIXTURES[0])
        p = layout.path(ws, "profile.json")
        prof = read_json(p); prof["schema"] = 1
        write_json(p, prof)
        rc, out = run(MIGRATE, ws)
        self.assertEqual(rc, 1)
        self.assertIn("migrate_1to2.py", out)
        self.assertEqual(schema_of(ws), 1)          # untouched

    def test_a_folder_with_no_findata_is_refused(self):
        rc, out = run(MIGRATE, tempfile.mkdtemp())
        self.assertEqual(rc, 2)

    def test_a_workspace_ahead_of_the_tool_is_left_alone(self):
        ws = workspace_from(FIXTURES[-1])
        p = layout.path(ws, "profile.json")
        prof = read_json(p); prof["schema"] = tool_schema() + 5
        write_json(p, prof)
        before = digest(os.path.join(ws, "findata"))
        rc, out = run(MIGRATE, ws)
        self.assertEqual(rc, 0); self.assertIn("Nothing to do", out)
        self.assertEqual(digest(os.path.join(ws, "findata")), before)


class Step18to19(unittest.TestCase):
    """Schema 19 (2026-11-29): a banks.json row no document covers is a typed balance, `stated`."""

    def test_an_uncovered_bank_row_becomes_stated_and_a_covered_one_stays(self):
        ws = workspace_from(os.path.join(ROOT, "tests", "fixtures", "schema18"))
        p = layout.path(ws, "accounts.json")
        reg = read_json(p)
        reg["accounts"].append({"inst": "Bank", "id": "—", "name": "Typed savings", "kind": "Savings", "cur": "CAD",
                                "balance": 100.0, "asof": "2026-11-01", "src": "banks.json", "side": "asset",
                                "role": "buffer", "reach": "today", "value": "statement", "ledger": None,
                                "feeds": "", "key": "typed-savings"})
        write_json(p, reg)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_18to19.py"), ws)
        self.assertEqual(rc, 0, out)
        acc = {a["key"]: a for a in read_json(p)["accounts"]}
        self.assertEqual(acc["typed-savings"]["value"], "stated")
        self.assertEqual(acc["typed-savings"]["balance"], 100.0)
        covered = {c for d in read_json(p)["documents"] for c in d.get("covers") or []}
        for k, a in acc.items():
            if a.get("src") == "banks.json" and k in covered:
                self.assertEqual(a["value"], "statement", k)
        self.assertEqual(schema_of(ws), 19)


class Step22to23(unittest.TestCase):
    """Schema 23 (2026-12-06): a label's Chinese, once a `zh` object beside it, sits under
    `translations` keyed by language, in the same place, so a third language needs no new key."""

    def test_zh_moves_under_translations_in_place(self):
        ws = tempfile.mkdtemp()
        reg = os.path.join(ws, "findata", "register"); os.makedirs(reg)
        write_json(os.path.join(reg, "profile.json"), {"schema": 22, "name": "X"})
        write_json(os.path.join(reg, "funds.json"), {"funds": [
            {"name": "Bonds", "zh": {"name": "债券"}, "pct": 40},
            {"name": "Cash", "zh": "现金"},                                        # not an object: left
            {"name": "Stocks", "zh": {"name": "股票"}, "translations": {"fr": {"name": "Actions"}}}]})
        rc, out = run(os.path.join(ROOT, "tools", "migrate_22to23.py"), ws)
        self.assertEqual(rc, 0, out)
        f = read_json(os.path.join(reg, "funds.json"))["funds"]
        self.assertEqual(list(f[0]), ["name", "translations", "pct"])
        self.assertEqual(f[0]["translations"], {"zh": {"name": "债券"}})
        self.assertEqual(f[1], {"name": "Cash", "zh": "现金"})
        self.assertEqual(f[2]["translations"], {"fr": {"name": "Actions"}, "zh": {"name": "股票"}})
        self.assertNotIn("zh", f[2])
        self.assertEqual(schema_of(ws), 23)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_22to23.py"), ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)


class Step24to25(unittest.TestCase):
    """Schema 25 (2026-12-10): the income flow may carry each payer's pay stub. Nothing changes
    shape; the number moves so a tool at 24 refuses a folder whose take-home has a breakdown."""

    def test_only_the_number_moves(self):
        ws = tempfile.mkdtemp()
        reg = os.path.join(ws, "findata", "register"); os.makedirs(reg)
        write_json(os.path.join(reg, "profile.json"), {"schema": 24, "name": "X", "home": "CAD"})
        funds = {"plan": {"flows": [{"key": "pay", "kind": "income", "amount": 5000}]}}
        write_json(os.path.join(reg, "funds.json"), funds)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_24to25.py"), ws)
        self.assertEqual(rc, 0, out)
        self.assertEqual(read_json(os.path.join(reg, "profile.json")), {"schema": 25, "name": "X", "home": "CAD"})
        self.assertEqual(read_json(os.path.join(reg, "funds.json")), funds)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_24to25.py"), ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)


class Step25to26(unittest.TestCase):
    """Schema 26 (2026-12-10): every register has the pay stub document. A folder set up before
    stubs, or without one, named a stub dropped later to nothing."""

    def folder(self, docs):
        ws = tempfile.mkdtemp()
        reg = os.path.join(ws, "findata", "register"); os.makedirs(reg)
        write_json(os.path.join(reg, "profile.json"), {"schema": 25})
        write_json(os.path.join(reg, "accounts.json"), {"accounts": [], "documents": docs})
        return ws, os.path.join(reg, "accounts.json")

    def test_a_register_without_it_gets_it_once(self):
        other = {"key": "Chequing 1", "parser": "bmo_banking", "covers": ["k"], "tags": ["C1"]}
        ws, ap = self.folder([other])
        rc, out = run(os.path.join(ROOT, "tools", "migrate_25to26.py"), ws)
        self.assertEqual(rc, 0, out)
        docs = read_json(ap)["documents"]
        self.assertEqual(docs[0], other)
        self.assertEqual((docs[1]["key"], docs[1]["parser"], docs[1]["covers"], docs[1]["optional"]),
                         ("Pay stub", "paystub", [], True))
        self.assertEqual(docs[1]["translations"]["zh"]["key"], "工资单")
        self.assertEqual(schema_of(ws), 26)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_25to26.py"), ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)
        self.assertEqual(len(read_json(ap)["documents"]), 2)

    def test_the_row_a_25_setup_wrote_is_kept_and_named(self):
        row = {"key": "Pay stub", "ep": "Pay stub", "parser": "paystub", "covers": [], "tags": ["PAYSTUB"]}
        ws, ap = self.folder([row])
        rc, out = run(os.path.join(ROOT, "tools", "migrate_25to26.py"), ws)
        self.assertEqual(rc, 0, out)
        docs = read_json(ap)["documents"]
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]["translations"]["fr"]["key"], "Bulletin de paie")



class Step26to27(unittest.TestCase):
    """Schema 27 (2026-12-11): an account is named one way on every screen (names.py). The
    second name `stmtLabel` goes, and so do an account's translated name and kind: the name is
    the user's, the kind the tool's to translate. A note in another language stays."""

    def folder(self, accounts, docs=()):
        ws = tempfile.mkdtemp()
        reg = os.path.join(ws, "findata", "register"); os.makedirs(reg)
        write_json(os.path.join(reg, "profile.json"), {"schema": 26})
        write_json(os.path.join(reg, "accounts.json"), {"accounts": accounts, "documents": list(docs)})
        return ws, os.path.join(reg, "accounts.json")

    def test_the_second_name_and_the_translated_names_go_once(self):
        acc = {"key": "k", "name": "Chequing", "kind": "Chequing", "stmtLabel": "BMO chq", "spendTag": "B1",
               "translations": {"zh": {"kind": "支票账户", "stmtLabel": "BMO 支票账户", "note": "工资进这里"},
                                "fr": {"name": "Chèques"}}}
        doc = {"key": "Holdings", "covers": ["k"], "translations": {"zh": {"key": "持仓报告"}}}
        ws, ap = self.folder([acc], [doc])
        rc, out = run(os.path.join(ROOT, "tools", "migrate_26to27.py"), ws)
        self.assertEqual(rc, 0, out)
        got = read_json(ap)
        a = got["accounts"][0]
        self.assertNotIn("stmtLabel", a)
        self.assertEqual(a["translations"], {"zh": {"note": "工资进这里"}})
        self.assertEqual((a["name"], a["spendTag"]), ("Chequing", "B1"))
        self.assertEqual(got["documents"][0], doc)
        self.assertEqual(schema_of(ws), 27)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_26to27.py"), ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)

    def test_an_account_left_with_no_translation_has_none(self):
        ws, ap = self.folder([{"key": "k", "name": "Visa", "translations": {"zh": {"kind": "信用卡"}}}])
        rc, out = run(os.path.join(ROOT, "tools", "migrate_26to27.py"), ws)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("translations", read_json(ap)["accounts"][0])


class Step29to30(unittest.TestCase):
    """Schema 30 (2026-12-30): an account that keeps only its balance has a row in statements.csv
    for each statement. Reading them again from archive/ is walked in the selftest, which has
    statements to read; here, what stands in for a copy that is gone."""
    STEP = os.path.join(ROOT, "tools", "migrate_29to30.py")

    def folder(self):
        ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ws, True)
        for d in ("register", "ledgers", "history"):
            os.makedirs(os.path.join(ws, "findata", d))
        write_json(layout.path(ws, "profile.json"), {"schema": 29})
        doc = lambda key, acc, **k: dict({"key": key, "ep": "Bank", "file": "<date>.pdf", "closes": "31st", "covers": [acc],
                                          "parser": "bmo_banking", "tags": [acc.upper()]}, **k)
        write_json(layout.path(ws, "accounts.json"), {
            "accounts": [{"key": "sav", "name": "Savings"}, {"key": "chq", "name": "Chequing", "ledger": "chq.csv", "stmtTag": "CHQ"}],
            "documents": [doc("Savings", "sav"), doc("Chequing", "chq"),
                          doc("Savings OFX", "sav", file="x.ofx", closes="any time", parser="ofx", tags=["SAV_OFX"])]})
        write_json(layout.path(ws, "filings.json"), {"filed": {"Savings": ["2026-02", "2026-01", "2026-04"], "Chequing": ["2026-01"],
                                                               "Savings OFX": ["2026-03"]}})
        with open(layout.path(ws, "statements.csv"), "w", encoding="utf-8") as f:
            f.write("account,statement,from,to,opening,closing\nchq,CHQ/20260131,2026-01-01,2026-01-31,1.00,2.00\n")
        return ws

    def test_a_month_filed_with_no_copy_left_has_its_period_and_is_never_a_gap(self):
        import statements
        ws = self.folder()
        rc, out = run(self.STEP, ws)
        self.assertEqual(rc, 0, out)
        recs = statements.load(ws)
        self.assertEqual([(r["statement"], r["from"], r["to"], r["opening"]) for r in recs if r["account"] == "sav"],
                         [("SAV/20260131", "2026-01-01", "2026-01-31", None), ("SAV/20260228", "2026-02-01", "2026-02-28", None),
                          ("SAV/20260430", "2026-03-31", "2026-04-30", None)])
        self.assertEqual([r["closing"] for r in recs if r["account"] == "chq"], [2.0])         # kept as it was
        self.assertEqual(statements.gaps(recs), [])
        self.assertEqual(schema_of(ws), 30)
        before = digest(os.path.join(ws, "findata"))
        rc, out = run(self.STEP, ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)
        self.assertEqual(digest(os.path.join(ws, "findata")), before)

    def test_a_file_belongs_to_the_longest_tag_that_fits(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import migrate_29to30 as step
        docs = [{"key": "a", "tags": ["SAV"]}, {"key": "b", "tags": ["SAV_OFX"]}]
        self.assertEqual(step.doc_of("20260131_SAV_OFX_x.ofx", docs)["key"], "b")
        self.assertEqual(step.doc_of("20260131_SAV_January.pdf", docs)["key"], "a")
        self.assertIsNone(step.doc_of("20260131_CHQ_January.pdf", docs))


STEP = os.path.join(ROOT, "tools", "migrate_23to24.py")
STUB = os.path.join(ROOT, ".claude", "skills", "setup", "data", "user_stub.md")


def put(ws, name, s):
    with open(os.path.join(ws, name), "w", encoding="utf-8") as f:
        f.write(s)


def text(ws, name):
    with open(os.path.join(ws, name), encoding="utf-8") as f:
        return f.read()


def owner_folder():
    """A schema-23 folder with every place 'owner' was stored: the profile key, a typed rate,
    the notes the tool wrote, setup's why and answers, and an answer kept in identified.json."""
    ws = tempfile.mkdtemp()
    for d in ("register", "ledgers", "history"):
        os.makedirs(os.path.join(ws, "findata", d))
    J = lambda name, obj: write_json(layout.path(ws, name), obj)
    J("profile.json", {"schema": 23, "owner": "Pat Doe", "home": "CAD"})
    J("rates.json", {"note": "Never edited by hand except to type a rate the bank does not publish (source owner).",
                     "per": "CAD", "asof": None,
                     "sources": {"boc": "Bank of Canada, daily average rate", "owner": "Typed by the owner"},
                     "rates": {"EUR": [["2026-06-01", 1.5, "owner"], ["2026-06-02", 1.49, "boc"]]}})
    J("decisions.json", {"note": "What is waiting for the owner to confirm.", "items": []})
    J("imports.json", {"note": "What the owner was asked.", "imports": []})
    J("tasks.json", {"note": "Added and closed out loud by the owner; tasks are the owner's own.", "tasks": []})
    J("merchants.json", {"note": "Merchant -> category.", "rules": ["Subscription is not a category.",
                         "changing it needs the owner and a new confirmed_on."], "merchants": []})
    J("accounts.json", {"accounts": [], "documents": [],
                        "notOwned": [{"id": "9", "why": "2026-11-12 setup: not the owner's money"}]})
    J("setup-answers.json", {"owner": "Pat Doe", "born": 1990, "_open": [{"id": "owner", "q": "Your name?"}]})
    os.makedirs(os.path.join(ws, ".firetoad"))
    write_json(os.path.join(ws, ".firetoad", "identified.json"), {"register": "", "files": {}, "owner": {"abc": {"skip": True}}})
    return ws


class Step23to24(unittest.TestCase):
    """Schema 24 (2026-12-07): an account's row may carry `closed`, and the number moves so that a
    tool at 23, which would count a closed account again, refuses the folder. And "owner" is
    "user": OWNER.md is USER.md, its text untouched, and every key and value the tool wrote."""

    def test_only_the_number_moves(self):
        ws = tempfile.mkdtemp()
        reg = os.path.join(ws, "findata", "register"); os.makedirs(reg)
        write_json(os.path.join(reg, "profile.json"), {"schema": 23, "name": "X", "home": "CAD"})
        accounts = {"accounts": [{"key": "chq", "name": "Chequing", "balance": 10.0}], "documents": []}
        write_json(os.path.join(reg, "accounts.json"), accounts)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_23to24.py"), ws)
        self.assertEqual(rc, 0, out)
        self.assertEqual(read_json(os.path.join(reg, "profile.json")), {"schema": 24, "name": "X", "home": "CAD"})
        self.assertEqual(read_json(os.path.join(reg, "accounts.json")), accounts)
        rc, out = run(os.path.join(ROOT, "tools", "migrate_23to24.py"), ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)

    def test_owner_becomes_user_and_the_notes_file_keeps_its_text(self):
        ws = owner_folder()
        notes = "# OWNER.md — my notes\n\nThe owner of this folder banks with RBC. 我的笔记。\n"
        put(ws, "OWNER.md", notes)
        rc, out = run(STEP, ws)
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(os.path.join(ws, "OWNER.md")))
        self.assertEqual(text(ws, "USER.md"), notes)   # the user's words, untouched
        prof = read_json(layout.path(ws, "profile.json"))
        self.assertEqual(list(prof), ["schema", "user", "home"])                              # renamed in place
        self.assertEqual(prof["user"], "Pat Doe")
        rates = read_json(layout.path(ws, "rates.json"))
        self.assertEqual(rates["rates"]["EUR"], [["2026-06-01", 1.5, "user"], ["2026-06-02", 1.49, "boc"]])
        self.assertEqual(rates["sources"]["user"], "Typed by you"); self.assertNotIn("owner", rates["sources"])
        self.assertIn("(source user)", rates["note"])
        self.assertEqual(read_json(layout.path(ws, "decisions.json"))["note"], "What is waiting for the user to confirm.")
        self.assertEqual(read_json(layout.path(ws, "tasks.json"))["note"], "Added and closed out loud by the user; tasks are the user's own.")
        self.assertEqual(read_json(layout.path(ws, "merchants.json"))["rules"][1], "changing it needs the user and a new confirmed_on.")
        acc = read_json(layout.path(ws, "accounts.json"))
        self.assertEqual(acc["notOwned"][0]["why"], "2026-11-12 setup: not the user's money")
        ans = read_json(layout.path(ws, "setup-answers.json"))
        self.assertEqual((ans["user"], ans["_open"][0]["id"]), ("Pat Doe", "user")); self.assertNotIn("owner", ans)
        ident = read_json(os.path.join(ws, ".firetoad", "identified.json"))
        self.assertEqual(ident["user"], {"abc": {"skip": True}}); self.assertNotIn("owner", ident)

    def test_a_second_run_changes_nothing(self):
        ws = owner_folder()
        put(ws, "OWNER.md", "notes\n")
        run(STEP, ws)
        before = digest(ws)
        rc, out = run(STEP, ws)
        self.assertEqual(rc, 0); self.assertIn("nothing to do", out)
        self.assertEqual(digest(ws), before)
        p = layout.path(ws, "profile.json")                      # and the words once more, at 23 again
        write_json(p, {**read_json(p), "schema": 23})
        rc, out = run(STEP, ws)
        self.assertEqual(rc, 0, out)
        write_json(p, {**read_json(p), "schema": 24})
        self.assertNotIn("is now USER.md", out); self.assertNotIn("'owner' is 'user'", out)

    def test_a_folder_with_no_owner_md_gets_no_user_md(self):
        ws = owner_folder()
        rc, out = run(STEP, ws)
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(os.path.join(ws, "USER.md")))
        self.assertFalse(os.path.exists(os.path.join(ws, "OWNER.md")))

    def test_the_empty_stub_gives_way_to_owner_md(self):
        ws = owner_folder()
        put(ws, "OWNER.md", "mine\n")
        shutil.copyfile(STUB, os.path.join(ws, "USER.md"))      # what a sync would have left
        run(STEP, ws)
        self.assertEqual(text(ws, "USER.md"), "mine\n")
        self.assertFalse(os.path.exists(os.path.join(ws, "OWNER.md")))

    def test_two_notes_files_with_text_are_both_kept(self):
        ws = owner_folder()
        put(ws, "OWNER.md", "old\n")
        put(ws, "USER.md", "new\n")
        rc, out = run(STEP, ws)
        self.assertEqual(rc, 0, out)
        self.assertEqual(text(ws, "OWNER.md"), "old\n")
        self.assertEqual(text(ws, "USER.md"), "new\n")
        self.assertIn("both have text", out)

    def test_it_moves_23_and_nothing_older(self):
        ws = tempfile.mkdtemp()
        reg = os.path.join(ws, "findata", "register"); os.makedirs(reg)
        write_json(os.path.join(reg, "profile.json"), {"schema": 22})
        rc, out = run(os.path.join(ROOT, "tools", "migrate_23to24.py"), ws)
        self.assertEqual(rc, 2, out)
        self.assertEqual(schema_of(ws), 22)


if __name__ == "__main__":
    unittest.main()
