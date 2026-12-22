import unittest

from streamlit.testing.v1 import AppTest


class DashboardTests(unittest.TestCase):
    def test_dashboard_pages_render_saved_data_and_disclaimer(self) -> None:
        app = AppTest.from_file("dashboard/app.py").run()
        self.assertFalse(app.exception)
        self.assertTrue(
            any("Educational use only, not financial advice." in item.value
                for item in app.warning)
        )
        self.assertTrue(any("Market symbols" in item.label for item in app.metric))

        for page in ("Market data", "Macro data"):
            app.radio[0].set_value(page).run()
            self.assertFalse(app.exception)
            self.assertTrue(
                any("Educational use only, not financial advice." in item.value
                    for item in app.warning)
            )


if __name__ == "__main__":
    unittest.main()
