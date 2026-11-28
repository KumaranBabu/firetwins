"""Download the firemodels/fds Validation input files (and the firemodels/exp measurements) of one case into validation/reference/.

    python validation/tools/fetch_reference.py Aalto_Woods

The reference files are only used to diff FireTwins-generated cases against; they are not committed (validation/reference/ is re-creatable).
"""
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "reference")
API = "https://api.github.com/repos/firemodels/{repo}/contents/{path}"
RAW = "https://raw.githubusercontent.com/firemodels/{repo}/master/{path}"


def _json(url):
    # BLOCKED by owner instruction (2026-11-25): no rate-limited web APIs (GitHub etc.). Use the copies already in validation/reference/.
    raise SystemExit("fetch_reference.py is disabled: web APIs are blocked. Use validation/reference/ or ask the owner for the files.")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pyfds-validation"})) as r:
        return json.load(r)


def _get(repo, path, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with urllib.request.urlopen(RAW.format(repo=repo, path=path)) as r, open(dest, "wb") as fh:
        fh.write(r.read())


def fetch(case):
    n = 0
    for repo, folder, dest in (("fds", f"Validation/{case}/FDS_Input_Files", f"{case}/FDS_Input_Files"),
                               ("exp", case, f"{case}/exp")):
        for entry in _json(API.format(repo=repo, path=folder)):
            if entry["type"] == "file":
                _get(repo, entry["path"], os.path.join(OUT, dest, entry["name"]))
                n += 1
    print(f"{n} files -> {os.path.abspath(os.path.join(OUT, case))}")


if __name__ == "__main__":
    fetch(sys.argv[1] if len(sys.argv) > 1 else "Aalto_Woods")
