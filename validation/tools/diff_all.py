import sys, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fdsdiff
CASE = sys.argv[1] if len(sys.argv) > 1 else "Aalto_Woods"                  # name of the folder under validation/reference/
OURS = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "..", "aalto", "fds")
REF = os.path.join(HERE, "..", "reference", CASE, "FDS_Input_Files")
REPORT = os.path.join(os.path.dirname(OURS), "diff_report.md")
lines = [f"# {CASE}: FireTwins-generated vs firemodels/fds Validation input files", ""]
summary = []
for f in sorted(glob.glob(os.path.join(OURS, "*.fds"))):
    name = os.path.basename(f); d = fdsdiff.diff(os.path.join(REF, name), f)
    real = [x for x in d if x[0] == "REAL"]; ben = [x for x in d if x[0] != "REAL"]
    summary.append((name, len(real), len(ben)))
    lines += [f"## {name}  -  {len(real)} real, {len(ben)} benign", ""]
    for sv, kind, key, txt in real + ben: lines.append(f"    {sv:7s} {kind:17s} {key:42s} {txt}")
    lines.append("")
open(REPORT, "w", encoding="utf-8").write("\n".join(lines))
for n, r, b in summary: print(f"{n:28s} real={r:3d} benign={b:3d}")
