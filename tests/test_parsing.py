"""Offline tests for the report parser. Run: python -m unittest discover tests"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parsing import parse_ideas  # noqa: E402

# Shape copied from a real GPT-4o run (colon inside the bold label).
SAMPLE = """---

## 🔥 Top 10 Trending Content Ideas

### 1. "How AI Agents Are Changing PM Workflows"
**Content Type:** Article / LinkedIn post
**Trend Strength:** 📈 Rising
**Why It's Trending:** New agent releases are changing how PMs plan work. Case studies are circulating.
**Target Audience:** Mid-level and senior product managers
**Unique Angle:** Before and after workflow diagrams
**Keywords to Target:** `AI workflow`, `PM automation`
**Source:** https://example.com/ai-agents-pm.

---

### 2. Top 5 AI Agents Every PM Should Try
**Content Type**: Video
**Trend Strength**: 🔥 Viral
**Why It's Trending**: Review videos are getting high engagement.
**Target Audience**: PMs exploring tools
**Unique Angle**: Hands-on comparison
**Keywords to Target**: `best AI for PMs`
**Source**: See https://example.com/video-review)

---

## 📈 Trend Analysis Summary

Practical walkthroughs beat abstract takes.

---
"""

FIELDS = ["content_type", "trend_strength", "why_trending",
          "target_audience", "unique_angle", "keywords", "source"]


class ParseIdeasTest(unittest.TestCase):
    def setUp(self):
        self.ideas, self.summary = parse_ideas(SAMPLE)

    def test_finds_every_idea(self):
        self.assertEqual(len(self.ideas), 2)

    def test_all_fields_filled_for_both_label_styles(self):
        for idea in self.ideas:
            for field in FIELDS:
                self.assertTrue(idea[field], f"{field} empty in {idea['title']}")

    def test_values(self):
        first, second = self.ideas
        self.assertEqual(first["title"], '"How AI Agents Are Changing PM Workflows"')
        self.assertIn("Rising", first["trend_strength"])
        self.assertIn("Viral", second["trend_strength"])
        self.assertEqual(first["content_type"], "Article / LinkedIn post")

    def test_source_url_trailing_punctuation_stripped(self):
        self.assertEqual(self.ideas[0]["source"], "https://example.com/ai-agents-pm")
        self.assertEqual(self.ideas[1]["source"], "https://example.com/video-review")

    def test_summary(self):
        self.assertTrue(self.summary.startswith("## 📈 Trend Analysis Summary"))
        self.assertIn("Practical walkthroughs", self.summary)

    def test_empty_input(self):
        self.assertEqual(parse_ideas(""), ([], ""))


if __name__ == "__main__":
    unittest.main()
