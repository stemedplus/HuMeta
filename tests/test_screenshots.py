# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The screenshots run also reports axe core violations by impact, without failing on existing problems."""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("screenshots", ROOT / "scripts" / "screenshots.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

RESULTS = [
    {"page": "about", "size": "laptop", "violations": [
        {"id": "color-contrast", "impact": "serious", "help": "Text | must contrast",
         "helpUrl": "https://dequeuniversity.com/rules/axe/4.14/color-contrast",
         "nodes": ["#a", "#b", "#c", "#d"]},
        {"id": "image-alt", "impact": "critical", "help": "Images must have alternate text",
         "helpUrl": "https://dequeuniversity.com/rules/axe/4.14/image-alt", "nodes": ["img.logo"]},
    ]},
    {"page": "module-1", "size": "phone", "violations": [
        {"id": "heading-order", "impact": None, "help": "Headings should increase by one",
         "helpUrl": "", "nodes": ["h3"]},
    ]},
    {"page": "module-2", "size": "phone", "violations": [], "error": "page closed"},
]


def test_counts_violations_by_impact():
    assert dict(S.totals(RESULTS)) == {"serious": 1, "critical": 1, "unknown": 1}
    assert S.element_count(RESULTS[0]["violations"]) == 5


def test_summary_reports_by_impact_per_page_and_overall():
    summary = S.render_summary(RESULTS)
    assert "**3 rule violations** affecting **6 elements**: 1 critical, 1 serious, 1 unknown." in summary
    assert "| about | laptop | 1 | 1 | 0 | 0 | 0 | 2 | 5 |" in summary
    assert "| module-1 | phone | 0 | 0 | 0 | 0 | 1 | 1 | 1 |" in summary
    assert "| **All pages** | **Both sizes** | **1** | **1** | **0** | **0** | **1** | **3** | **6** |" in summary
    assert "### Critical impact" in summary and "### Serious impact" in summary
    assert "Text \\| must contrast" in summary  # a pipe in help text cannot break the table
    assert "and 1 more in accessibility.json" in summary
    assert "module-2 (phone): page closed" in summary
    assert "report only" in summary


def test_summary_groups_each_rule_across_pages_and_sizes():
    contrast = RESULTS[0]["violations"][0]
    results = [
        RESULTS[0],
        {"page": "about", "size": "phone", "violations": [{**contrast, "nodes": ["#phone"]}]},
        {"page": "module-1", "size": "phone", "violations": [{**contrast, "nodes": ["#title"]}]},
    ]
    summary = S.render_summary(results)
    assert summary.count("[color-contrast](") == 1
    assert summary.count("Text \\| must contrast") == 1
    assert summary.count("[image-alt](") == 1
    section = summary.split("[color-contrast](")[1]
    assert "about (laptop): 4 elements" in section
    assert "about (phone): 1 element" in section
    assert "module-1 (phone): 1 element" in section
    assert "`#phone`" in section and "`#title`" in section
    assert "| about | phone | 0 | 1 | 0 | 0 | 0 | 1 | 1 |" in summary


def test_summary_when_nothing_is_found_or_the_check_did_not_run():
    clean = S.render_summary([{"page": "about", "size": "laptop", "violations": []}])
    assert "**0 rule violations**" in clean and "none found" in clean
    assert "did not run" in S.render_summary([])
    assert "could not run: no such file" in S.render_summary([], "no such file")


def test_write_report_saves_files_and_appends_to_the_run_summary(tmp_path):
    step_summary = tmp_path / "summary.md"
    step_summary.write_text("Earlier step\n", encoding="utf8")
    summary = S.write_report(tmp_path / "shots", RESULTS, step_summary=str(step_summary))
    assert (tmp_path / "shots" / "accessibility.md").read_text(encoding="utf8") == summary
    report = json.loads((tmp_path / "shots" / "accessibility.json").read_text(encoding="utf8"))
    assert report["axeVersion"] == S.AXE_VERSION and report["reportOnly"] is True
    assert report["totalsByImpact"] == {"critical": 1, "serious": 1, "moderate": 0, "minor": 0, "unknown": 1}
    assert step_summary.read_text(encoding="utf8") == "Earlier step\n" + summary


def test_run_axe_injects_the_pinned_source_and_returns_violations():
    class Page:
        def add_script_tag(self, content):
            self.source = content

        def evaluate(self, script):
            assert "axe.run" in script and "violations" in script
            return RESULTS[0]["violations"]

    page = Page()
    assert S.run_axe(page, "axe source") == RESULTS[0]["violations"]
    assert page.source == "axe source"


def test_workflow_downloads_the_same_pinned_axe_core_and_keeps_the_push_guard():
    workflow = (ROOT / ".github" / "workflows" / "screenshots.yml").read_text(encoding="utf8")
    assert f'AXE_VERSION: "{S.AXE_VERSION}"' in workflow
    assert f'AXE_INTEGRITY: "{S.AXE_INTEGRITY}"' in workflow
    assert "https://registry.npmjs.org/axe-core/-/axe-core-${AXE_VERSION}.tgz" in workflow
    assert S.AXE_TARBALL_URL.endswith(f"axe-core-{S.AXE_VERSION}.tgz")
    assert "did not match the pinned integrity hash" in workflow
    assert '"$RUNNER_TEMP/axe-core/axe.min.js"' in workflow
    # Screenshots are only pushed back for pull requests from this repository, as before.
    assert "github.event.pull_request.head.repo.full_name == github.repository" in workflow
    assert "persist-credentials: false" in workflow


def test_main_screenshots_every_page_and_never_fails_on_violations(tmp_path, monkeypatch):
    visited = []

    class Page:
        def goto(self, url, **kwargs):
            visited.append(url)

        def wait_for_selector(self, *args, **kwargs):
            pass

        def wait_for_timeout(self, *args):
            pass

        def screenshot(self, path):
            Path(path).write_bytes(b"png")

        def add_script_tag(self, content):
            assert content == "axe source"

        def evaluate(self, script):
            return RESULTS[0]["violations"]

        def close(self):
            pass

    class Browser:
        def new_page(self, viewport):
            return Page()

        def close(self):
            pass

    class Chromium:
        def launch(self):
            return Browser()

    class Playwright:
        chromium = Chromium()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    module = types.ModuleType("playwright.sync_api")
    module.sync_playwright = Playwright
    package = types.ModuleType("playwright")
    package.sync_api = module
    monkeypatch.setitem(sys.modules, "playwright", package)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", module)
    step_summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(step_summary))
    axe = tmp_path / "axe.min.js"
    axe.write_text("axe source", encoding="utf8")

    assert S.main("http://localhost:8501", str(tmp_path / "shots"), str(axe)) == 0
    assert len(visited) == len(S.PAGES) * len(S.SIZES)
    assert visited[0].endswith("/") and any(url.endswith("?module=7") for url in visited)
    assert len(list((tmp_path / "shots").glob("*.png"))) == len(visited)
    report = json.loads((tmp_path / "shots" / "accessibility.json").read_text(encoding="utf8"))
    assert len(report["results"]) == len(visited)
    assert report["totalsByImpact"]["critical"] == len(visited)
    assert "Accessibility check (axe core)" in step_summary.read_text(encoding="utf8")
