"""fdsdiff.py REF.fds OURS.fds  -> semantic, namelist-level diff (CATF merged, formatting ignored, numbers compared by value)."""
import sys, re, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))
from pyfds.io.namelist import tokenize
from pyfds.io.fds_prepare import expand_catf

def load(path):
    raw = open(path, encoding="utf-8", errors="replace").read()
    raw = expand_catf(raw, os.path.dirname(os.path.abspath(path)), [])
    return list(tokenize(raw))

def norm_key(k):
    k = k.upper().replace(" ", "")
    k = re.sub(r"\((1|1,1|1:1)\)$", "", k)           # A(1), NU_SPEC(1,1): single-reaction forms
    k = re.sub(r"\(1:\d+\)$", "", k)                 # THICKNESS(1:2)
    k = re.sub(r"^(MATL_ID|MATL_MASS_FRACTION)\((\d+),:\)$", r"(,1)", k) if k.startswith(("MATL_ID(", "MATL_MASS_FRACTION(")) and False else k
    return k

def val(text):
    items = [t.strip() for t in re.split(r",(?=(?:[^']*'[^']*')*[^']*$)", str(text)) if t.strip()]
    out = []
    for t in items:
        t2 = t.strip("'\" ")
        try: out.append(float(t2.replace("D", "E").replace("d", "e")))
        except ValueError:
            out.append({".TRUE.": True, ".T.": True, ".FALSE.": False, ".F.": False}.get(t2.upper(), t2.upper()))
    return out

BENIGN = {("TIME", "T_BEGIN"), ("MISC", "GVEC"), ("MISC", "HUMIDITY"), ("MISC", "TURBULENCE_MODEL"), ("SURF", "COLOR"), ("SURF", "GEOMETRY"),
          ("DEVC", "INITIAL_STATE"), ("DEVC", "TRIP_DIRECTION"), ("DUMP", "SMOKE3D"), ("MATL", "N_REACTIONS"), ("REAC", "ID"), ("REAC", "EPUMO2"),
          ("REAC", "CO_YIELD"), ("MESH", "ID"), ("VENT", "ID"), ("OBST", "ID"), ("HOLE", "ID"), ("OBST", "COLOR"), ("SURF", "RGB"), ("OBST", "SURF_ID")}      # an OBST without SURF_ID gets the DEFAULT surface; FireTwins writes it
DEFAULT_VALUES = {("MATL", "EMISSIVITY"): 0.9, ("SURF", "BACKING"): "VOID", ("MISC", "TMPA"): 20.0,
                  ("REAC", "RADIATIVE_FRACTION"): 0.35, ("PROP", "RTI"): 50.0, ("PROP", "C_FACTOR"): 0.7, ("PROP", "OFFSET"): 0.1,
                  ("PART", "COLOR"): "BLUE", ("PART", "DIAMETER"): 500.0, ("PART", "DRAG_LAW"): "SPHERE", ("PART", "N_STRATA"): 6.0,
                  ("WIND", "DIRECTION"): 270.0, ("WIND", "Z_REF"): 10.0,
                  **{("MULT", k): 0.0 for k in ("DX", "DY", "DZ", "DX0", "DY0", "DZ0", "I_LOWER", "J_LOWER", "K_LOWER", "I_UPPER", "J_UPPER", "K_UPPER")}}      # written explicitly by FireTwins, same as the FDS default

def _geom(params, bbox):
    xb = params.get("XB")
    if "MB" in params: return "MB " + params["MB"][0]
    if xb and len(xb) == 6 and bbox:
        for ax, nm in enumerate("XYZ"):
            lo, hi = xb[2*ax], xb[2*ax+1]
            if lo == hi and (lo == bbox[2*ax] or lo == bbox[2*ax+1]) and all(xb[2*o] == bbox[2*o] and xb[2*o+1] == bbox[2*o+1] for o in range(3) if o != ax):
                return "MB " + nm + ("MIN" if lo == bbox[2*ax] else "MAX")      # a whole mesh face written as XB
    return "XB " + fmt(xb) if xb else ""

def _merge_indexed(params):
    """KEY(1)=a, KEY(2)=b  ->  KEY=[a, b] (the same array written the other way); keys with gaps or 2-D indices are left alone."""
    groups = {}
    for k in list(params):
        m = re.fullmatch(r"([A-Z_0-9]+)\((\d+)\)", k)
        if m and len(params[k]) == 1:
            groups.setdefault(m.group(1), {})[int(m.group(2))] = k
    for base, idx in groups.items():
        if sorted(idx) == list(range(1, len(idx) + 1)) and len(idx) > 1 and base not in params:
            params[base] = [params.pop(idx[i])[0] for i in sorted(idx)]
    return params


def _layer_keys(params):
    """MATL_ID(2,:)='X' (one material) is MATL_ID(2,1)='X'."""
    for k in list(params):
        m = re.match(r"^(MATL_ID|MATL_MASS_FRACTION)\((\d+),:\)$", k)
        if m and len(params[k]) == 1: params[f"{m.group(1)}({m.group(2)},1)"] = params.pop(k)
    return params

def records(path):
    """-> dict key -> {param: values}. Named records by ID; RAMPs merged per ID; VENT/OBST/HOLE by surface + geometry; MESH/REAC by position."""
    rs = [r for r in load(path) if r.tag not in ("TAIL", "CATF")]
    meshes = [{norm_key(k): val(v) for k, v in r.fields}["XB"] for r in rs if r.tag == "MESH"]
    bbox = [min(m[0] for m in meshes), max(m[1] for m in meshes), min(m[2] for m in meshes), max(m[3] for m in meshes),
            min(m[4] for m in meshes), max(m[5] for m in meshes)] if meshes else None
    default_surf = next((v["ID"][0] for r in rs if r.tag == "SURF" for v in [{norm_key(k): val(x) for k, x in r.fields}]
                         if v.get("DEFAULT") == [True] and "ID" in v), None)          # &OBST without SURF_ID takes the DEFAULT=.TRUE. surface
    recs, ramps, counts = {}, {}, {}
    for r in rs:
        tag = r.tag
        params = _layer_keys({norm_key(k): v for k, v in _merge_indexed({k.upper().replace(" ", ""): val(v) for k, v in r.fields}).items()})
        if tag == "RAMP":
            ramps.setdefault(params.get("ID", ["?"])[0], []).append((params.get("T", [None])[0], params.get("F", [None])[0])); continue
        if tag == "HEAD": params.pop("TITLE", None)
        ident = params.get("ID", [None])[0]
        if tag in ("TIME", "DUMP", "MISC", "RADI", "HEAD"):
            key = f"{tag}"
            if key in recs: recs[key].update(params); continue
        elif tag in ("VENT", "OBST", "HOLE"):
            surf = params.get("SURF_ID") or params.get("SURF_ID6") or params.get("SURF_IDS") or ([default_surf] if tag == "OBST" and default_surf else [""])
            key = f"{tag} {surf[0]} {_geom(params, bbox)}"
            if tag == "VENT": params.pop("MB", None); params.pop("XB", None) if key.split()[-2] == "MB" else None
        elif tag == "SLCF":
            key = "SLCF " + " ".join(f"{k}={fmt(params[k])}" for k in sorted(params) if k not in ("ID", "VECTOR_X")) 
            params.pop("ID", None)
        elif tag in ("MESH", "REAC"):
            counts[tag] = counts.get(tag, 0) + 1
            key = f"{tag}#{counts[tag]}" + (f" {params['FUEL'][0]}" if tag == "REAC" and "FUEL" in params else "")
        else:
            key = f"{tag} {ident}" if ident else tag
        recs[key] = params
    for k, pts in ramps.items(): recs[f"RAMP {k}"] = {"POINTS": [x for p in pts for x in p]}
    return recs

def same(a, b):
    if len(a) != len(b): return False
    for x, y in zip(a, b):
        if isinstance(x, float) and isinstance(y, float):
            if abs(x - y) > 1e-9 + 1e-3 * max(abs(x), abs(y)): return False   # 0.1 % tolerance
        elif x != y: return False
    return True

def fmt(v): return ",".join(f"{x:g}" if isinstance(x, float) else str(x) for x in v)

def diff(ref, ours):
    R, O = records(ref), records(ours); out = []          # (severity, kind, key, text)
    def sev(key, p, b=None):
        t = key.split()[0].split("#")[0]
        if (t, p) in BENIGN or (b is not None and DEFAULT_VALUES.get((t, p)) == (b[0] if b else None)): return "benign"
        return "REAL"
    for k in R:
        if k not in O: out.append(("REAL", "only in reference", k, "")); continue
        for p in sorted(set(R[k]) | set(O[k])):
            a, b = R[k].get(p), O[k].get(p); t = k.split()[0].split("#")[0]
            if a is None: out.append((sev(k, p, b), "ours only", k, f"{p}={fmt(b)}"))
            elif b is None: out.append((sev(k, p), "reference only", k, f"{p}={fmt(a)}"))
            elif p == "POINTS":
                import numpy as np
                ra, rb = np.array(a).reshape(-1, 2), np.array(b).reshape(-1, 2)
                err = np.max(np.abs(np.interp(ra[:, 0], rb[:, 0], rb[:, 1]) - ra[:, 1]) / np.maximum(np.abs(ra[:, 1]), 1e-12))
                if err > 0.01 or ra[0, 0] != rb[0, 0] or ra[-1, 0] != rb[-1, 0]:
                    out.append(("REAL", "differs", k, f"curve differs by up to {100*err:.1f} %"))
                else:
                    out.append(("benign", "differs", k, f"same curve within {100*err:.2f} % ({len(ra)} vs {len(rb)} points)"))
            elif not same(a, b): out.append(("REAL", "differs", k, f"{p}: ref={fmt(a)} ours={fmt(b)}"))
    for k in O:
        if k not in R: out.append(("benign" if k.split()[0] == "RADI" or (k.split()[0] in ("MISC", "DUMP") and all((k.split()[0], p) in BENIGN or DEFAULT_VALUES.get((k.split()[0], p)) == (v[0] if v else None) for p, v in O[k].items())) else "REAL", "only in ours", k, ""))
    # a single reaction written without N_REACTIONS is the same thing
    return [d for d in out if not (d[1] == "ours only" and d[3] == "N_REACTIONS=1")]

if __name__ == "__main__":
    for sv, kind, key, txt in diff(sys.argv[1], sys.argv[2]): print(f"{sv:7s} {kind:18s} {key:40s} {txt}")
