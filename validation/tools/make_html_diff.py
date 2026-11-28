"""Windiff-style side-by-side HTML diff of every generated case against its reference input.

    python validation/tools/make_html_diff.py        ->  validation/aalto/diff_html/index.html (+ one page per case)

Both sides are put in the same canonical form first (the reference's &CATF files merged in, one namelist per line, keywords sorted, numbers
written the same way, records sorted by kind and ID), so only real differences show up, not formatting or ordering.
"""
import difflib
import glob
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fdsdiff  # noqa: E402

CASE = sys.argv[1] if len(sys.argv) > 1 else "Aalto_Woods"                  # name of the folder under validation/reference/
OURS = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "..", "aalto", "fds")
REF = os.path.join(HERE, "..", "reference", CASE, "FDS_Input_Files")
OUT = os.path.join(os.path.dirname(OURS), "diff_html")
ORDER = ["HEAD", "TIME", "DUMP", "MISC", "RADI", "MESH", "SPEC", "REAC", "MATL", "RAMP", "SURF", "OBST", "HOLE", "VENT", "DEVC"]


def _num(x):
    return f"{x:g}" if isinstance(x, float) else str(x)


def _same_curve(a, b):
    import numpy as np
    ra, rb = np.array(a).reshape(-1, 2), np.array(b).reshape(-1, 2)
    err = np.max(np.abs(np.interp(ra[:, 0], rb[:, 0], rb[:, 1]) - ra[:, 1]) / np.maximum(np.abs(ra[:, 1]), 1e-12))
    return err <= 0.01 and ra[0, 0] == rb[0, 0] and ra[-1, 0] == rb[-1, 0]


def _real(recs):
    """Only what can change a result: drop FDS defaults FireTwins writes explicitly, names, and records that hold nothing else."""
    out = {}
    for key, params in recs.items():
        tag = key.split()[0].split("#")[0]
        if tag == "RADI":
            continue
        kept = {k: v for k, v in params.items()
                if (tag, k) not in fdsdiff.BENIGN and not (fdsdiff.DEFAULT_VALUES.get((tag, k)) == (v[0] if v else None))}
        if kept or tag == "RAMP":
            out[key] = kept
    return out


def canonical(recs):
    """One line per record, e.g. ``MATL SPRUCE | DENSITY=408 | E=191000 ...``."""
    rows = []
    for key, params in recs.items():
        tag = key.split()[0].split("#")[0]
        if tag == "RAMP":
            pts = params["POINTS"]
            body = " ".join(f"({_num(pts[i])},{_num(pts[i + 1])})" for i in range(0, len(pts), 2))
            rows.append((ORDER.index("RAMP"), key, f"{key} | {body}"))
            continue
        body = " | ".join(f"{k}={','.join(_num(v) for v in vals)}" for k, vals in sorted(params.items()) if k not in ("ID",))
        rows.append((ORDER.index(tag) if tag in ORDER else 99, key, f"{key} | {body}"))
    return [r[2] for r in sorted(rows, key=lambda r: (r[0], r[1]))]


def real_lines(ref, ours):
    R, O = _real(fdsdiff.records(ref)), _real(fdsdiff.records(ours))
    for k in R:                                        # the same curve sampled at other points is the same ramp
        if k.startswith("RAMP") and k in O and _same_curve(R[k]["POINTS"], O[k]["POINTS"]):
            O[k] = R[k]
    for k in R:                                        # numbers equal within the diff tool's tolerance (0.1 %) are the same value
        if k in O and not k.startswith("RAMP") and set(R[k]) == set(O[k]) and all(fdsdiff.same(R[k][p], O[k][p]) for p in R[k]):
            O[k] = R[k]
    return canonical(R), canonical(O)


def main():
    import shutil
    from pyfds.io.fds_prepare import expand_catf
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)                                 # pages of earlier layouts must not linger
    os.makedirs(OUT)
    index = [f"<html><head><meta charset='utf-8'><title>{CASE}: FireTwins vs reference</title>",
             "<style>body{font-family:Segoe UI,Arial;margin:24px}td,th{padding:4px 12px;border-bottom:1px solid #ddd;text-align:left}"
             ".ok{color:#157a15}.bad{color:#b00020;font-weight:600}</style></head><body>",
             f"<h2>{CASE}: FireTwins-generated (right) vs firemodels/fds reference (left)</h2>",
             "<p>Both files are normalised (CATF merged, keywords sorted, numbers written alike) and FDS defaults, names and same-curve ramps are "
             "hidden, so only real differences remain. Green = added, red = removed, yellow = changed. Each case folder also holds "
             "<code>generated.fds</code> and <code>reference_merged.fds</code> (the reference with its &amp;CATF files merged in) for a plain text compare.</p>",
             "<table><tr><th>Case</th><th>Real differences</th><th>Files</th></tr>"]
    for ours in sorted(glob.glob(os.path.join(OURS, "*.fds"))):
        name = os.path.basename(ours)
        case = name[:-4]
        ref = os.path.join(REF, name)
        folder = os.path.join(OUT, case)
        os.makedirs(folder)
        a, b = real_lines(ref, ours)
        shutil.copyfile(ours, os.path.join(folder, "generated.fds"))
        merged = expand_catf(open(ref, encoding="utf-8", errors="replace").read(), os.path.dirname(os.path.abspath(ref)), [])
        with open(os.path.join(folder, "reference_merged.fds"), "w", encoding="utf-8") as fh:
            fh.write(merged)
        table = difflib.HtmlDiff(wrapcolumn=95).make_table(a, b, "reference (GitHub)", "FireTwins generated", context=False)
        page = (f"<html><head><meta charset='utf-8'><title>{case}</title><style>body{{font-family:Consolas,monospace;font-size:12px}}"
                "table.diff{border-collapse:collapse}td{padding:1px 6px;vertical-align:top}"
                ".diff_add{background:#c8f0c8}.diff_chg{background:#fff3a0}.diff_sub{background:#f5c0c0}.diff_header{background:#e8e8e8;color:#666}"
                f"</style></head><body><h3>{html.escape(case)}</h3><p><a href='../index.html'>back to {html.escape(CASE)}</a> | "
                "<a href='generated.fds'>generated.fds</a> | <a href='reference_merged.fds'>reference_merged.fds</a></p>"
                f"{table}</body></html>")
        with open(os.path.join(folder, "diff.html"), "w", encoding="utf-8") as fh:
            fh.write(page)
        changed = sum(1 for tag, *_ in difflib.SequenceMatcher(None, a, b).get_opcodes() if tag != "equal")
        verdict = "<span class='ok'>identical</span>" if not changed else f"<span class='bad'>{changed} block(s)</span>"
        index.append(f"<tr><td><a href='{case}/diff.html'>{case}</a></td><td>{verdict}</td>"
                     f"<td><a href='{case}/generated.fds'>generated</a> | <a href='{case}/reference_merged.fds'>reference</a></td></tr>")
    index.append("</table></body></html>")
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(chr(10).join(index))
    print(os.path.abspath(os.path.join(OUT, "index.html")))


if __name__ == "__main__":
    main()
