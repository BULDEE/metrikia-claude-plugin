"""The build of the dashboard refuses what nobody read.

Run: python3 -m unittest discover -s tests/dashboard
The account below does not exist.
"""

import copy
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "dashboard" / "scripts" / "build_dashboard.py"


def load_the_build() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_dashboard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


build = load_the_build()

ACCOUNT = {
    "lang": "en",
    "account": "Example",
    "currency": "EUR",
    "readOn": "2026-01-15",
    "period": {"start": "2026-01-08", "end": "2026-01-14"},
    "sources": {"m": {"tool": "get_metrics", "reads": "8 to 14 January"}},
    "headline": {"sentence": "Online sales reached 1000 for 250 of spend."},
    "kpis": [
        {"key": "onlineSales", "label": "Online sales", "value": 1000.0, "previous": 800.0, "format": "money", "source": "m", "field": "a"},
        {"key": "spend", "label": "Spend", "value": 250.0, "format": "money", "source": "m", "field": "b"},
        {"key": "onlineMer", "label": "Online MER", "value": 4.0, "format": "ratio", "source": "m", "field": "c", "hero": True},
    ],
    "campaigns": [
        {"name": "One", "spend": 200.0, "sales": 4, "revenue": 500.0, "roas": 2.5, "costPerSale": 50.0, "source": "m"},
    ],
}


def account(**changes: Any) -> dict:
    return {**copy.deepcopy(ACCOUNT), **copy.deepcopy(changes)}


def action(**changes: Any) -> dict:
    line = {"kind": "raise", "object": "One", "what": "20 to 25", "why": "it sells", "by": "media buyer", "stopWhen": "two days", "fromDaily": 20, "toDaily": 25, "source": "m"}
    return {**line, **changes}


def problems(data: dict) -> list:
    return build.check(data).problems


def payload(html: str) -> dict:
    return json.loads(re.search(r'id="data">(.*?)</script>', html, re.DOTALL).group(1))


class FiguresTest(unittest.TestCase):
    def test_a_page_whose_figures_add_up_is_built(self) -> None:
        self.assertEqual([], problems(account()))

    def test_a_figure_with_no_source_is_refused(self) -> None:
        data = account()
        del data["kpis"][0]["source"]
        self.assertIn("source is missing", problems(data)[0])

    def test_a_source_that_is_not_listed_is_refused(self) -> None:
        data = account()
        data["kpis"][0]["source"] = "x"
        self.assertIn("not listed", problems(data)[0])

    def test_an_amount_left_in_cents_is_refused(self) -> None:
        data = account()
        data["campaigns"][0]["spend"] = 20000
        self.assertTrue(any("roas" in problem for problem in problems(data)))

    def test_a_figure_copied_from_another_line_is_refused(self) -> None:
        data = account()
        data["kpis"][2]["value"] = 5.2
        self.assertTrue(any("onlineMer" in problem for problem in problems(data)))

    def test_campaigns_that_spend_more_than_the_account_are_refused(self) -> None:
        data = account()
        data["campaigns"].append({"name": "Two", "spend": 90.0, "source": "m"})
        self.assertTrue(any("adds up" in problem for problem in problems(data)))

    def test_a_division_rounded_by_the_tool_is_accepted(self) -> None:
        data = account(campaigns=[{"name": "One", "spend": 3197.7, "sales": 9.34, "revenue": 3155.22, "roas": 0.99, "costPerSale": 342.2, "source": "m"}])
        data["kpis"][1]["value"], data["kpis"][2]["value"] = 4000.0, 0.25
        data["headline"]["sentence"] = "Spend 4000"
        self.assertEqual([], problems(data))

    def test_a_verdict_nobody_gave_is_refused(self) -> None:
        data = account()
        data["campaigns"][0]["verdict"] = "Sells"
        self.assertTrue(any("verdictBy" in problem for problem in problems(data)))

    def test_a_period_that_is_not_made_of_days_is_refused(self) -> None:
        self.assertEqual(["period: start and end are days, as YYYY-MM-DD"], problems(account(period={"start": "1 January", "end": "2 January"})))

    def test_a_period_that_ends_before_it_starts_is_refused(self) -> None:
        self.assertEqual(["period: it ends before it starts"], problems(account(period={"start": "2026-01-14", "end": "2026-01-08"})))


class SentencesTest(unittest.TestCase):
    def test_a_number_that_is_not_on_the_page_is_refused(self) -> None:
        self.assertIn("1200", problems(account(headline={"sentence": "Sales reached 1200."}))[0])

    def test_the_change_of_a_figure_is_a_figure_of_the_page(self) -> None:
        self.assertEqual([], problems(account(headline={"sentence": "Sales rose by 25 %."})))

    def test_a_size_in_words_is_refused(self) -> None:
        self.assertIn("half", problems(account(headline={"sentence": "One ad takes half of the spend."}))[0])
        self.assertIn("moitié", problems(account(headline={"sentence": "Une pub prend la moitié."}))[0])

    def test_the_words_of_an_agent_stay_as_written(self) -> None:
        self.assertEqual([], problems(account(headline={"sentence": "From 643 to 386 a day.", "wordsOf": "m"})))


class MoneyTest(unittest.TestCase):
    def changes(self, **line: Any) -> tuple:
        data = account(actions=[action(**line)])
        return problems(data), data["actions"][0]["dailyChange"]

    def test_a_raise_moves_the_difference_of_its_budgets(self) -> None:
        self.assertEqual(([], {"min": 5, "max": 5}), self.changes())

    def test_a_raise_that_lowers_is_refused(self) -> None:
        self.assertTrue(self.changes(toDaily=10)[0])

    def test_a_start_can_spend_the_budget_it_unlocks(self) -> None:
        self.assertEqual(([], {"min": 0, "max": 625}), self.changes(kind="start", unlocksDaily=625))

    def test_a_start_whose_money_nobody_gave_is_refused(self) -> None:
        self.assertIn("unlocksDaily", self.changes(kind="start")[0][0])

    def test_a_start_may_say_its_money_is_not_known(self) -> None:
        self.assertEqual(([], None), self.changes(kind="start", moneyUnknown="no budget in the reading"))

    def test_a_pause_inside_a_budget_frees_nothing(self) -> None:
        self.assertEqual(([], {"min": 0, "max": 0}), self.changes(kind="pause", insideBudget=True))

    def test_a_pause_frees_its_own_budget(self) -> None:
        self.assertEqual(([], {"min": -20, "max": -20}), self.changes(kind="pause"))

    def test_an_action_that_adds_spend_says_when_to_stop(self) -> None:
        self.assertIn("stopWhen", self.changes(stopWhen="")[0][0])

    def test_a_total_that_is_not_the_one_of_the_lines_is_shown_beside_it(self) -> None:
        lines = [action(), action(kind="start", object="Sale", unlocksDaily=625)]
        data = account(actions=lines, planTotal={"daily": 5, "by": "The media buyer"})
        report = build.check(data)
        self.assertEqual([], report.problems)
        self.assertIn("ask the agent", report.warnings[0])
        self.assertEqual({"announced": 5, "by": "The media buyer", "min": 5, "max": 630}, data["planMismatch"])

    def test_a_total_that_is_the_one_of_the_lines_says_nothing(self) -> None:
        data = account(actions=[action()], planTotal={"daily": 5})
        self.assertEqual([], build.check(data).warnings)
        self.assertNotIn("planMismatch", data)


def client(name: str, currency: str = "EUR", **changes: Any) -> dict:
    row = {
        "name": name,
        "currency": currency,
        "level": "ok",
        "reason": "Nothing to report",
        "source": "m",
        "syncedAt": "2026-01-15T06:00:00+00:00",
        "kpis": [
            {"key": "spend", "label": "Spend", "value": 200.0, "previous": 100.0, "format": "money", "source": "m", "field": "spend"},
            {"key": "sales", "label": "Sales", "value": 800.0, "previous": 300.0, "format": "money", "source": "m", "field": "sales"},
            {"key": "mer", "label": "MER", "value": 4.0, "previous": 3.0, "format": "ratio", "source": "m", "field": "mer"},
            {"key": "salesCount", "label": "Sales counted", "value": 8, "previous": 4, "format": "number", "source": "m", "field": "allSources.current.sales"},
            {"key": "costPerSale", "label": "Cost per sale", "value": 25.0, "previous": 25.0, "format": "money", "source": "m", "field": "allSources.current.costPerSale"},
        ],
    }
    return {**row, **changes}


def portfolio(*rows: dict, **changes: Any) -> dict:
    data = account(account="Agency", kpis=[], campaigns=[], headline={"sentence": "Your clients over the week."})
    data["clients"] = list(rows)
    return {**data, **changes}


class PortfolioTest(unittest.TestCase):
    def test_a_page_of_clients_whose_figures_add_up_is_built(self) -> None:
        self.assertEqual([], problems(portfolio(client("One"), client("Two"))))

    def test_the_clients_of_one_currency_are_added_up_by_the_build(self) -> None:
        data = portfolio(client("One"), client("Two"))
        build.check(data)
        total = data["clientTotals"][0]
        self.assertEqual(("EUR", 2), (total["currency"], total["clients"]))
        self.assertEqual({"spend": 400.0, "sales": 1600.0, "salesCount": 16, "mer": 4.0, "costPerSale": 25.0}, total["value"])
        self.assertEqual({"spend": 200.0, "sales": 600.0, "salesCount": 8, "mer": 3.0, "costPerSale": 25.0}, total["previous"])

    def test_two_currencies_are_never_added(self) -> None:
        data = portfolio(client("One"), client("Two"), client("Three", "USD"))
        build.check(data)
        self.assertEqual(["EUR"], [total["currency"] for total in data["clientTotals"]])

    def test_a_currency_held_by_one_client_has_no_total(self) -> None:
        data = portfolio(client("One"), client("Two", "USD"))
        build.check(data)
        self.assertEqual([], data["clientTotals"])

    def test_a_client_figure_with_no_source_is_refused(self) -> None:
        row = client("One")
        del row["kpis"][0]["source"]
        self.assertIn("source is missing", problems(portfolio(row))[0])

    def test_a_client_mer_that_does_not_add_up_is_refused(self) -> None:
        row = client("One")
        row["kpis"][2]["value"] = 40.0
        self.assertTrue(any("clients[0] One kpis mer" in problem for problem in problems(portfolio(row))))

    def test_a_cost_per_lead_left_in_cents_is_refused(self) -> None:
        row = client("One")
        row["kpis"] += [
            {"key": "leads", "label": "Leads", "value": 10, "change": -20.0, "format": "number", "source": "m", "field": "current.leads"},
            {"key": "costPerLead", "label": "Cost per lead", "value": 2000, "format": "money", "source": "m", "field": "current.cpl"},
        ]
        self.assertTrue(any("costPerLead" in problem for problem in problems(portfolio(row))))

    def test_a_currency_that_is_not_a_code_is_refused(self) -> None:
        self.assertIn("ISO code", problems(portfolio(client("One", "euros")))[0])

    def test_a_sync_that_is_not_a_day_is_refused(self) -> None:
        self.assertIn("syncedAt", problems(portfolio(client("One", syncedAt="yesterday")))[0])

    def test_a_source_never_read_is_said(self) -> None:
        self.assertEqual([], problems(portfolio(client("One", syncedAt=None, level="broken", reason="A source never read"))))

    def test_a_page_of_clients_moves_no_money(self) -> None:
        data = portfolio(client("One"), actions=[action(object="One")])
        self.assertIn("moves no money", problems(data)[0])

    def test_a_line_to_fix_on_a_client_is_kept(self) -> None:
        line = {"kind": "fix", "object": "One", "what": "Reconnect the source", "why": "not read since 12 January", "by": "Metrikia", "source": "m"}
        self.assertEqual([], problems(portfolio(client("One"), actions=[line])))

    def test_a_sentence_may_count_the_clients_and_cite_a_total(self) -> None:
        late = client("Two", level="watch", reason="A source late")
        data = portfolio(client("One"), late, headline={"sentence": "1 of your 2 clients needs you, 400 of spend."})
        self.assertEqual([], problems(data))

    def test_a_name_of_a_client_cannot_close_the_block_of_the_data(self) -> None:
        name = "</script><img src=x onerror=alert(1)>&"
        data = portfolio(client(name))
        html = build.page(data, build.check(data))
        self.assertNotIn("<img", html)
        self.assertEqual(name, payload(html)["clients"][0]["name"])


class PageTest(unittest.TestCase):
    def test_a_name_cannot_close_the_block_of_the_data(self) -> None:
        name = "</script><img src=x onerror=alert(1)>&"
        html = build.page(account(account=name), build.Report())
        self.assertNotIn("<img", html)
        self.assertEqual(name, payload(html)["account"])

    def test_the_spend_of_a_day_is_worked_out(self) -> None:
        self.assertEqual(35.71, payload(build.page(account(), build.Report()))["spendPerDay"])

    def test_the_page_never_reads_a_text_as_html_nor_loads_anything(self) -> None:
        template = build.TEMPLATE.read_text(encoding="utf-8")
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "fetch(", "http://", "url("):
            found = template.replace("http://www.w3.org/2000/svg", "")
            self.assertNotIn(forbidden, found)
        self.assertIn("default-src 'none'", template)


if __name__ == "__main__":
    unittest.main()
