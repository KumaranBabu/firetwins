"""Pack the protected onedir build (dist/FireTwins) into an MSIX for the Microsoft Store.

    python packaging/msix/build_msix.py --test      # signed with a throw-away self-signed cert (CN=FireTwinsTest) for local install tests
    python packaging/msix/build_msix.py --store \
        --identity-name <Partner Center Package/Identity/Name> \
        --publisher "<Partner Center Package/Identity/Publisher, e.g. CN=XXXXXXXX-...>" \
        --publisher-display "<Partner Center publisher display name>"
                                                    # unsigned .msix + .msixupload (the Store signs it); upload the .msixupload

Build the folder first:  python packaging/build_windows.py --onedir --protect
Output goes to <repo>/dist/. Needs the Windows SDK (makeappx, signtool) and Pillow.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SDK_GLOB = "C:/Program Files (x86)/Windows Kits/10/bin/*/x64"


def sdk_tool(name: str) -> str:
    cands = sorted(Path("C:/").glob(SDK_GLOB.split(":/", 1)[1] + f"/{name}.exe"))
    if not cands:
        raise SystemExit(f"{name}.exe not found - install the Windows 10/11 SDK")
    return str(cands[-1])


def version4() -> str:
    m = re.search(r'^version\s*=\s*"(\d+)\.(\d+)\.(\d+)', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    return f"{m.group(1)}.{m.group(2)}.{m.group(3)}.0" if m else "0.0.0.0"    # Store reserves the 4th part (must stay 0)


def make_assets(out: Path) -> None:
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    ico = Image.open(ROOT / "packaging" / "installer" / "pyfds.ico").convert("RGBA")
    for name, (w, h) in {"StoreLogo": (50, 50), "Square44x44Logo": (44, 44), "Square150x150Logo": (150, 150),
                         "Wide310x150Logo": (310, 150)}.items():
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        s = min(w, h)
        canvas.paste(ico.resize((s, s)), ((w - s) // 2, (h - s) // 2))
        canvas.save(out / f"{name}.png")


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--test", action="store_true")
    mode.add_argument("--store", action="store_true")
    ap.add_argument("--identity-name", default="FireTwins.FireTwins")
    ap.add_argument("--publisher", default="CN=FireTwinsTest")
    ap.add_argument("--publisher-display", default="FireTwins")
    ap.add_argument("--src", default=str(ROOT / "dist" / "FireTwins"))
    ap.add_argument("--work", default=str(ROOT / "build" / "msix"))
    ap.add_argument("--pfx", default="", help="--test: existing .pfx to sign with (created if missing)")
    ap.add_argument("--pfx-password", default="test")
    a = ap.parse_args()

    src, work = Path(a.src), Path(a.work)
    if not (src / "FireTwins.exe").exists():
        raise SystemExit(f"{src}\\FireTwins.exe missing - run packaging/build_windows.py --onedir --protect first")
    if a.store and a.publisher == "CN=FireTwinsTest":
        raise SystemExit("--store needs the real --identity-name / --publisher from Partner Center (Product identity)")
    missing = [n for n in ("LICENSE", "THIRD-PARTY-NOTICES.md", "ADDITIONAL-PERMISSION.md") if not list(src.rglob(n))]
    if missing:
        raise SystemExit(f"{missing} not inside {src}: rebuild with packaging/build_windows.py (the spec copies them to licenses/)")
    work.mkdir(parents=True, exist_ok=True)

    manifest = (HERE / "AppxManifest.xml.in").read_text(encoding="utf-8")
    for k, v in {"@IDENTITY@": a.identity_name, "@PUBLISHER@": a.publisher, "@PUBLISHER_DISPLAY@": a.publisher_display,
                 "@VERSION@": version4()}.items():
        manifest = manifest.replace(k, v)
    manifest_path = work / "AppxManifest.xml"
    manifest_path.write_text(manifest, encoding="utf-8-sig")
    make_assets(work / "Assets")

    # makeappx mapping file: avoids copying the ~1 GB folder
    lines = ["[Files]", f'"{manifest_path}" "AppxManifest.xml"']
    lines += [f'"{p}" "Assets\\{p.name}"' for p in sorted((work / "Assets").glob("*.png"))]
    lines += [f'"{p}" "{p.relative_to(src)}"' for p in sorted(src.rglob("*")) if p.is_file()]
    mapping = work / "map.txt"
    mapping.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")

    dist = ROOT / "dist"
    out = dist / ("FireTwins-test.msix" if a.test else f"FireTwins_{version4()}_x64.msix")
    out.unlink(missing_ok=True)
    subprocess.check_call([sdk_tool("makeappx"), "pack", "/o", "/f", str(mapping), "/p", str(out)])

    if a.test:
        pfx = Path(a.pfx) if a.pfx else work / "test.pfx"
        if not pfx.exists():
            ps = (f"$c=New-SelfSignedCertificate -Type Custom -Subject '{a.publisher}' -KeyUsage DigitalSignature "
                  f"-FriendlyName FireTwinsTest -CertStoreLocation Cert:\\CurrentUser\\My "
                  f"-TextExtension @('2.5.29.37={{text}}1.3.6.1.5.5.7.3.3','2.5.29.19={{text}}');"
                  f"Export-PfxCertificate -Cert $c -FilePath '{pfx}' -Password (ConvertTo-SecureString '{a.pfx_password}' -AsPlainText -Force) | Out-Null;"
                  f"Export-Certificate -Cert $c -FilePath '{pfx.with_suffix('.cer')}' | Out-Null")
            subprocess.check_call(["powershell", "-NoProfile", "-Command", ps])
        subprocess.check_call([sdk_tool("signtool"), "sign", "/fd", "SHA256", "/f", str(pfx), "/p", a.pfx_password, str(out)])
        print(f"\nTest package: {out}\nInstall from an ELEVATED PowerShell: Add-AppxPackage '{out}' (trust {pfx.with_suffix('.cer')} in LocalMachine\\TrustedPeople first)")
    else:
        up = out.with_suffix(".msixupload")
        up.unlink(missing_ok=True)
        with zipfile.ZipFile(up, "w", zipfile.ZIP_DEFLATED) as z:      # .msixupload = zip holding the .msix (the Store signs it)
            z.write(out, out.name)
        print(f"\nUnsigned package: {out}\nStore upload: {up}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
