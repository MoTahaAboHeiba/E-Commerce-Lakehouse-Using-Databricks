"""Tests for the BI assets: dashboard definition and Power BI connection files."""

import json
import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DASHBOARD = os.path.join(REPO_ROOT, "Docs", "ecommerce_dashboard.lvdash.json")
POWER_QUERY = os.path.join(
    REPO_ROOT, "Scripts", "BI", "powerbi_databricks_queries.pq"
)
POWER_BI_DOC = os.path.join(REPO_ROOT, "Docs", "PowerBI_Setup.md")

HOST = "dbc-859c054d-8189.cloud.databricks.com"
HTTP_PATH = "/sql/1.0/warehouses/48c9f5d12f5ab658"
VIEWS = (
    "vw_monthly_sales_trend",
    "vw_revenue_by_country",
    "vw_category_product_performance",
)


def read_text(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


class DashboardDefinitionTests(unittest.TestCase):
    def setUp(self):
        with open(DASHBOARD, "r", encoding="utf-8") as handle:
            self.dashboard = json.load(handle)

    def datasets(self):
        return {dataset["name"]: dataset for dataset in self.dashboard["datasets"]}

    def widgets(self):
        return [
            widget
            for page in self.dashboard["pages"]
            for widget in page["layout"]
        ]

    def test_has_one_dataset_per_gold_view(self):
        queries = "\n".join(
            line
            for dataset in self.datasets().values()
            for line in dataset["queryLines"]
        )
        for view in VIEWS:
            with self.subTest(view=view):
                self.assertIn(view, queries)
                self.assertIn("`e-commerce-databricks-project`", queries)
                self.assertIn("`gold_layer`", queries)

    def test_has_the_required_visualization_types(self):
        types = {
            widget["widget"]["spec"].get("widgetType")
            for widget in self.widgets()
            if "spec" in widget.get("widget", {})
        }
        self.assertIn("line", types)
        self.assertIn("bar", types)
        self.assertIn("table", types)

    def test_every_widget_points_at_a_known_dataset(self):
        for widget in self.widgets():
            for query in widget.get("widget", {}).get("queries", []):
                with self.subTest(widget=widget["widget"]["name"]):
                    self.assertIn(
                        query["query"]["datasetName"], self.datasets()
                    )

    def test_dashboard_contains_no_secrets(self):
        text = read_text(DASHBOARD)
        self.assertNotIn("dapi", text)
        self.assertNotIn("token", text.lower())
        self.assertNotIn("password", text.lower())


class PowerQueryTests(unittest.TestCase):
    def setUp(self):
        self.text = read_text(POWER_QUERY)

    def test_uses_connection_settings_without_a_secret(self):
        self.assertIn(HOST, self.text)
        self.assertIn(HTTP_PATH, self.text)
        self.assertIn("e-commerce-databricks-project", self.text)
        self.assertIn("gold_layer", self.text)
        self.assertIn("DatabricksMultiCloud.Catalogs", self.text)
        self.assertNotIn("dapi", self.text)
        self.assertNotIn("password", self.text.lower())

    def test_has_a_query_for_every_gold_view(self):
        for view in VIEWS:
            with self.subTest(view=view):
                self.assertIn(view, self.text)
                self.assertIn(
                    'Kind = "Table"', self.text
                )

    def test_queries_navigate_catalog_then_schema_then_table(self):
        self.assertIn('Kind = "Database"', self.text)
        self.assertIn('Kind = "Schema"', self.text)
        self.assertIn('Kind = "Table"', self.text)

    def test_queries_cast_the_numeric_columns(self):
        self.assertIn("Int64.Type", self.text)
        self.assertIn("Table.TransformColumnTypes", self.text)


class PowerBiDocumentationTests(unittest.TestCase):
    def setUp(self):
        self.text = read_text(POWER_BI_DOC)

    def test_documents_the_sql_warehouse_endpoint(self):
        self.assertIn(HOST, self.text)
        self.assertIn(HTTP_PATH, self.text)

    def test_ships_dax_measures(self):
        for measure in (
            "Total Revenue",
            "Revenue MoM %",
            "Revenue YTD",
            "Country Revenue",
            "Product Revenue",
            "Revenue Share of Category",
        ):
            with self.subTest(measure=measure):
                self.assertIn(measure, self.text)

    def test_docs_contain_no_secrets(self):
        self.assertNotIn("dapi", self.text)
        self.assertNotIn("password", self.text.lower())


if __name__ == "__main__":
    unittest.main()
