"""Focused regression checks for ESG evidence, citations and review state."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analyzer
import evidence_audit
import fetcher
import gap_checker
import guidance_checker
import pipeline
import riocan_docs
import storage
from config import RIOCAN_DOCS
from riocan_docs import _spreadsheet_passages


class EsgCheckerTests(unittest.TestCase):
    def test_sample_update_replays_news_without_network_or_ai(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(storage, "DB_PATH", str(Path(directory) / "monitor.db")), \
             patch.object(storage, "LAST_RUN", str(Path(directory) / "last_run.json")), \
             patch("requests.sessions.Session.request", side_effect=AssertionError("Sample mode used the network")) as network, \
             patch("analyzer._ask_ai", side_effect=AssertionError("Sample mode called AI")) as ask, \
             patch("embeddings.embed", side_effect=AssertionError("Sample mode embedded text")) as embed:
            added = pipeline.run_checks(offline=True, log=lambda _: None)
            items = storage.analysed_items()
            run = storage.last_run()
        network.assert_not_called()
        ask.assert_not_called()
        embed.assert_not_called()
        self.assertGreater(added, 0)
        self.assertTrue(any(item["checker"] == "esg" for item in items))
        self.assertEqual(0, run["errors"])
        self.assertEqual("Sample", run["mode"])

    def test_supplement_contains_the_previously_missed_disclosures(self):
        supplement = next(doc for doc in RIOCAN_DOCS if doc["id"] == "esg_supplement")
        rows = {(p["sheet"], p["cells"]): p["text"] for p in _spreadsheet_passages(supplement)}
        self.assertIn("Scope 3", rows[("Climate", "B17:C17")])
        self.assertIn("2030", rows[("Climate", "B17:C17")])
        self.assertIn("net-zero", rows[("Climate", "A19:C19")])
        sample = json.loads((Path(__file__).resolve().parents[1] / "sample_data/cached_gap_check.json").read_text())
        by_requirement = {r["requirement"]: r for r in sample["results"]}
        self.assertNotEqual("Gap", by_requirement["Scope 3 GHG emissions"]["status"])
        self.assertNotEqual("Gap", by_requirement["Climate-related targets and progress"]["status"])

    def test_scope_3_search_includes_numeric_emissions_with_year_labels(self):
        with patch.object(gap_checker, "HAS_API_KEY", False):
            passages = gap_checker.retrieve_esg_passages("Scope 3 GHG emissions")
        row = next(p for p in passages if p.get("sheet") == "Climate" and p.get("cells") == "A42:G42")
        self.assertIn("B=2019", row["text"])
        self.assertIn("F=2025", row["text"])
        self.assertIn("F42: 146173", row["text"])

    def test_numeric_scope_and_industry_tables_are_retrieved(self):
        with patch.object(gap_checker, "HAS_API_KEY", False):
            scope = gap_checker.REQUIREMENTS[5]
            industry = gap_checker.REQUIREMENTS[8]
            emissions = gap_checker.retrieve_esg_passages(scope["requirement"] + " " + scope["keywords"])
            metrics = gap_checker.retrieve_esg_passages(industry["requirement"] + " " + industry["keywords"])
        emission_rows = {p.get("cells") for p in emissions if p.get("sheet") == "Climate"}
        metric_rows = {p.get("cells") for p in metrics if p.get("sheet") == "Environment"}
        self.assertTrue({"A39:G39", "A40:G40", "A41:G41"} <= emission_rows)
        self.assertTrue({"A45:G45", "A67", "A159", "A168:G168"} <= metric_rows)

    def test_baseline_follows_supplement_links_into_annual_report(self):
        with patch.object(gap_checker, "HAS_API_KEY", False):
            governance = gap_checker.REQUIREMENTS[0]
            scenarios = gap_checker.REQUIREMENTS[2]
            gov_passages = gap_checker.retrieve_esg_passages(
                governance["requirement"] + " " + governance["keywords"], governance["annual_anchors"])
            scenario_passages = gap_checker.retrieve_esg_passages(
                scenarios["requirement"] + " " + scenarios["keywords"], scenarios["annual_anchors"])
        gov_text = " ".join(p["text"] for p in gov_passages if p["doc_id"] == "annual")
        scenario_text = " ".join(p["text"] for p in scenario_passages if p["doc_id"] == "annual")
        self.assertIn("Board of Trustees", gov_text)
        self.assertIn("President and Chief Executive Officer", gov_text)
        self.assertIn("SSP1-2.6", scenario_text)
        self.assertIn("Net-zero 2050", scenario_text)
        self.assertEqual({70}, {p["page"] for p in gov_passages if p["doc_id"] == "annual"})
        self.assertEqual({71}, {p["page"] for p in scenario_passages if p["doc_id"] == "annual"})

    def test_baseline_records_public_document_versions(self):
        versions = gap_checker.baseline_source_versions()
        self.assertEqual(3, len(versions))
        self.assertTrue(all(len(source["sha256"]) == 64 for source in versions))

    def test_missing_index_does_not_trigger_an_implicit_embedding_bill(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(riocan_docs, "INDEX_PATH", str(Path(directory) / "missing.json")), \
             patch("embeddings.embed") as embed:
            with self.assertRaisesRegex(RuntimeError, "missing or stale"):
                riocan_docs._report_vectors()
            embed.assert_not_called()

    def test_same_query_reuses_its_embedding(self):
        riocan_docs._VEC_CACHE.clear()
        riocan_docs._query_vector.cache_clear()
        with patch.object(riocan_docs, "_report_vectors", return_value=[[1.0, 0.0]]), \
             patch("embeddings.embed", return_value=[[1.0, 0.0]]) as embed:
            riocan_docs.embedding_scores("Scope 3 emissions")
            riocan_docs.embedding_scores("Scope 3 emissions")
            self.assertEqual(1, embed.call_count)
        riocan_docs._VEC_CACHE.clear()
        riocan_docs._query_vector.cache_clear()

    def test_automated_audit_resolves_real_sources_and_rejects_broken_locations(self):
        sample = json.loads((Path(__file__).resolve().parents[1] / "sample_data/cached_gap_check.json").read_text())
        valid = evidence_audit.audit_references(evidence_audit.baseline_references(sample))
        self.assertEqual(valid["checked"], valid["resolved"])
        report = next(doc for doc in RIOCAN_DOCS if doc["id"] == "esg")
        supplement = next(doc for doc in RIOCAN_DOCS if doc["id"] == "esg_supplement")
        broken = evidence_audit.audit_references([
            {"label": "Report p. 9999", "url": report["url"] + "#page=9999"},
            {"label": "Report p. 2", "url": report["url"] + "#page=3"},
            {"label": "Supplement · Climate!ZZ9999", "url": supplement["url"]},
            {"label": "Unknown p. 1", "url": "https://example.org/unknown.pdf#page=1"},
        ])
        self.assertEqual(0, broken["resolved"])
        self.assertEqual(4, len(broken["problems"]))

    def test_model_cannot_claim_coverage_without_a_valid_evidence_id(self):
        passage = {"doc_id": "esg_supplement", "doc": "2026 ESG Supplement", "page": None,
                   "sheet": "Climate", "cells": "B17:C17", "url": "https://example.org/supplement.xlsx",
                   "text": "Scope 3 target for downstream-leased assets"}
        with patch.object(analyzer, "_ask_ai", return_value={"status": "Covered", "evidence": "text",
                                                       "action": "none", "evidence_ids": ["E99"]}):
            result = analyzer.check_requirement({"area": "Metrics", "requirement": "Scope 3"}, [passage])
        self.assertEqual("Review needed", result["status"])
        self.assertEqual([], result["evidence_refs"])

    def test_guidance_comparison_uses_cited_passages_and_cache(self):
        item = {"url": "https://www.frascanada.ca/en/cssb/example", "title": "Proposed GHG guidance",
                "date": "2026-05-20", "outlet": "CSSB"}
        passage = {"doc_id": "esg_supplement", "doc": "2026 ESG Supplement", "page": None,
                   "sheet": "Climate", "cells": "A32", "url": "https://example.org/supplement.xlsx",
                   "text": "IPCC Fourth Assessment Report values were used."}
        extracted = {"stage": "Proposal", "change": "Proposed GWP value relief", "effective_date": "unknown",
                     "applicability": "Check RioCan's reporting method"}
        compared = {"finding": "Review needed", "applicability": "Unclear", "explanation": "Source uses IPCC values",
                    "review_action": "Check method", "evidence_ids": ["E1"]}
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(guidance_checker, "CHECKS_PATH", str(Path(directory) / "checks.json")), \
             patch.object(guidance_checker, "HAS_API_KEY", True), \
             patch("fetcher.get_article_text", return_value="Official disclosure guidance text " * 20), \
             patch.object(guidance_checker, "retrieve_esg_passages", return_value=[passage]), \
             patch.object(guidance_checker, "_ask_ai", side_effect=[extracted, compared]) as ask:
            result = guidance_checker.compare_monitored_update(item)
            cached = guidance_checker.compare_monitored_update(item)
            self.assertEqual(2, ask.call_count)
        self.assertEqual("Review needed", result["comparison"]["finding"])
        self.assertEqual("2026 ESG Supplement · Climate!A32", result["comparison"]["evidence_refs"][0]["label"])
        self.assertIn("Official disclosure guidance text", result["guidance"]["source_excerpt"])
        self.assertEqual(64, len(result["guidance"]["source_sha256"]))
        self.assertEqual(2, len(result["disclosure_sources"]))
        self.assertTrue(all(len(source["sha256"]) == 64 for source in result["disclosure_sources"]))
        self.assertEqual(result, cached)

    def test_prepared_gresb_example_is_source_linked_and_offline(self):
        with patch.object(guidance_checker, "_ask_ai") as ask:
            result = guidance_checker.demo_comparison("gresb")
        ask.assert_not_called()
        self.assertEqual("Prepared example", result["mode"])
        self.assertEqual("Review needed", result["comparison"]["finding"])
        self.assertIn("landlord-controlled tenant spaces", result["guidance"]["change"])
        self.assertIn("if any are affected", result["comparison"]["review_action"])
        audit = evidence_audit.audit_references(result["comparison"]["evidence_refs"])
        self.assertEqual(3, audit["resolved"])
        self.assertEqual(audit["checked"], audit["resolved"])

    def test_official_pdf_guidance_is_extracted_as_text(self):
        report = (Path(__file__).resolve().parents[1] / "data/riocan_esg_report.pdf").read_bytes()
        with patch.object(fetcher, "_download", return_value=report) as download:
            extracted = fetcher.get_article_text("https://www.gresb.com/official-update.pdf", max_chars=300)
        download.assert_called_once_with("https://www.gresb.com/official-update.pdf", binary=True)
        self.assertIn("[PDF page 1]", extracted)
        self.assertIn("RIOCAN", extracted)
        with patch.object(fetcher, "_download", return_value=report):
            focused = fetcher.get_article_text("https://www.gresb.com/official-update.pdf",
                                               max_chars=450, focus="2025 GRESB Recognition")
        self.assertIn("2025 GRESB Recognition", focused)
        self.assertIn("[PDF page 3]", focused)

    def test_focused_pdf_excludes_the_next_unrelated_update(self):
        pages = [SimpleNamespace(extract_text=lambda: "Building Certifications Summary: "
                 "The 2028 timeline changes. Reporting Impact: None in 2026. "
                 "Future Development: No other change. Reclassification of GHG Scope Summary: "
                 "Scope 3 emissions move to Scopes 1–2.")]
        with patch.object(fetcher, "_download", return_value=b"pdf"), \
             patch("pypdf.PdfReader", return_value=SimpleNamespace(pages=pages)):
            text = fetcher.get_article_text("https://www.gresb.com/updates.pdf",
                                            focus="Building Certifications")
        self.assertIn("2028 timeline", text)
        self.assertNotIn("Reclassification of GHG Scope", text)

    def test_legal_duty_wording_is_not_passed_through(self):
        text = guidance_checker._safe_applicability(
            "The GRESB update is not binding on RioCan unless it participates.")
        self.assertNotIn("binding on RioCan", text)
        self.assertIn("does not establish a legal duty", text)

    def test_social_only_update_skips_environmental_comparison(self):
        item = {"url": "https://www.gresb.com/updates", "title": "Human capital option",
                "date": "2026-01-01", "outlet": "GRESB"}
        extraction = {"stage": "Final", "change": "New human capital gender option for staff",
                      "effective_date": "2026", "applicability": "GRESB participants"}
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(guidance_checker, "CHECKS_PATH", str(Path(directory) / "checks.json")), \
             patch.object(guidance_checker, "HAS_API_KEY", True), \
             patch("fetcher.get_article_text", return_value="Official GRESB update " * 20), \
             patch.object(guidance_checker, "_ask_ai", return_value=extraction) as ask:
            result = guidance_checker.compare_monitored_update(item)
        self.assertEqual("Outside current screen", result["comparison"]["finding"])
        self.assertEqual([], result["comparison"]["evidence_refs"])
        ask.assert_called_once()

    def test_focused_pdf_isolates_a_single_amendment_bullet(self):
        pages = [SimpleNamespace(extract_text=lambda: "What changed? • Clarify Scope 3 Category 15 "
                 "measurement for financed emissions • Introduce unrelated GWP relief")]
        with patch.object(fetcher, "_download", return_value=b"pdf"), \
             patch("pypdf.PdfReader", return_value=SimpleNamespace(pages=pages)):
            text = fetcher.get_article_text("https://www.ifrs.org/amendments.pdf",
                                            focus="Scope 3 Category 15")
        self.assertIn("Clarify Scope 3", text)
        self.assertNotIn("GWP relief", text)

    def test_public_evidence_search_uses_no_model_and_returns_real_sources(self):
        with patch("embeddings.embed") as embed:
            hits = gap_checker.search_public_evidence("GHG operational control tenant spaces")
        embed.assert_not_called()
        self.assertTrue(hits)
        self.assertLessEqual(len(hits), 5)
        self.assertTrue(all(hit["excerpt"] and hit["url"] for hit in hits))
        audit = evidence_audit.audit_references(hits)
        self.assertEqual(audit["checked"], audit["resolved"])

    def test_review_status_is_persisted_separately_from_the_source(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(guidance_checker, "REVIEWS_PATH", str(Path(directory) / "reviews.json")):
            guidance_checker.save_review("example", "Needs follow-up", "Check applicability")
            self.assertEqual("Needs follow-up", guidance_checker.get_review("example")["status"])
            self.assertEqual("Check applicability", guidance_checker.get_review("example")["note"])


if __name__ == "__main__":
    unittest.main()
