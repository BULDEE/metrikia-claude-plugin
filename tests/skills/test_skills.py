"""What every skill, page and text of the plugin holds.

Run: python3 -m unittest discover -s tests/skills
The tools, their arguments, their scope and who sees them come from
mcp-server-tools.json, next to this file, built from the code of the Metrikia
MCP server release it names.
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

SERVER = json.loads((Path(__file__).with_name("mcp-server-tools.json")).read_text(encoding="utf-8"))
TOOLS = {tool["name"]: tool for tool in SERVER["tools"]}
EVERY_ACCOUNT = {name for name, tool in TOOLS.items() if tool["listed"] == "every account"}
WRITE_TOOLS = {name for name, tool in TOOLS.items() if tool["scope"] == "write"}
READ_TOOLS = {name for name in EVERY_ACCOUNT - WRITE_TOOLS if TOOLS[name]["family"] != "Agents"}
CLIENT_ARGUMENT = SERVER["clientArgument"]["name"]
ARGUMENTS = {argument for tool in TOOLS.values() for argument in tool["arguments"]} | {CLIENT_ARGUMENT}
REFERENCE_FAMILIES = {"Agents": "Agents and assistant"}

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
    ROOT / "tests" / "skills" / "mcp-server-tools.json",
]
TESTS = sorted(ROOT.glob("tests/**/*.py"))
REFERENCE = ROOT / "docs" / "TOOLS-REFERENCE.md"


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


def line_with(path: Path, marker: str) -> str:
    lines = [line for line in read(path).splitlines() if marker in line]
    if len(lines) != 1:
        raise AssertionError(f"{name_of(path)} holds {len(lines)} lines with {marker!r}, one expected")
    return lines[0]


def tools_in(line: str) -> set[str]:
    return set(TOOL_LIKE.findall(line))


def reference_sections() -> list[tuple[list[str], list[str]]]:
    """The reference split at each heading: the tools a level 3 heading names, then the lines under it."""
    sections: list[tuple[list[str], list[str]]] = []
    for line in read(REFERENCE).splitlines():
        if line.startswith("#"):
            sections.append((TOOL_LIKE.findall(line) if line.startswith("### ") else [], []))
            continue
        if sections:
            sections[-1][1].append(line)
    return sections


def parameter_rows(lines: list[str]) -> list[str]:
    """The rows of the parameter table of one section, header excluded."""
    rows: list[str] = []
    in_parameters = False
    for line in lines:
        is_header = line.startswith("| Parameter |")
        in_parameters = is_header or (in_parameters and line.startswith("|"))
        if in_parameters and not is_header:
            rows.append(line)
    return rows


def documented_arguments() -> dict[str, set[str]]:
    """The parameters each tool section of the reference documents, from its parameter table."""
    found: dict[str, set[str]] = {}
    for tools, lines in reference_sections():
        documented = {name for row in parameter_rows(lines) for name in re.findall(r"`([A-Za-z]+)`", row.split("|")[1])}
        for tool in tools:
            found[tool] = found.get(tool, set()) | documented
    return found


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
            unknown = {token for token in backticked(read(page)) if TOOL_LIKE.fullmatch(token) and token not in TOOLS}
            with self.subTest(name_of(page)):
                self.assertEqual(set(), unknown)

    def test_an_agency_skill_gives_only_arguments_the_server_takes(self) -> None:
        for name in AGENCY_SKILLS:
            written = {match.group(1) for token in backticked(agency_skill(name)) for match in [re.match(r"([A-Za-z]+): ", token)] if match}
            with self.subTest(name):
                self.assertTrue(written)
                self.assertEqual(set(), written - ARGUMENTS)


class InventoryTest(unittest.TestCase):
    def test_the_fixture_holds_the_tools_of_one_server_release(self) -> None:
        self.assertRegex(SERVER["server"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(len(TOOLS), len(SERVER["tools"]))
        self.assertEqual({"every account", "agent", "agency"}, {tool["listed"] for tool in TOOLS.values()})
        self.assertEqual({"read", "write"}, {tool["scope"] for tool in TOOLS.values()})

    def test_the_pages_count_the_tools_every_account_gets(self) -> None:
        counts = {
            "README.md": f"{len(EVERY_ACCOUNT)} tools come with every account: {len(EVERY_ACCOUNT - WRITE_TOOLS)} to read and ask, {len(WRITE_TOOLS)} to write.",
            "hooks/session-context.md": f"{len(EVERY_ACCOUNT)} tools come with every account.",
            "docs/TOOLS-REFERENCE.md": f"{len(EVERY_ACCOUNT)} tools come with every account: {len(READ_TOOLS)} read tools, `ask_assistant` and {len(WRITE_TOOLS)} write tools.",
        }
        for page, sentence in counts.items():
            with self.subTest(page):
                self.assertIn(sentence, read(ROOT / page))

    def test_the_reference_and_the_changelog_name_the_server_release_of_the_fixture(self) -> None:
        self.assertIn(f"Metrikia MCP server {SERVER['server']} lists", read(REFERENCE))
        self.assertIn(f"Metrikia MCP server {SERVER['server']}", read(ROOT / "CHANGELOG.md").split("\n## [")[1])

    def test_every_tool_of_the_server_is_named_in_the_readme_and_the_session_context(self) -> None:
        for page in ("README.md", "hooks/session-context.md"):
            named = set(backticked(read(ROOT / page)))
            with self.subTest(page):
                self.assertEqual(set(), set(TOOLS) - named)

    def test_the_reference_sorts_every_tool_in_its_family(self) -> None:
        families = {tool["family"] for tool in TOOLS.values()}
        for family in families:
            label = REFERENCE_FAMILIES.get(family, family)
            with self.subTest(family):
                listed = tools_in(line_with(REFERENCE, f"| {label} |"))
                self.assertEqual({name for name, tool in TOOLS.items() if tool["family"] == family}, listed)

    def test_the_reference_documents_each_tool_with_the_arguments_the_server_takes(self) -> None:
        documented = documented_arguments()
        for name, tool in TOOLS.items():
            with self.subTest(name):
                self.assertIn(name, documented)
                self.assertEqual(set(tool["arguments"]), documented[name])
        self.assertIn(f"| `{CLIENT_ARGUMENT}` |", read(REFERENCE))

    def test_the_write_tools_are_the_ones_that_need_the_write_permission(self) -> None:
        lines = {
            "docs/SECURITY.md": "| `mcp:write` |",
            "references/working-method.md": "The same yes comes before any tool that writes in Metrikia",
            "README.md": "**Write:**",
            "hooks/session-context.md": "**Write:**",
            "docs/TOOLS-REFERENCE.md": "| Write |",
        }
        for page, marker in lines.items():
            with self.subTest(page):
                self.assertEqual(WRITE_TOOLS, tools_in(line_with(ROOT / page, marker)))


class LeadsTest(unittest.TestCase):
    def test_the_lead_pages_count_a_period_in_one_call_with_the_dates_list_leads_takes(self) -> None:
        self.assertTrue({"startDate", "endDate"} <= set(TOOLS["list_leads"]["arguments"]))
        funnel = read(ROOT / "skills" / "lead-pipeline" / "funnel.md")
        for needed in ("`list_leads` with `startDate` and `endDate`", "`countByStatus`", "`invalid_status`"):
            with self.subTest(needed):
                self.assertIn(needed, funnel)
        for skill in ("lead-pipeline", "next-actions"):
            with self.subTest(skill):
                self.assertIn("`countByStatus`", read(ROOT / "skills" / skill / "SKILL.md"))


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
