"""Notebook and pipeline sanity tests for the E-Commerce Lakehouse project."""

import glob
import json
import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def notebook_paths(pattern="Scripts/**/*.ipynb"):
    return sorted(glob.glob(os.path.join(REPO_ROOT, pattern), recursive=True))


def load_notebook(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def notebook_text(nb):
    return "\n".join("".join(cell.get("source", [])) for cell in nb["cells"])


class NotebookFormatTests(unittest.TestCase):
    def test_every_notebook_is_valid_json(self):
        paths = notebook_paths()
        self.assertGreater(len(paths), 0, "no notebooks found")
        for path in paths:
            with self.subTest(path=path):
                nb = load_notebook(path)
                self.assertIn("cells", nb)
                self.assertIn("nbformat", nb)
                self.assertGreater(len(nb["cells"]), 0)


class AuditColumnTests(unittest.TestCase):
    def test_silver_notebooks_add_dwh_load_date(self):
        paths = notebook_paths("Scripts/Silver Layer/*.ipynb")
        self.assertGreater(len(paths), 0)
        for path in paths:
            with self.subTest(path=path):
                self.assertIn("dwh_load_date", notebook_text(load_notebook(path)))

    def test_gold_notebooks_add_dwh_load_date(self):
        paths = notebook_paths("Scripts/Gold Layer/*.ipynb")
        self.assertGreater(len(paths), 0)
        for path in paths:
            with self.subTest(path=path):
                nb = load_notebook(path)
                if "Analytical_Views" in path:
                    continue
                self.assertIn("dwh_load_date", notebook_text(nb))


class IncrementalLoadTests(unittest.TestCase):
    def test_bronze_uses_merge_and_initial_load_fallback(self):
        text = notebook_text(load_notebook(
            os.path.join(REPO_ROOT, "Scripts", "Bronze Layer", "Bronze.ipynb")
        ))
        self.assertIn("MERGE INTO", text)
        self.assertIn("table_exists", text)
        self.assertIn("saveAsTable", text)

    def test_silver_notebooks_use_merge(self):
        paths = notebook_paths("Scripts/Silver Layer/*.ipynb")
        for path in paths:
            with self.subTest(path=path):
                text = notebook_text(load_notebook(path))
                self.assertIn("MERGE INTO", text)
                self.assertIn("BUSINESS_KEYS", text)

    def test_gold_products_merge_on_unique_key(self):
        text = notebook_text(load_notebook(
            os.path.join(REPO_ROOT, "Scripts", "Gold Layer",
                         "Gold_Dim_products.ipynb")
        ))
        self.assertIn("BUSINESS_KEYS = ['product_id']", text)

    def test_silver_customers_deduplicate_before_merge(self):
        paths = [
            os.path.join(REPO_ROOT, "Scripts", "Silver Layer",
                         "Silver_CRM_Customer_info.ipynb"),
            os.path.join(REPO_ROOT, "Scripts", "Silver Layer",
                         "Silver_Customer_info.ipynb"),
        ]
        for path in paths:
            with self.subTest(path=path):
                text = notebook_text(load_notebook(path))
                self.assertIn("row_number()", text)
                self.assertIn("_row_rank", text)

    def test_gold_notebooks_use_merge(self):
        paths = notebook_paths("Scripts/Gold Layer/*.ipynb")
        for path in paths:
            if "Analytical_Views" in path:
                continue
            with self.subTest(path=path):
                text = notebook_text(load_notebook(path))
                self.assertIn("MERGE INTO", text)
                self.assertIn("BUSINESS_KEYS", text)


class TableReferenceTests(unittest.TestCase):
    def test_gold_reads_the_tables_silver_writes(self):
        paths = notebook_paths("Scripts/Gold Layer/*.ipynb")
        for path in paths:
            if "Analytical_Views" in path:
                continue
            with self.subTest(path=path):
                text = notebook_text(load_notebook(path))
                for stale in (
                    "crm_customer_info",
                    "crm_product_info",
                    "crm_sales_details",
                    "erp_customer_location",
                ):
                    self.assertNotIn(stale, text)
        fact = notebook_text(load_notebook(
            os.path.join(REPO_ROOT, "Scripts", "Gold Layer",
                         "Gold_Fact_Sales.ipynb")
        ))
        self.assertIn("silver_layer.Sales_Details", fact)
        self.assertIn("sales.customer_id = customer.customer_id", fact)

    def test_fact_sales_uses_one_product_version_per_number(self):
        fact = notebook_text(load_notebook(
            os.path.join(REPO_ROOT, "Scripts", "Gold Layer",
                         "Gold_Fact_Sales.ipynb")
        ))
        self.assertIn("partition by product_number", fact)
        self.assertIn("_version_rank = 1", fact)

    def test_orchestration_resolves_project_root_without_hard_coded_user(self):
        for name in ("silver_orchestration.ipynb", "gold_orchestration.ipynb"):
            with self.subTest(name=name):
                text = notebook_text(load_notebook(
                    os.path.join(REPO_ROOT, "Scripts", "Orchestration", name)
                ))
                self.assertIn("project_root", text)
                self.assertIn("PROJECT_ROOT", text)
                self.assertNotIn("mohamed-aboheiba", text)
                self.assertNotIn("/Users/", text)


class ValidationLayerTests(unittest.TestCase):
    def setUp(self):
        path = os.path.join(
            REPO_ROOT, "Scripts", "Orchestration",
            "silver_to_gold_validation.ipynb",
        )
        self.text = notebook_text(load_notebook(path))

    def test_checks_required_business_keys(self):
        for key in ("customer_id", "product_number", "order_number"):
            self.assertIn(key, self.text)

    def test_checks_row_counts_and_null_thresholds(self):
        self.assertIn("count()", self.text)
        self.assertIn("max_null_ratio", self.text)
        self.assertIn("isNull()", self.text)

    def test_raises_on_failure(self):
        self.assertIn("raise", self.text)
        self.assertIn("failures", self.text)

    def test_gold_orchestration_runs_validation_first(self):
        text = notebook_text(load_notebook(
            os.path.join(REPO_ROOT, "Scripts", "Orchestration",
                         "gold_orchestration.ipynb")
        ))
        self.assertIn("silver_to_gold_validation", text)
        self.assertLess(
            text.find("silver_to_gold_validation"),
            text.find("Gold_Dim_products"),
        )


class AnalyticalViewsTests(unittest.TestCase):
    def test_reports_reference_gold_models(self):
        text = notebook_text(load_notebook(
            os.path.join(REPO_ROOT, "Scripts", "Gold Layer",
                         "Gold_Analytical_Views.ipynb")
        ))
        self.assertIn("vw_monthly_sales_trend", text)
        self.assertIn("vw_revenue_by_country", text)
        self.assertIn("vw_category_product_performance", text)
        self.assertIn("gold_sales", text)
        self.assertIn("Dim_customers", text)
        self.assertIn("Dim_products", text)


if __name__ == "__main__":
    unittest.main()
