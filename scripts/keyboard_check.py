"""Keyboard check: Tab must never land on a control nobody can see (#161).

Opens HuMeta in a real browser at phone, tablet and laptop widths, presses Tab through the page, and fails if focus
ever lands on something off the screen (for example inside a closed sidebar). It also checks that the sidebar can
still be opened and used from the keyboard on a phone.

Run by .github/workflows/screenshots.yml after the app starts:  python scripts/keyboard_check.py http://localhost:8501
"""

from __future__ import annotations

import os
import sys

SIZES = {"phone": (390, 844), "tablet": (768, 844), "laptop": (1366, 844)}
PAGES = [("About", ""), ("Module 1", "?module=1")]
MAX_TABS = 120

# Where focus is after each Tab: on screen or not, inside the sidebar or not, and a short label for the report.
FOCUS_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return {body: true};
  const r = el.getBoundingClientRect();
  const sb = el.closest('section[data-testid="stSidebar"]');
  const label = (el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || el.tagName).trim().slice(0, 60);
  const style = getComputedStyle(el);
  return {label, inSidebar: !!sb, left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width,
          height: r.height, vw: innerWidth, vh: innerHeight, hidden: style.visibility === 'hidden'};
}"""


# Temporary: what the sidebar looks like in this Streamlit version, to target the fix.
SIDEBAR_JS = """() => { const s = document.querySelector('[data-testid=stSidebar]'); if (!s) return 'none';
  const cs = getComputedStyle(s); const r = s.getBoundingClientRect();
  const attrs = el => [...el.attributes].map(a => a.name + '=' + String(a.value).slice(0, 80)).join(' ');
  return 'section: ' + attrs(s) + ' | parent: ' + s.parentElement.tagName + ' ' + attrs(s.parentElement) +
    ' | vis=' + cs.visibility + ' left=' + Math.round(r.left) + ' w=' + Math.round(r.width) +
    ' | our style present: ' + [...document.querySelectorAll('style')].some(x => x.textContent.includes('aria-expanded')); }"""


def off_screen(stop: dict) -> bool:
    """A focus stop the person can't see: outside the window sideways, zero-sized, or hidden."""
    if stop.get("body"):
        return False
    if stop.get("hidden"):
        return True
    if stop.get("width", 0) <= 0 and stop.get("height", 0) <= 0:
        return True
    return stop["right"] <= 0 or stop["left"] >= stop["vw"]


def hidden_stops(stops: list) -> list:
    """The labels of every stop that can't be seen, in order."""
    return [s.get("label", "?") for s in stops if off_screen(s)]


def report(results: list) -> str:
    lines = ["## Keyboard check", "", "Tab through each page: focus must never land on something off the screen.", "",
             "| Page | Size | Tab stops | Hidden stops | Result |", "|---|---|---|---|---|"]
    for r in results:
        ok = not r["hidden"] and not r.get("error")
        lines.append(f"| {r['page']} | {r['size']} | {r['stops']} | {len(r['hidden'])} | {'pass' if ok else 'FAIL'} |")
    for r in results:
        if r["hidden"]:
            lines.append(f"\n**{r['page']}, {r['size']}:** hidden stops: " + ", ".join(r["hidden"][:25]))
        if r.get("error"):
            lines.append(f"\n**{r['page']}, {r['size']}:** {r['error']}")
    return "\n".join(lines) + "\n"


def tab_through(page) -> list:
    # Start from the top of the page with nothing focused (Streamlit's <body> can't be clicked directly).
    page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); window.scrollTo(0, 0); }")
    stops, seen = [], []
    for _ in range(MAX_TABS):
        page.keyboard.press("Tab")
        stop = page.evaluate(FOCUS_JS)
        key = (stop.get("label"), round(stop.get("left", 0)), round(stop.get("top", 0)))
        if seen and key == seen[0]:
            break  # back to the first stop: the whole page has been visited
        seen.append(key)
        stops.append(stop)
    return stops


def sidebar_opens(page) -> str:
    """On a phone: the Expand sidebar button is reachable, opens the sidebar, and its buttons can then be focused."""
    button = page.locator('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button').first
    if not button.count():
        return "no Expand sidebar button found"
    button.focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(800)
    first = page.locator('section[data-testid="stSidebar"] button').first
    first.focus()
    stop = page.evaluate(FOCUS_JS)
    if not stop.get("inSidebar") or off_screen(stop):
        return "after opening the sidebar, its first button still couldn't be focused on screen"
    return ""


def main(base: str) -> int:
    from playwright.sync_api import sync_playwright

    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, (w, h) in SIZES.items():
            for name, query in PAGES:
                page = browser.new_page(viewport={"width": w, "height": h})
                page.goto(base.rstrip("/") + "/" + query, wait_until="networkidle", timeout=90000)
                page.wait_for_selector("[data-testid=stHeading], h1, h2", timeout=90000)
                page.wait_for_timeout(2500)
                try:
                    if size == "phone" and name == "About":
                        print("SIDEBAR DOM:", page.evaluate(SIDEBAR_JS))
                    stops = tab_through(page)
                    result = {"page": name, "size": size, "stops": len(stops), "hidden": hidden_stops(stops)}
                    if size == "phone" and name == "About":
                        result["error"] = sidebar_opens(page)
                except Exception as error:  # report it, and fail the check, rather than stop
                    result = {"page": name, "size": size, "stops": 0, "hidden": [], "error": f"check could not run: {error}"[:300]}
                results.append(result)
                page.close()
        browser.close()
    text = report(results)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as handle:
            handle.write(text)
    return 1 if any(r["hidden"] or r.get("error") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
