# From the paper notebooks to the dashboard

The figures are Figures 2 to 7 of Kopp et al. (2023).

## 1. Original notebooks

[pkjr002/facts, notebooks/GMD_Paper_Notebooks](https://github.com/pkjr002/facts/tree/main/notebooks/GMD_Paper_Notebooks):
one notebook per figure, with helper `.py` files and text tables of file names.

What made them hard to reuse:

- The data folder is written into the helper code, so they read one location only:

  ```python
  dataFOLDER = '/projects/kopp/facts-experiments/{arg2}/coupling.{arg1}/output/'.format(arg1=scenario,arg2=EXPDATE)
  ```

- The run is picked by a date number: `EXPDATE = 221217`.
- Figure 2 picks its plot panels by scenario name, with `if ss == 'ssp126'` and `eval`, so another scenario needs
  code edits.

## 2. One notebook per figure, rewritten

In [`notebooks/`](../notebooks).

- You set `EXPERIMENT_ROOT` to your own folder.
- Scenarios, years and percentiles are settings at the top.
- Loading and plotting are functions.

What was still a problem: six notebooks, with the same functions copied between them (for example Figures 4 and 7).

## 3. One combined notebook

[`Gmd_notebooks_Combined.ipynb`](../Gmd_notebooks_Combined.ipynb): all six figures, with the shared code moved into
[`src/`](../src). A fix is made once.

What was still a problem: changing a station, a year or the units means editing a cell and running it again.

## 4. Dashboard

[`dashboard.py`](../dashboard.py): the same `src/` code, with menus in place of edited cells. It adds PDF, Python
and Excel downloads, and a table page that gives the numbers without drawing figures.
