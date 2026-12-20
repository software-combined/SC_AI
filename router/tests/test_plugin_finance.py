"""SCG finance plugin stays installed, dual-runtime and well-formed."""
import json
import re
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT.parent / "plugins/finance/scg-finance"
SKILL = PLUGIN / "skills/finance-analyst"


class FinancePluginTest(unittest.TestCase):
    def test_marketplace_entry_and_codex_manifest_resolve_inside_package(self):
        marketplace = json.loads((ROOT.parent / ".agents/plugins/marketplace.json").read_text())
        entries = {entry["name"]: entry for entry in marketplace["plugins"]}
        self.assertIn("scg-finance", entries)
        self.assertEqual((ROOT.parent / entries["scg-finance"]["source"]["path"]).resolve(), PLUGIN)
        manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["name"], "scg-finance")
        self.assertEqual(manifest["repository"], "https://github.com/software-combined/SC_AI")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+(?:\+[A-Za-z0-9.-]+)?$")

    def test_claude_manifest_matches_codex_name_and_version(self):
        codex = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        claude = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())
        self.assertEqual(claude["name"], codex["name"])
        self.assertEqual(claude["version"], codex["version"])

    def test_skill_front_matter_and_runbook_links_resolve(self):
        skill = (SKILL / "SKILL.md").read_text()
        head = skill.split("---")[1]
        self.assertIn("name: finance-analyst", head)
        self.assertIn("description:", head)
        self.assertIn("updates.md", skill)
        for markdown in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
            for target in re.findall(r"\]\(([^)]+)\)", markdown.read_text()):
                path = target.split("#")[0]
                if path and "://" not in path:
                    resolved = (markdown.parent / path).resolve()
                    self.assertTrue(resolved.is_relative_to(PLUGIN), target)
                    self.assertTrue(resolved.is_file(), target)

    def test_updates_guide_is_the_shared_copy(self):
        review = ROOT.parent / "plugins/development/scg-review/references/updates.md"
        self.assertEqual((SKILL / "references/updates.md").read_bytes(), review.read_bytes())

    def sqlite_example(self, table):
        guide = (SKILL / "references/netsuite-suiteql-patterns.md").read_text()
        query, = [q for q in re.findall(r"```sql\n(.*?)```", guide, re.S) if table in q]
        self.assertRegex(query, r"\) \w+\nWHERE ROWNUM <= 1000\nORDER BY")
        return query.replace("WHERE ROWNUM <= 1000", "")

    def test_month_lookup_keeps_locked_open_months_and_orders_by_end_date(self):
        query = self.sqlite_example("accountingperiod").replace("<AS_OF>", "2025-06-30")
        with closing(sqlite3.connect(":memory:")) as db:
            # ISO dates sort lexically. The fixture is smaller than the connector cap.
            db.create_function("TO_DATE", 2, lambda value, mask: value)
            db.executescript("""
                CREATE TABLE accountingperiod(
                    id, startdate, enddate, closed, alllocked, isposting,
                    isquarter, isyear, isadjust, arlocked, aplocked
                );
                INSERT INTO accountingperiod(id, startdate, enddate, closed, alllocked,
                    isposting, isquarter, isyear, isadjust) VALUES
                    (75,'2025-04-01','2025-04-30','T','T','T','F','F','F'),
                    (20,'2025-05-01','2025-05-31','T','T','T','F','F','F'),
                    (11,'2025-06-01','2025-06-30','F','T','T','F','F','F'),
                    (12,'2025-06-30','2025-06-30','T','T','T','F','F','T'),
                    (13,'2025-04-01','2025-06-30','T','T','F','T','F','F'),
                    (14,'2024-07-01','2025-06-30','T','T','F','F','T','F'),
                    (15,'2025-07-01','2025-07-31','T','T','T','F','F','F');
            """)
            rows = db.execute(query).fetchall()
        self.assertEqual([(r[0], r[3], r[4]) for r in rows], [
            (11, "F", "T"), (20, "T", "T"), (75, "T", "T"),
        ])

    def test_posted_movements_isolate_period_book_and_subsidiary(self):
        # Execute the published example against fictional rows. SQLite checks
        # the joins and arithmetic, not the live role, schema or SuiteQL dialect.
        query = self.sqlite_example("transactionaccountingline")
        query = re.sub(r"\btransaction\b", '"transaction"', query)
        query = query.replace("<PERIOD_IDS>", "5,6").replace("<BOOK_ID>", "1").replace("<SUBSIDIARY_ID>", "10")
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE "transaction"(id, postingperiod, posting);
                INSERT INTO "transaction" VALUES (1,5,'T'),(2,6,'T'),(3,6,'F'),(4,7,'T'),(5,6,'T');
                CREATE TABLE transactionline("transaction", id, subsidiary);
                INSERT INTO transactionline VALUES
                    (1,1,10),(1,2,10),(2,1,10),(2,2,10),(2,3,20),(3,1,10),(4,1,10),(5,1,10);
                CREATE TABLE transactionaccountingline(
                    "transaction", transactionline, account, accountingbook, posting, amount
                );
                INSERT INTO transactionaccountingline VALUES
                    (1,1,'A',1,'T',400),(1,2,'B',1,'T',90),
                    (2,1,'A',1,'T',150),(2,2,'C',1,'T',60),
                    (3,1,'A',1,'F',300),(4,1,'A',1,'T',200),
                    (2,1,'A',2,'T',150),(2,3,'A',1,'T',900),(2,1,'A',1,'F',75),
                    (5,1,'D',1,'T',NULL),(5,1,'D',1,'T',-15);
            """)
            rows = db.execute(query).fetchall()
        self.assertCountEqual(rows, [
            (5, 'A', 1, 1, 400), (5, 'B', 1, 1, 90),
            (6, 'A', 1, 1, 150), (6, 'C', 1, 1, 60), (6, 'D', 2, 1, -15),
        ])


if __name__ == "__main__":
    unittest.main()
