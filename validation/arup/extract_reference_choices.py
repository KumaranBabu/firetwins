"""One-off: pull the data the guide does not state (arch profile of the tunnel, HRR ramp of the burner, plate thermometers, device positions)
out of the reference Arup_Tunnel.fds into reference_choices.json, so the generator does not carry hand-copied numbers.

    python validation/tools/fetch_reference.py Arup_Tunnel   (first)
    python validation/arup/extract_reference_choices.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
from pyfds.io.namelist import tokenize  # noqa: E402

REF = os.path.join(HERE, "..", "reference", "Arup_Tunnel", "FDS_Input_Files", "Arup_Tunnel.fds")


def floats(text):
    return [float(x) for x in str(text).replace(" ", "").split(",")]


def strs(text):
    return [x.strip().strip("'") for x in str(text).split(",")]


out = {"profile": [], "ramp": [], "plates": [], "devices": []}
for rec in tokenize(open(REF, encoding="utf-8").read()):
    p = rec.params
    if rec.tag == "OBST" and p.get("SURF_ID", "").strip("'") == "CONCRETE":
        out["profile"].append(floats(p["XB"]))
    elif rec.tag == "OBST" and "SURF_ID6" in p:
        out["plates"].append({"xb": floats(p["XB"]), "surf_ids": strs(p["SURF_ID6"])})
    elif rec.tag == "RAMP" and p.get("ID", "").strip("'") == "Burner_RAMP_Q":
        out["ramp"].append([float(p["T"]), float(p["F"])])
    elif rec.tag == "DEVC":
        out["devices"].append({"id": p["ID"].strip("'"), "quantity": p["QUANTITY"].strip("'"), "xyz": floats(p["XYZ"]),
                               "ior": int(p["IOR"]) if "IOR" in p else None, "prop": p.get("PROP_ID", "").strip("'") or None})
json.dump(out, open(os.path.join(HERE, "reference_choices.json"), "w"), indent=1)
print({k: len(v) for k, v in out.items()})
