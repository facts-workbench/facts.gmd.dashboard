# FACTS GMD figures dashboard

Draws Figures 2 to 7 of the FACTS GMD paper from your own FACTS run. It runs on your own computer and nothing
leaves it.

## Setup

You need git and Python 3.11 or 3.12.

1. Install:

   ```bash
   git clone https://github.com/facts-workbench/facts.gmd.dashboard.git
   cd facts.gmd.dashboard
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Start, from this folder:

   ```bash
   streamlit run dashboard.py
   ```

3. In the sidebar, paste your **Experiment root** and press Enter. It is the folder that holds your runs:

   ```
   exp.alt.emis/
     coupling.ssp126/output/*.nc
     coupling.ssp585/output/*.nc
   ```

The browser opens at `http://localhost:8501`. Stop with Ctrl+C. Next time, run `source .venv/bin/activate` in this
folder, then step 2.

Do not run it on a shared HPC node: other users of the node could open the page.

## Use

1. Pick scenarios and stations in the sidebar.
2. Tick figures under **Figures**. Set years and units above each one.
3. Download the PDF, the Python script or the Excel table under each figure.

The **Component table** page gives the numbers without drawing figures.

A downloaded script runs with the environment active and needs this folder to stay where it is:

```bash
python ~/Downloads/<downloaded-file>.py
```

## Notebook

`Gmd_notebooks_Combined.ipynb` draws the same figures. To use it:

```bash
pip install jupyterlab ipywidgets
```

```bash
jupyter lab Gmd_notebooks_Combined.ipynb
```

## Problems

| You see | Do this |
| --- | --- |
| `Not started: this dashboard only runs on localhost` | Start it from this folder |
| `streamlit: command not found` | `source .venv/bin/activate` |
| No runs listed | Pick the folder one level above `coupling.*` |

## Credits

Tarun Theegela, Praveen Kumar and Bob Kopp. Figures follow Kopp et al. (2023), Geosci. Model Dev., 16,
https://doi.org/10.5194/gmd-16-7461-2023.
