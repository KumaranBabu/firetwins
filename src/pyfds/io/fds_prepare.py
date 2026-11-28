"""Steps around the FDS text parser: merging &CATF files before it, giving MB vents a display extent after it."""
from __future__ import annotations

import os
import re

from pyfds.io.namelist import tokenize


def expand_catf(raw: str, base_dir: str, warnings: list, depth: int = 0) -> str:
    """Merge the files named by ``&CATF OTHER_FILES='a','b' /`` into the text, in place of the CATF line.

    FDS itself concatenates those files to the main input; the model is one flat set of namelists, so the written
    file no longer needs them. A file that cannot be read keeps its &CATF record (as text) and gives a warning.
    """
    if "CATF" not in raw.upper() or depth > 5:
        return raw
    for rec in tokenize(raw):
        if rec.tag != "CATF":
            continue
        names = re.findall(r"""['"]([^'"]+)['"]""", rec.fields[0][1]) if rec.fields else []
        parts = []
        for name in names:
            path = os.path.join(base_dir, name.strip())
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    parts.append(expand_catf(fh.read(), os.path.dirname(path), warnings, depth + 1))
            except OSError as exc:
                warnings.append(f"&CATF (line {rec.line}): cannot read '{name}' ({exc}); not merged")
                parts = None
                break
        if parts is not None:
            raw = raw.replace(rec.raw, chr(10) + chr(10).join(parts) + chr(10), 1)
    return raw


def place_mesh_face_vents(project) -> None:
    """A &VENT given by MB has no XB; give it the face of the mesh box (display only, the writer emits MB)."""
    meshes = list(project.meshes)
    if not meshes:
        return
    lo = [min(getattr(m, a) for m in meshes) for a in ("x_min", "y_min", "z_min")]
    hi = [max(getattr(m, a) for m in meshes) for a in ("x_max", "y_max", "z_max")]
    for v in project.vents:
        for axis, name in enumerate(("pbx", "pby", "pbz")):          # a vent given as a plane (PBX=...) fills the mesh box at that position
            at = getattr(v, name, None)
            if at is not None:
                box = [lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]]
                box[2 * axis] = box[2 * axis + 1] = at
                v.x_min, v.x_max, v.y_min, v.y_max, v.z_min, v.z_max = box
        face = getattr(v, "mb", None)
        if not face or len(face) != 4 or face[0] not in "XYZ":
            continue
        axis = "XYZ".index(face[0])
        box = [lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]]
        box[2 * axis] = box[2 * axis + 1] = lo[axis] if face[1:] == "MIN" else hi[axis]
        v.x_min, v.x_max, v.y_min, v.y_max, v.z_min, v.z_max = box


def start_with_fds_output_defaults(project) -> None:
    """A parsed file only has the output intervals it states: the others are left to FDS (FireTwins's own 0.1 s slices are for new models)."""
    for attr in ("dt_slcf", "dt_pl3d", "dt_bndf", "dt_isof", "dt_devc", "dt_ctrl"):
        setattr(project.dump, attr, None)
