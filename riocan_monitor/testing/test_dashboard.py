"""Offline checks for the workspace navigation and reviewer workflow."""
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import config
import guidance_checker
import storage


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        folder = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        for target, name, value in [
            (config, "HAS_API_KEY", False),
            (storage, "DB_PATH", str(folder / "monitor.db")),
            (storage, "LAST_RUN", str(folder / "last_run.json")),
            (guidance_checker, "REVIEWS_PATH", str(folder / "reviews.json")),
        ]:
            self.stack.enter_context(patch.object(target, name, value))
        self.network = self.stack.enter_context(patch(
            "requests.sessions.Session.request", side_effect=AssertionError("Unexpected network request")))
        self.at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=40).run()

    def assert_screen_ok(self):
        self.assertEqual([], [e.value for e in self.at.exception])
        self.assertEqual([], [e.value for e in self.at.error])
        self.network.assert_not_called()

    def change_view(self, key, value):
        next(n for n in self.at.get("button_group") if n.key == key).set_value(value).run()
        self.assert_screen_ok()

    def test_workspace_navigation_and_update_filters(self):
        self.assert_screen_ok()
        next(b for b in self.at.button if b.label == "Run checks now").click().run()
        self.assertEqual(0, storage.last_run()["errors"])
        for page in ["Updates", "Municipal activity", "Portfolio", "Digest", "Validation"]:
            self.at.radio(key="workspace").set_value(page).run()
            self.assert_screen_ok()
        self.at.radio(key="workspace").set_value("Portfolio").run()
        for view in ["Tenants", "Source documents", "Properties & regions"]:
            self.change_view("portfolio_view", view)
        self.at.radio(key="workspace").set_value("Updates").run()
        self.at.text_input[0].set_value("CSDS").run()
        self.at.radio(key="f_sort").set_value("Newest first").run()
        self.assert_screen_ok()

    def test_esg_views_evidence_search_and_saved_review(self):
        next(b for b in self.at.button if b.label == "Compare guidance").click().run()
        self.assert_screen_ok()
        next(n for n in self.at.selectbox if n.label == "Reviewer status").set_value("Needs follow-up").run()
        next(n for n in self.at.text_area if n.label == "Reviewer note").set_value("Confirm the reporting boundary.").run()
        next(b for b in self.at.button if b.label == "Save review").click().run()
        self.assertEqual("Needs follow-up", guidance_checker.get_review("gresb-ghg-scope-2026-prepared")["status"])
        self.change_view("esg_view", "Climate baseline")
        self.assertEqual(3, len(self.at.metric))
        self.change_view("esg_view", "Disclosure search")
        self.at.text_area[0].set_value("GHG operational control tenant spaces").run()
        next(b for b in self.at.button if b.label == "Find public passages").click().run()
        self.assertTrue(self.at.session_state["public_evidence_search"]["results"])
        self.assert_screen_ok()
        self.change_view("esg_view", "Guidance comparison")
        next(n for n in self.at.selectbox if n.label == "Guidance update").set_value("Enter an official guidance URL").run()
        self.assertTrue(any(n.label == "Official guidance URL" for n in self.at.text_input))
        self.assert_screen_ok()


if __name__ == "__main__":
    unittest.main()
