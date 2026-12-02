"""Machine-readable validation workbooks for the GMD notebooks."""

import pandas as pd


def export_validation_excel(rows, columns, target):
    """Write one typed, filterable validation table.

    target is a filename, or a binary buffer such as io.BytesIO; the
    dashboard passes a buffer so the workbook never touches disk.
    Returns target.
    """
    table = pd.DataFrame(rows, columns=columns)

    with pd.ExcelWriter(target, engine="openpyxl") as writer:
        table.to_excel(writer, sheet_name="Validation", index=False)
        sheet = writer.sheets["Validation"]
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        for column in sheet.columns:
            width = max(len(str(cell.value or "")) for cell in column) + 2
            sheet.column_dimensions[column[0].column_letter].width = min(width, 30)

    return target


def excel_download_button(rows, columns, filename):
    """Display a button that writes an Excel file and links to it."""
    # Notebook only. Imported here so the dashboard can use this module
    # without ipywidgets installed.
    import ipywidgets as widgets
    from IPython.display import FileLink, display

    button = widgets.Button(description="Download Excel", icon="download")
    status = widgets.Output()

    def download(_):
        with status:
            status.clear_output()
            path = export_validation_excel(rows, columns, filename)
            display(FileLink(str(path), result_html_prefix="Saved: "))

    button.on_click(download)
    display(widgets.VBox([button, status]))

    return button
