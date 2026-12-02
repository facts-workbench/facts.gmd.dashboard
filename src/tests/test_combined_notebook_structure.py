import ast
from pathlib import Path
import re
import unittest

import nbformat


NOTEBOOK = (
    Path(__file__).resolve().parents[2] / "Gmd_notebooks_Combined.ipynb"
)


class CombinedNotebookStructureTests(unittest.TestCase):
    def test_figure_order_is_complete(self):
        notebook = nbformat.read(NOTEBOOK, as_version=4)
        figures = []

        for cell in notebook.cells:
            if cell.cell_type != "markdown":
                continue

            match = re.search(r"\bFig([2-7])\s+-", cell.source)

            if match:
                figures.append(int(match.group(1)))

        self.assertEqual(figures, [2, 3, 4, 5, 6, 7])

    def test_reusable_functions_and_classes_live_in_src(self):
        notebook = nbformat.read(NOTEBOOK, as_version=4)
        definitions = []

        for cell in notebook.cells:
            if cell.cell_type != "code":
                continue

            source = "\n".join(
                line
                for line in cell.source.splitlines()
                if not line.lstrip().startswith(("%", "!"))
            )
            tree = ast.parse(source)

            definitions.extend(
                node.name
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            )

        self.assertEqual(definitions, [])
        self.assertNotIn(
            "combined-helpers",
            [cell.id for cell in notebook.cells],
        )


if __name__ == "__main__":
    unittest.main()
