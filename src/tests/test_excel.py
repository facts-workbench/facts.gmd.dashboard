import os
import tempfile
import unittest

from openpyxl import load_workbook

from src.excel import excel_download_button, export_validation_excel


class ExcelExportTests(unittest.TestCase):
    columns = ("scenario", "year", "value")
    rows = (
        ("ssp126", 2050, 0.25),
        ("ssp585", 2100, 1.5),
    )

    def test_export_writes_typed_filtered_validation_sheet(self):
        with tempfile.TemporaryDirectory() as directory:
            path = export_validation_excel(
                self.rows,
                self.columns,
                os.path.join(directory, "validation.xlsx"),
            )

            workbook = load_workbook(path, data_only=True)
            sheet = workbook["Validation"]

            self.assertEqual(tuple(cell.value for cell in sheet[1]), self.columns)
            self.assertEqual(tuple(cell.value for cell in sheet[2]), self.rows[0])
            self.assertEqual(tuple(cell.value for cell in sheet[3]), self.rows[1])
            self.assertEqual(sheet.freeze_panes, "A2")
            self.assertEqual(sheet.auto_filter.ref, sheet.dimensions)

    def test_download_button_writes_only_after_click(self):
        previous_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                filename = "button-export.xlsx"
                button = excel_download_button(self.rows, self.columns, filename)

                self.assertFalse(os.path.exists(filename))
                self.assertEqual(button.description, "Download Excel")

                button.click()

                self.assertTrue(os.path.exists(filename))
            finally:
                os.chdir(previous_directory)


if __name__ == "__main__":
    unittest.main()
