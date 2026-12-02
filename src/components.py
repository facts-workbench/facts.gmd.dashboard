"""FACTS components, modules, filename patterns and colors.

COMPONENT_FILES[component][module] = filename_pattern, used to locate
*<pattern>_globalsl.nc or *<pattern>_localsl.nc.
"""

import numpy as np


# The IPCC AR6 SPM scenario palette, five swatches. The GMD notebooks use
# these same RGB triples for both the scenario and the component figures
# ("Colors updated to match updated SPM colors", Fig3 cell 7). Do not add
# a color from outside it.
IPCC_SPM_PALETTE = {
    "cyan":     np.array([0, 173, 207]) / 255,   # SSP1-1.9
    "navy":     np.array([23, 60, 102]) / 255,   # SSP1-2.6
    "orange":   np.array([247, 148, 32]) / 255,  # SSP2-4.5
    "red":      np.array([231, 29, 37]) / 255,   # SSP3-7.0
    "dark_red": np.array([149, 27, 30]) / 255,   # SSP5-8.5
}

SSP_COLORS = {
    "ssp119": IPCC_SPM_PALETTE["cyan"],
    "ssp126": IPCC_SPM_PALETTE["navy"],
    "ssp245": IPCC_SPM_PALETTE["orange"],
    "ssp370": IPCC_SPM_PALETTE["red"],
    "ssp585": IPCC_SPM_PALETTE["dark_red"],
}

# deconto21 is orange globally and navy locally. That split is in the
# original notebooks (Fig2 cell 7, Fig5 cell 8), not something we added.
MODULE_COLORS_GLOBAL = {
    "FittedISMIP": IPCC_SPM_PALETTE["navy"],
    "emulandice":  IPCC_SPM_PALETTE["cyan"],
    "larmip":      IPCC_SPM_PALETTE["dark_red"],
    "deconto21":   IPCC_SPM_PALETTE["orange"],
    "ipccar5":     IPCC_SPM_PALETTE["red"],
    "tlm":         IPCC_SPM_PALETTE["orange"],
}

MODULE_COLORS_LOCAL = {
    "FittedISMIP": IPCC_SPM_PALETTE["navy"],
    "emulandice":  IPCC_SPM_PALETTE["cyan"],
    "larmip":      IPCC_SPM_PALETTE["dark_red"],
    "deconto21":   IPCC_SPM_PALETTE["navy"],
    "ipccar5":     IPCC_SPM_PALETTE["red"],
    "tlm":         IPCC_SPM_PALETTE["orange"],
    "kopp14":      IPCC_SPM_PALETTE["red"],
}


COMPONENT_FILES_GLOBAL = {
    "GrIS": {
        "FittedISMIP": "GrIS1f.FittedISMIP.GrIS_GIS",
        "emulandice":  "emuGrIS.emulandice.GrIS",
    },
    "AIS": {
        "larmip":     "larmip.larmip.AIS",
        "emulandice": "emuAIS.emulandice.AIS",
        "deconto21":  "deconto21.deconto21.AIS_AIS",
        "ipccar5":    "ar5AIS.ipccar5.icesheets_AIS",
    },
    "Glaciers": {
        "ipccar5":    "ar5glaciers.ipccar5.glaciers",
        "emulandice": "emuglaciers.emulandice.glaciers",
    },
    "TE": {
        "tlm": "ocean.tlm.sterodynamics",
    },
}

COMPONENT_FILES_LOCAL = {
    "GrIS": {
        "FittedISMIP": "GrIS1f.FittedISMIP.GrIS_GIS",
        "emulandice":  "emuGrIS.emulandice.GrIS",
    },
    "AIS": {
        "larmip":     "larmip.larmip.AIS",
        "emulandice": "emuAIS.emulandice.AIS",
        "deconto21":  "deconto21.deconto21.AIS_AIS",
        # ipccar5 has no local file, disabled in the original Fig5 table too
    },
    "Glaciers": {
        "ipccar5":    "ar5glaciers.ipccar5.glaciers",
        "emulandice": "emuglaciers.emulandice.glaciers",
    },
    "TE": {
        "tlm": "ocean.tlm.sterodynamics",
    },
    "VLM": {
        "kopp14": "k14vlm.kopp14.verticallandmotion",
    },
}


# Panel row -> the components sharing that row's axis. SD merges TE + VLM
# as in the original Fig5; VLM has no global sibling.
PANEL_GROUPS_GLOBAL = {
    "GrIS":     ["GrIS"],
    "AIS":      ["AIS"],
    "Glaciers": ["Glaciers"],
    "TE":       ["TE"],
}

PANEL_GROUPS_LOCAL = {
    "GrIS":     ["GrIS"],
    "AIS":      ["AIS"],
    "Glaciers": ["Glaciers"],
    "SD":       ["TE", "VLM"],
}


# wf1e/wf2e/wf3e are disabled in the original lookup table too.
WORKFLOWS = ["wf1f", "wf2f", "wf3f", "wf4"]


# Variance-decomposition figures use component colors rather than module
# colors. Dictionary order is also the stack and legend order.
VARIANCE_COMPONENT_COLORS = {
    "AIS": "r",
    "GrIS": "c",
    "Glaciers": "g",
    "LWS": "m",
    "TE": "b",
    "SD": "b",
    "VLM": "y",
}

VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL = {
    "wf1f": {
        "AIS": "ar5AIS.ipccar5.icesheets_AIS",
        "GrIS": "GrIS1f.FittedISMIP.GrIS_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "TE": "ocean.tlm.sterodynamics",
    },
    "wf2f": {
        "AIS": "larmip.larmip.AIS",
        "GrIS": "GrIS1f.FittedISMIP.GrIS_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "TE": "ocean.tlm.sterodynamics",
    },
    "wf3f": {
        "AIS": "deconto21.deconto21.AIS_AIS",
        "GrIS": "GrIS1f.FittedISMIP.GrIS_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "TE": "ocean.tlm.sterodynamics",
    },
    "wf4": {
        "AIS": "bamber19.bamber19.icesheets_AIS",
        "GrIS": "bamber19.bamber19.icesheets_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "TE": "ocean.tlm.sterodynamics",
    },
}

VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL = {
    "wf1f": {
        "AIS": (
            "ar5AIS.ipccar5.icesheets_WAIS",
            "ar5AIS.ipccar5.icesheets_EAIS",
        ),
        "GrIS": "GrIS1f.FittedISMIP.GrIS_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "SD": "ocean.tlm.sterodynamics",
        "VLM": "k14vlm.kopp14.verticallandmotion",
    },
    "wf2f": {
        "AIS": "larmip.larmip.AIS",
        "GrIS": "GrIS1f.FittedISMIP.GrIS_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "SD": "ocean.tlm.sterodynamics",
        "VLM": "k14vlm.kopp14.verticallandmotion",
    },
    "wf3f": {
        "AIS": "deconto21.deconto21.AIS_AIS",
        "GrIS": "GrIS1f.FittedISMIP.GrIS_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "SD": "ocean.tlm.sterodynamics",
        "VLM": "k14vlm.kopp14.verticallandmotion",
    },
    "wf4": {
        "AIS": "bamber19.bamber19.icesheets_AIS",
        "GrIS": "bamber19.bamber19.icesheets_GIS",
        "Glaciers": "ar5glaciers.ipccar5.glaciers",
        "LWS": "lws.ssp.landwaterstorage",
        "SD": "ocean.tlm.sterodynamics",
        "VLM": "k14vlm.kopp14.verticallandmotion",
    },
}
