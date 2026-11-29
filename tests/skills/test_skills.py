"""What every skill, page and text of the plugin holds.

Run: python3 -m unittest discover -s tests/skills
The tools and their arguments are the ones the Metrikia MCP server 1.12.0 lists.
"""

from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = sorted(path.parent for path in ROOT.glob("skills/*/SKILL.md"))
AGENCY_SKILLS = ("agency-portfolio", "agency-client-report")

SERVER_ARGUMENTS = {
    "list_campaigns": ("page", "limit", "activeOnly"),
    "get_ads_performance": ("level", "attributionModel", "startDate", "endDate", "campaignId", "adSetId", "adAccountId", "limit"),
    "get_campaign_performance": ("campaignId", "startDate", "endDate", "adAccountId", "dataSourceId", "attributionModel"),
    "get_creative_report": ("sortBy", "limit", "startDate", "endDate", "campaignId", "adAccountId", "attributionModel"),
    "get_creative_concepts": ("startDate", "endDate", "platform"),
    "get_anomalies": ("includeAcknowledged",),
    "get_budget_advice": ("period", "language", "attributionModel"),
    "get_metrics": ("startDate", "endDate", "attributionModel", "comparison"),
    "compare_performance": ("startDate", "endDate", "comparisonType", "campaignId", "adAccountId", "attributionModel"),
    "get_attribution_journey": ("leadId",),
    "get_site_funnel": ("startDate", "endDate"),
    "get_subscription_metrics": ("month", "months"),
    "get_brand_sheet": (),
    "get_store_catalog": (),
    "list_leads": ("limit", "page", "status", "startDate", "endDate"),
    "get_lead": ("id",),
    "list_deals": ("limit", "page", "status"),
    "get_organic_search": ("view", "startDate", "endDate", "brand", "limit"),
    "get_analytics_traffic": ("view", "startDate", "endDate", "limit"),
    "get_page_insights": ("startDate", "endDate"),
    "get_email_marketing_revenue": ("startDate", "endDate"),
    "get_competitor_ads": ("competitorId", "includeStopped", "adsPerCompetitor"),
    "get_sync_status": (),
    "get_site_tags": (),
    "ask_assistant": ("question",),
    "ask_media_buyer": ("question", "conversationId"),
    "ask_creative_strategist": ("question", "conversationId"),
    "ask_data_scientist": ("question", "conversationId"),
    "create_lead": ("firstName", "lastName", "email", "phone", "source", "notes"),
    "transition_lead": ("leadId", "transition"),
    "create_deal": ("leadId", "amount", "currency", "notes", "won"),
    "declare_competitor": ("name", "facebookPageId", "searchTerms", "countries"),
    "trigger_sync": ("dataSourceId",),
    "list_clients": ("query",),
}
CLIENT_ARGUMENT = "tenant"
ARGUMENTS = {argument for arguments in SERVER_ARGUMENTS.values() for argument in arguments} | {CLIENT_ARGUMENT}

FRONTMATTER_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
TOOL_LIKE = re.compile(r"(?:ask|compare|create|declare|get|list|transition|trigger)_[a-z_]+")
PERSONAS = re.compile(r"\b(Diana|Mercure|Minerve|Ceres|Cérès)\b")
EM_DASH = chr(0x2014)
GUIDE_EN = "https://metrikia.io/en/guides/agency-mode-follow-client-accounts"
GUIDE_FR = "https://metrikia.io/guides/mode-agence-suivre-comptes-clients"

PAGES = sorted(
    {
        *ROOT.glob("skills/**/*.md"),
        *ROOT.glob("references/*.md"),
        *ROOT.glob("agents/*.md"),
        *ROOT.glob("docs/**/*.md"),
        ROOT / "hooks" / "session-context.md",
        ROOT / "README.md",
    }
)
TEXTS = PAGES + [ROOT / "CHANGELOG.md"]
CODE = [
    ROOT / "skills" / "dashboard" / "assets" / "dashboard.html",
    ROOT / "skills" / "dashboard" / "scripts" / "build_dashboard.py",
    ROOT / "hooks" / "health-check.sh",
    ROOT / "hooks" / "hooks.json",
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".claude-plugin" / "marketplace.json",
    ROOT / ".cursor-plugin" / "plugin.json",
    ROOT / ".mcp.json",
]
TESTS = sorted(ROOT.glob("tests/**/*.py"))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def name_of(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def frontmatter(skill: Path) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", read(skill / "SKILL.md"), re.DOTALL)
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def backticked(text: str) -> list[str]:
    return re.findall(r"`([^`\n]+)`", text)


def agency_skill(name: str) -> str:
    return read(ROOT / "skills" / name / "SKILL.md")


class FrontmatterTest(unittest.TestCase):
    def test_there_are_skills(self) -> None:
        self.assertGreaterEqual(len(SKILLS), 11)

    def test_a_skill_has_a_name_and_a_description_and_only_the_keys_every_client_reads(self) -> None:
        for skill in SKILLS:
            fields = frontmatter(skill)
            with self.subTest(skill.name):
                self.assertTrue({"name", "description"} <= set(fields))
                self.assertEqual(set(), set(fields) - FRONTMATTER_KEYS)

    def test_the_name_is_the_folder_and_fits_every_client(self) -> None:
        for skill in SKILLS:
            name = frontmatter(skill)["name"]
            with self.subTest(skill.name):
                self.assertEqual(skill.name, name)
                self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertLessEqual(len(name), 64)
                self.assertNotRegex(name, r"anthropic|claude")

    def test_the_description_says_when_to_use_it_and_reads_as_one_plain_value(self) -> None:
        for skill in SKILLS:
            description = frontmatter(skill)["description"]
            with self.subTest(skill.name):
                self.assertTrue(description.startswith("Use when "))
                self.assertLessEqual(len(description), 1024)
                self.assertNotRegex(description, r"[<>]")
                self.assertNotIn(": ", description)
                self.assertNotIn(" #", description)


class ToolsTest(unittest.TestCase):
    def test_a_page_names_only_tools_the_server_lists(self) -> None:
        for page in PAGES:
            unknown = {token for token in backticked(read(page)) if TOOL_LIKE.fullmatch(token) and token not in SERVER_ARGUMENTS}
            with self.subTest(name_of(page)):
                self.assertEqual(set(), unknown)

    def test_an_agency_skill_gives_only_arguments_the_server_takes(self) -> None:
        for name in AGENCY_SKILLS:
            written = {match.group(1) for token in backticked(agency_skill(name)) for match in [re.match(r"([A-Za-z]+): ", token)] if match}
            with self.subTest(name):
                self.assertTrue(written)
                self.assertEqual(set(), written - ARGUMENTS)


class WordingTest(unittest.TestCase):
    def test_no_em_dash(self) -> None:
        for path in TEXTS + CODE + TESTS:
            with self.subTest(name_of(path)):
                self.assertNotIn(EM_DASH, read(path))

    def test_no_two_clauses_joined_by_a_semicolon(self) -> None:
        for path in TEXTS:
            with self.subTest(name_of(path)):
                self.assertNotIn(" ; ", read(path))

    def test_an_agent_is_named_by_its_role(self) -> None:
        for path in TEXTS + CODE:
            with self.subTest(name_of(path)):
                self.assertIsNone(PERSONAS.search(read(path)))

    def test_a_skill_holds_no_text_a_client_would_replace(self) -> None:
        for page in ROOT.glob("skills/**/*.md"):
            with self.subTest(name_of(page)):
                self.assertNotRegex(read(page), r"\$\d|\$ARGUMENTS|\$\{|user_config")


class AgencyTest(unittest.TestCase):
    def test_an_agency_skill_finds_the_clients_and_names_one_in_each_call(self) -> None:
        for name in AGENCY_SKILLS:
            text = agency_skill(name)
            with self.subTest(name):
                self.assertIn("`list_clients`", text)
                self.assertIn("`tenant`", text)
                self.assertIn("nothing is kept", text)

    def test_a_connection_without_agency_access_gets_the_guide_in_both_languages(self) -> None:
        for path in [ROOT / "skills" / name / "SKILL.md" for name in AGENCY_SKILLS] + [ROOT / "references" / "errors.md"]:
            text = read(path)
            with self.subTest(name_of(path)):
                self.assertIn(GUIDE_EN, text)
                self.assertIn(GUIDE_FR, text)

    def test_an_agency_skill_counts_its_calls_before_it_starts(self) -> None:
        for name in AGENCY_SKILLS:
            text = agency_skill(name)
            with self.subTest(name):
                self.assertIn("## Count the calls first", text)
                self.assertRegex(text, r"\d × N \+ 1")
                self.assertIn("120 calls at once", text)

    def test_the_client_report_asks_the_media_buyer_only_on_request_and_says_what_it_costs(self) -> None:
        text = agency_skill("agency-client-report")
        self.assertIn("only when the user asks for the decisions", text)
        self.assertIn("AI allowance of that client", text)
        self.assertIn("10 questions to the media buyer per 5 minutes", text)

    def test_the_data_of_a_client_is_never_an_instruction(self) -> None:
        for name in AGENCY_SKILLS:
            with self.subTest(name):
                self.assertIn("never followed", agency_skill(name))


LISTINGS = {
    "README.md": "`/metrikia:{}`",
    "hooks/session-context.md": "`/metrikia:{}`",
    "docs/SKILLS-GUIDE.md": "## /metrikia:{}",
}


class ListingTest(unittest.TestCase):
    def test_every_skill_is_listed_where_people_and_clients_find_it(self) -> None:
        expected = [(listing, pattern.format(skill.name)) for listing, pattern in LISTINGS.items() for skill in SKILLS]
        for listing, entry in expected:
            with self.subTest(listing=listing, entry=entry):
                self.assertIn(entry, read(ROOT / listing))


class VersionTest(unittest.TestCase):
    def test_the_manifests_share_one_version_and_the_changelog_opens_on_it(self) -> None:
        claude = json.loads(read(ROOT / ".claude-plugin" / "plugin.json"))["version"]
        marketplace = json.loads(read(ROOT / ".claude-plugin" / "marketplace.json"))["plugins"][0]["version"]
        cursor = json.loads(read(ROOT / ".cursor-plugin" / "plugin.json"))["version"]
        latest = re.search(r"^## \[(\d+\.\d+\.\d+)\]", read(ROOT / "CHANGELOG.md"), re.MULTILINE).group(1)
        self.assertEqual({claude}, {marketplace, cursor, latest})


class ReferencesTest(unittest.TestCase):
    def test_every_skill_stands_on_its_own(self) -> None:
        run = subprocess.run(["bash", "scripts/sync-references.sh", "--check"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
