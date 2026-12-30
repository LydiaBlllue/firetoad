"""The dashboard says a thing by its name where it knows the name (2026-12-18, the maintainer:
「不要写死文字。读取前后文件格式。不要这个 那个的」).

Each sentence below is shown beside one account, month, category, merchant or language the page
knows, and says it by name: no "this account", "it", 「该账户」, 「这个商家」. The name comes in as
a placeholder the page fills, in every language.
"""
import json
import os
import re
import unittest

import _paths

WORDS = json.load(open(os.path.join(_paths.ROOT, "templates", "dashboards", "strings.json"), encoding="utf-8"))
PAGE = open(os.path.join(_paths.ROOT, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()

# key -> the placeholders that name the thing
NAMED = {
    "acct.close_btn": {"account"}, "acct.reopen_btn": {"account"}, "acct.role_btn": {"account"},
    "acct.close_after": {"account", "day"}, "acct.close_has": {"account"}, "acct.close_owes": {"account"},
    "acct.close_tied": {"account"}, "acct.close_zero": {"account"}, "acct.role_pick": {"account"},
    "acct.notmine_has": {"account"}, "acct.notmine_none": {"account"}, "acct.notmine_tied": {"account"},
    "acct.notmine_after": {"account"}, "acct.src_none": {"account"},
    "acct.remove_btn": {"account"}, "acct.remove_owes": {"account", "amount", "change"}, "acct.remove_after": {"account"},
    "acct.remove_tied": {"account", "what"}, "acct.add_same_name": {"name"},
    "acct.stmt_gap_fix": {"account", "months"}, "acct.stmt_gap_gone": {"account", "months"},
    "shell.pill_empty_title": {"month"}, "shell.pill_partial_title": {"month"},
    "cat.detail_usual_note": {"cat"}, "cat.detail_its_median": {"cat"}, "cat.detail_vs_usual": {"cat"},
    "ref.pick": {"merchant"}, "ref.all_months": {"merchant", "cat"},
    "set.lang.why": {"lang"},
}
POINTING = {
    "en": re.compile(r"\b(this|that|these|those|it|its)\b", re.I),
    "fr": re.compile(r"\b(ce|cet|cette|ces|celui-ci|celle-ci|son|sa|ses)\b", re.I),
    "zh": re.compile(r"该|此|其(?!他)|它|这个|那个|这种|这一|本月"),
}


class SaidByName(unittest.TestCase):
    def test_every_language_names_the_thing(self):
        for k, names in NAMED.items():
            for lang in ("en", "zh", "fr"):
                s = WORDS[k][lang]
                self.assertTrue(names <= set(re.findall(r"\{(\w+)\}", s)), (k, lang, s))
                self.assertIsNone(POINTING[lang].search(s), (k, lang, s))

    def test_the_page_passes_the_name_in(self):
        for k, names in NAMED.items():
            if k.startswith("acct.src_"):
                calls = re.findall(r'T\("acct\.src_" \+ srcOf\(a\),\s*\{([^}]*)\}', PAGE)
            elif k in ("acct.stmt_gap_fix", "acct.stmt_gap_gone"):
                calls = re.findall(r'"acct\.stmt_gap_fix"\),?\s*\{([^}]*)\}|"acct\.stmt_gap_fix",\s*\{([^}]*)\}', PAGE)
                calls = ["".join(c) for c in calls]
            else:
                calls = re.findall(r'T\("' + re.escape(k) + r'",\s*\{([^}]*)\}', PAGE)
            self.assertTrue(calls, k + ": the page never passes it a name")
            for args in calls:
                given = {m.group(1) or m.group(2) for m in re.finditer(r"(?:^|,)\s*(?:(\w+)\s*:|(\w+)\s*(?=,|$))", args)}
                self.assertTrue(names <= given, (k, args))


class FormalChinese(unittest.TestCase):
    # the whole zh table: written Chinese, the register of a bank's or a tax app's, and no pointer
    # word (2026-12-18, the maintainer: 「一起改成正式说法」, then 「甲：先改再发」). The panel's table
    # is held the same way in test_named_not_pointed.
    SPOKEN = re.compile("放进|放到|认出|手填|手动填写|看不出|没写|进了|(?<![识类])别的|自己的|没认|读不了|只收|不认得"
                        "|还付了|还有|吧|去检查|去设置|得人来|东西|没能|好了|先不用|不用了|过完|拿(?!大)|啥|咋"
                        "|清掉|改成|算出|请填|(?<!完)整月|只看|几岁|那时|写在")
    POINTER = re.compile("这|那|该|(?<!因)此|它|其(?!他|余)")

    def test_every_chinese_line_is_formal_and_names_what_it_means(self):
        bad = []
        for k, v in WORDS.items():
            z = v["zh"].replace("土耳其", "")      # a country's name, not a pointer
            if self.SPOKEN.search(z) or self.POINTER.search(z):
                bad.append(f"{k}: {v['zh']}")
        self.assertEqual(bad, [])

    def test_the_settings_table_is_formal_too(self):
        # Settings › Your numbers takes its names and lines from settings.py, not strings.json
        # (2026-12-22, testing 329ba79: 「随便花、不分类别的额度。」 was still there)
        import _paths as P  # noqa: F401  puts the update-dashboard scripts on sys.path
        import settings
        bad = [f"{r['key']}.{part}: {r[part]['zh']}" for r in settings.TABLE for part in ("name", "why")
               if self.SPOKEN.search(r[part]["zh"]) or self.POINTER.search(r[part]["zh"])
               or re.search("几岁|那时|发多少|随便|扣完|转去|长多少|不用付", r[part]["zh"])]
        self.assertEqual(bad, [])

    def test_the_reader_is_ni_not_nin(self):
        # the page calls the user 你 everywhere; 您 crept into a few import notes
        self.assertEqual([k for k, v in WORDS.items() if "您" in v["zh"]], [])


if __name__ == "__main__":
    unittest.main()
