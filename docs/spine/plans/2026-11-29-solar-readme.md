# Solar-System README Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-dev (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Animated solar-system profile README generated from live GitHub data.

**Architecture:** A single generator, `scripts/build_solar.py`, made of pure helpers plus SVG builders. It fetches data, writes `assets/*.svg`, and a daily workflow re-runs it. The README references the SVGs by relative path.

**Tech Stack:** Python 3.12 standard library, SVG/SMIL, GitHub Actions.

## Global Constraints
- Use only the Python standard library. No pip installs.
- SVGs embed the avatar as a base64 data URI and use system fonts only. No external resources inside an SVG.
- No X link and no GitSkins credit. The contact is the email mdliad.se@gmail.com.
- Project cards have no images.

**Security constraints:** no secrets in code. The token is read from the `GITHUB_TOKEN` env var only. The workflow uses the built-in token with `contents: write` and no other permissions.

---

### Task 1: Generator with pure helpers (test-first)

**Files:**
- Create: `scripts/build_solar.py`
- Test: `tests/test_build_solar.py`

**Interfaces:**
- Produces: `wrap(text: str, width: int, max_lines: int) -> list[str]`, `streaks(days: list[dict]) -> tuple[int, int]` (current, longest), `assign_moons(planets: list[str], repos: list[dict], featured: list[str], per_planet: int = 2) -> dict[str, list[str]]`, and `main()`, which writes `assets/*.svg`.

- [ ] Write unittest cases for `wrap` (ellipsis on overflow), `streaks` (today empty does not break the current streak), and `assign_moons` (featured first, then most recently pushed, at most 2 per planet, only repos whose language is a planet).
- [ ] Run `python -m unittest discover -s tests`. Expected: FAIL (module missing).
- [ ] Implement the generator per the spec.
- [ ] Run the tests. Expected: PASS.
- [ ] Run `GITHUB_TOKEN=$(gh auth token) python scripts/build_solar.py`, parse every SVG with `xml.etree`, and screenshot them in a browser.
- [ ] Commit.

### Task 2: Workflow and README

**Files:**
- Create: `.github/workflows/solar.yml`
- Modify: `README.md` (full rewrite)

- [ ] Workflow: cron `17 3 * * *`, `workflow_dispatch`, and push on `scripts/**`. Steps: checkout, setup-python 3.12, run the tests, run the generator, then commit `assets/` if anything changed.
- [ ] README: stacked, centered SVGs. Moon cards 2 per row, each linked to its repo (no link for VantaTrack). Caption line, then contact links.
- [ ] Commit, run the whole-branch review, push.
