"""Screenshots of the portal for reviewing a change: the About page and each module's opening screen, on a laptop
sized and a phone sized window, with an axe core accessibility check on each of those screens. Used by
.github/workflows/screenshots.yml; run it yourself with the app running:

    streamlit run openscience.py --server.headless true &
    pip install playwright && python -m playwright install chromium
    python scripts/screenshots.py http://localhost:8501 screenshots/ path/to/axe.min.js

The third argument is optional for a local run. The workflow downloads the pinned axe core release below from the
npm registry and checks its integrity hash before this script runs it in the browser. The check is report only:
violations are counted by impact in accessibility.md and accessibility.json beside the screenshots, and appended
to the GitHub Actions run summary when GITHUB_STEP_SUMMARY is set. Existing violations never fail the run.
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

PAGES = [("about", "")] + [(f"module-{n}", f"?module={n}") for n in range(1, 8)]
# A heading in the main area: the sidebar's headings are hidden while it's closed on a phone (#161).
MAIN_HEADING = "[data-testid=stMain] [data-testid=stHeading], [data-testid=stMain] h1, [data-testid=stMain] h2"
SIZES = {"laptop": (1280, 2000), "phone": (390, 2400)}
IMPACTS = ("critical", "serious", "moderate", "minor", "unknown")

# Update these together with AXE_VERSION and AXE_INTEGRITY in .github/workflows/screenshots.yml.
# The tarball URL must use the workflow's version and the integrity hashes must match.
AXE_VERSION = "4.14.1"
AXE_TARBALL_URL = "https://registry.npmjs.org/axe-core/-/axe-core-4.14.1.tgz"
AXE_INTEGRITY = "sha512-FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ=="

AXE_RUN = """async () => {
  const results = await axe.run(document, {resultTypes: ["violations"]});
  return results.violations.map((violation) => ({
    id: violation.id,
    impact: violation.impact,
    help: violation.help,
    helpUrl: violation.helpUrl,
    nodes: violation.nodes.map((node) => node.target.join(" ")),
  }));
}"""


def impact_of(violation: dict) -> str:
    impact = violation.get("impact")
    return impact if impact in IMPACTS else "unknown"


def count_by_impact(violations: list) -> Counter:
    return Counter(impact_of(violation) for violation in violations)


def element_count(violations: list) -> int:
    return sum(len(violation.get("nodes") or []) for violation in violations)


def totals(results: list) -> Counter:
    counts = Counter()
    for result in results:
        counts.update(count_by_impact(result.get("violations") or []))
    return counts


def _cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def _target(target) -> str:
    text = _cell(target).replace("`", "'")
    return text if len(text) <= 120 else text[:117] + "..."


def render_summary(results: list, axe_error: str = "") -> str:
    counts = totals(results)
    elements = sum(element_count(result.get("violations") or []) for result in results)
    lines = [
        "## Accessibility check (axe core)",
        "",
        f"axe core {AXE_VERSION} checked the About page and each module opening screen at laptop and phone "
        "sizes, in the same browser visit as each screenshot. This is report only: existing violations do "
        "not fail the workflow.",
        "",
    ]
    if axe_error:
        lines += [f"The accessibility check could not run: {_cell(axe_error)}", ""]
    elif not results:
        lines += ["The accessibility check did not run. Pass the path to axe.min.js to enable it.", ""]
    else:
        lines += [
            f"**{sum(counts.values())} rule violations** affecting **{elements} elements**: "
            + ", ".join(f"{counts[impact]} {impact}" for impact in IMPACTS if counts[impact])
            + ("." if sum(counts.values()) else "none found."),
            "",
            "| Page | Size | Critical | Serious | Moderate | Minor | Unknown | Rules | Elements |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for result in results:
            violations = result.get("violations") or []
            page_counts = count_by_impact(violations)
            lines.append(
                f"| {_cell(result.get('page', ''))} | {_cell(result.get('size', ''))} | "
                + " | ".join(str(page_counts[impact]) for impact in IMPACTS)
                + f" | {len(violations)} | {element_count(violations)} |"
            )
        lines.append(
            "| **All pages** | **Both sizes** | "
            + " | ".join(f"**{counts[impact]}**" for impact in IMPACTS)
            + f" | **{sum(counts.values())}** | **{elements}** |"
        )
        lines.append("")
        for impact in IMPACTS:
            by_rule = {}
            for result in results:
                for violation in result.get("violations") or []:
                    if impact_of(violation) == impact:
                        rule = violation.get("id", "unknown rule")
                        by_rule.setdefault(rule, []).append((result, violation))
            if not by_rule:
                continue
            lines += [f"### {impact.capitalize()} impact", ""]
            for rule, occurrences in by_rule.items():
                first = occurrences[0][1]
                help_url = first.get("helpUrl") or ""
                label = _cell(rule)
                if help_url.startswith("https://"):
                    label = f"[{label}]({help_url})"
                lines += [f"#### {label}", "", _cell(first.get("help", "")), ""]
                for result, violation in occurrences:
                    nodes = violation.get("nodes") or []
                    line = (
                        f"* {_cell(result.get('page', ''))} ({_cell(result.get('size', ''))}): "
                        f"{len(nodes)} {'element' if len(nodes) == 1 else 'elements'}"
                    )
                    if nodes:
                        examples = ", ".join(f"`{_target(node)}`" for node in nodes[:3])
                        line += f". Example targets: {examples}"
                        if len(nodes) > 3:
                            line += f", and {len(nodes) - 3} more in accessibility.json"
                    lines.append(line + ".")
                lines.append("")
        errors = [result for result in results if result.get("error")]
        if errors:
            lines += ["### Pages the check could not finish", ""]
            lines += [
                f"* {_cell(result.get('page', ''))} ({_cell(result.get('size', ''))}): {_cell(result['error'])}"
                for result in errors
            ]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_report(folder: Path, results: list, axe_error: str = "", step_summary: str = "") -> str:
    summary = render_summary(results, axe_error)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "accessibility.md").write_text(summary, encoding="utf8")
    report = {
        "axeVersion": AXE_VERSION,
        "reportOnly": True,
        "totalsByImpact": {impact: totals(results)[impact] for impact in IMPACTS},
        "results": results,
    }
    if axe_error:
        report["error"] = axe_error
    (folder / "accessibility.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf8") as handle:
            handle.write(summary)
    return summary


def run_axe(page, axe_source: str) -> list:
    page.add_script_tag(content=axe_source)
    return page.evaluate(AXE_RUN)


def main(base: str, out: str, axe_path: str = "") -> int:
    from playwright.sync_api import sync_playwright

    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    axe_source = ""
    axe_error = ""
    if axe_path:
        try:
            axe_source = Path(axe_path).read_text(encoding="utf8")
        except OSError as error:
            axe_error = f"could not read {axe_path}: {error}"
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, (w, h) in SIZES.items():
            for name, query in PAGES:
                page = browser.new_page(viewport={"width": w, "height": h})  # a fresh visit each time
                page.goto(base.rstrip("/") + "/" + query, wait_until="networkidle", timeout=90000)
                page.wait_for_selector(MAIN_HEADING, timeout=90000)
                page.wait_for_timeout(2500)  # let Streamlit finish drawing
                page.screenshot(path=str(folder / f"{name}-{size}.png"))
                if axe_source:
                    result = {"page": name, "size": size, "violations": []}
                    try:
                        result["violations"] = run_axe(page, axe_source)
                    except Exception as error:  # report only, and the screenshot is already saved
                        result["error"] = str(error)
                    results.append(result)
                page.close()
        browser.close()
    summary = write_report(folder, results, axe_error, os.environ.get("GITHUB_STEP_SUMMARY", ""))
    print(summary)
    return 0  # violations are reported, never a reason to fail this run


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
