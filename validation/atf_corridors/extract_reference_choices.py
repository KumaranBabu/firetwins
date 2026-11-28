"""One-off: pull what the guide does not state (the stair/landing/rail/floor boxes, the door crack and opening, the thermocouple trees, probes,
gauges and oxygen sensors) out of a reference ATF_Corridors input into reference_choices.json. The same for all six cases.

    python validation/tools/fetch_reference.py ATF_Corridors      (first)
    python validation/atf_corridors/extract_reference_choices.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
from pyfds.io.namelist import tokenize  # noqa: E402

REF = os.path.join(HERE, "..", "reference", "ATF_Corridors", "FDS_Input_Files", "ATF_Corridors_050_kW.fds")


def floats(text):
    return [float(x) for x in str(text).replace(" ", "").split(",")]


def strs(text):
    return [x.strip().strip("'\"") for x in re.split(r",(?=(?:[^']*'[^']*')*[^']*$)", str(text))]


def one(p, key):
    return p[key].strip().strip("'\"") if key in p else None


out = {"obstructions": [], "vents": [], "devices": [], "meshes": []}
for rec in tokenize(open(REF, encoding="utf-8").read()):
    p, tag = rec.params, rec.tag
    if tag == "MESH":
        out["meshes"].append({"id": one(p, "ID"), "color": one(p, "COLOR"), "ijk": [int(v) for v in floats(p["IJK"])], "xb": floats(p["XB"])})
    elif tag == "OBST" and one(p, "SURF_IDS") is None or tag == "OBST" and "SURF_IDS" in p and "burner" not in p["SURF_IDS"]:
        out["obstructions"].append({"xb": floats(p["XB"]), "surf_id": one(p, "SURF_ID"), "surf_ids": strs(p["SURF_IDS"]) if "SURF_IDS" in p else None})
    elif tag == "VENT":
        out["vents"].append({"id": one(p, "ID"), "surf_id": one(p, "SURF_ID"), "color": one(p, "COLOR"),
                             "xb": floats(p["XB"]) if "XB" in p else None, "pbz": float(p["PBZ"]) if "PBZ" in p else None})
    elif tag == "DEVC":
        out["devices"].append({"id": one(p, "ID"), "quantity": one(p, "QUANTITY"), "xyz": floats(p["XYZ"]), "spec_id": one(p, "SPEC_ID"),
                               "ior": int(float(p["IOR"])) if "IOR" in p else None,
                               "orientation": floats(p["ORIENTATION"]) if "ORIENTATION" in p else None})
json.dump(out, open(os.path.join(HERE, "reference_choices.json"), "w"), indent=1)
print({k: len(v) for k, v in out.items()})
