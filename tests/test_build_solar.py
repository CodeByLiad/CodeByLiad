import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from build_solar import assign_moons, pick_comets, streaks, wrap  # noqa: E402


def day(count):
    return {"contributionCount": count}


class WrapTest(unittest.TestCase):
    def test_short_text_is_one_line(self):
        self.assertEqual(wrap("hello world", 20, 3), ["hello world"])

    def test_overflow_gets_ellipsis(self):
        lines = wrap("one two three four five six", 9, 2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("…"))


class StreaksTest(unittest.TestCase):
    def test_longest_and_current(self):
        self.assertEqual(streaks([day(1), day(1), day(1), day(0), day(2), day(3)]), (2, 3))

    def test_empty_today_keeps_current_streak(self):
        self.assertEqual(streaks([day(0), day(4), day(1), day(0)]), (2, 2))

    def test_broken_streak_is_zero(self):
        self.assertEqual(streaks([day(3), day(0), day(0)]), (0, 1))


class AssignMoonsTest(unittest.TestCase):
    repos = [
        {"name": "old-kt", "language": "Kotlin", "pushed_at": "2026-01-01T00:00:00Z"},
        {"name": "new-kt", "language": "Kotlin", "pushed_at": "2026-11-01T00:00:00Z"},
        {"name": "Tidyra", "language": "Kotlin", "pushed_at": "2025-01-01T00:00:00Z"},
        {"name": "lockout", "language": "Dart", "pushed_at": "2026-05-01T00:00:00Z"},
        {"name": "script", "language": "Shell", "pushed_at": "2026-11-20T00:00:00Z"},
        {"name": "docs", "language": None, "pushed_at": "2026-11-21T00:00:00Z"},
    ]

    def test_featured_first_then_recent_capped(self):
        moons = assign_moons(["Kotlin", "Dart", "HTML"], self.repos, ["Tidyra", "lockout"])
        self.assertEqual(moons["Kotlin"], ["Tidyra", "new-kt"])
        self.assertEqual(moons["Dart"], ["lockout"])
        self.assertEqual(moons["HTML"], [])

    def test_repos_without_planet_are_skipped(self):
        moons = assign_moons(["Kotlin"], self.repos, [])
        self.assertNotIn("script", sum(moons.values(), []))


class PickCometsTest(unittest.TestCase):
    def test_skips_moons_and_orders_by_recent_push(self):
        repos = AssignMoonsTest.repos
        comets = pick_comets(repos, taken=["Tidyra", "new-kt", "lockout"], limit=3)
        self.assertEqual(comets, ["docs", "script", "old-kt"])

    def test_featured_comes_first(self):
        comets = pick_comets(AssignMoonsTest.repos, taken=[], limit=2, featured=["old-kt"])
        self.assertEqual(comets, ["old-kt", "docs"])

    def test_respects_limit(self):
        self.assertEqual(len(pick_comets(AssignMoonsTest.repos, taken=[], limit=2)), 2)


if __name__ == "__main__":
    unittest.main()
