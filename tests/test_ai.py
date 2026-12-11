"""Tests for ai.py without calling the API: a stand-in `anthropic` module answers instead.

    py -m unittest tests.test_ai
"""

import json
import sys
import types
import unittest

from jobalert import ai


def fake_anthropic(answer, stop_reason="end_turn", error=None):
    """A stand-in for the anthropic package that returns `answer` (a dict) as the model's JSON."""
    mod = types.ModuleType("anthropic")
    for name in ("AnthropicError", "APIStatusError", "APIConnectionError", "AuthenticationError",
                 "PermissionDeniedError", "RateLimitError"):
        setattr(mod, name, type(name, (Exception,), {}))
    mod.sent = {}

    class Messages:
        def create(self, **kw):
            mod.sent.update(kw)
            if error:
                raise getattr(mod, error)("boom")
            block = types.SimpleNamespace(type="text", text=json.dumps(answer))
            return types.SimpleNamespace(stop_reason=stop_reason, content=[block])

    class Anthropic:
        def __init__(self, api_key=None):
            mod.sent["api_key"] = api_key
            self.beta = types.SimpleNamespace(messages=Messages())

    mod.Anthropic = Anthropic
    return mod


class Suggest(unittest.TestCase):
    def run_with(self, answer, profile=None, cfg=None, **kw):
        mod = fake_anthropic(answer, **kw)
        old = sys.modules.get("anthropic")
        sys.modules["anthropic"] = mod
        try:
            return ai.suggest("Built Playwright tests in TypeScript for a fintech app.",
                              profile or {"roles": ["sqa"], "skills": ["playwright"]}, cfg), mod.sent
        finally:
            if old is None:
                sys.modules.pop("anthropic", None)
            else:
                sys.modules["anthropic"] = old

    def test_keeps_only_new_catalog_items(self):
        out, sent = self.run_with({"roles": ["sqa", "fullstack", "nonsense"],
                                   "skills": ["playwright", "typescript", "made_up"],
                                   "keywords": ["Automation Engineer", " ", "Automation Engineer"],
                                   "focus": " Look for test automation roles. "})
        self.assertEqual(out["roles"], ["fullstack"])        # sqa already chosen, nonsense unknown
        self.assertEqual(out["skills"], ["typescript"])      # playwright already known
        self.assertEqual(out["keywords"], ["Automation Engineer"])
        self.assertEqual(out["focus"], "Look for test automation roles.")
        self.assertEqual(sent["model"], ai.MODEL)
        self.assertEqual(sent["output_config"]["format"]["type"], "json_schema")
        self.assertIn("<cv>", sent["messages"][0]["content"])

    def test_key_from_config(self):
        _, sent = self.run_with({"roles": [], "skills": [], "keywords": [], "focus": ""},
                                cfg={"ai": {"api_key": "k-123"}})
        self.assertEqual(sent["api_key"], "k-123")

    def test_refusal_and_errors(self):
        empty = {"roles": [], "skills": [], "keywords": [], "focus": ""}
        with self.assertRaisesRegex(ai.AIError, "declined"):
            self.run_with(empty, stop_reason="refusal")
        with self.assertRaisesRegex(ai.AIError, "refused"):
            self.run_with(empty, error="AuthenticationError")
        with self.assertRaisesRegex(ai.AIError, "no CV text"):
            ai.suggest("  ", {"roles": ["sqa"]})

    def test_schema_lists_catalog_ids(self):
        s = ai._schema()
        self.assertIn("sqa", s["properties"]["roles"]["items"]["enum"])
        self.assertIn("playwright", s["properties"]["skills"]["items"]["enum"])
        self.assertFalse(s["additionalProperties"])


class Apply(unittest.TestCase):
    def test_adds_only_what_was_accepted(self):
        p = {"roles": ["sqa"], "skills": ["playwright"], "extra_keywords": ["QA"]}
        s = {"roles": ["fullstack"], "skills": ["typescript"], "keywords": ["QA", "SDET"]}
        out = ai.apply(p, s, roles=False)
        self.assertEqual(out["roles"], ["sqa"])
        self.assertEqual(out["skills"], ["playwright", "typescript"])
        self.assertEqual(out["extra_keywords"], ["QA", "SDET"])
        self.assertEqual(p["skills"], ["playwright"])  # the original isn't changed


if __name__ == "__main__":
    unittest.main()
