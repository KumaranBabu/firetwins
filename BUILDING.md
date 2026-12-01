# Building the Windows installer

The installer (`FireTwins-Setup-<version>.exe`, about 250 MB) is **not stored in git**: GitHub refuses files over 100 MB.
It is published as a file on the [Releases page](https://github.com/KumaranBabu/firetwins/releases). This page tells you how to
check a download and how to build the same installer yourself.

## Check a download

`SHA256SUMS` in the repository root lists the SHA-256 checksum of each published installer.

```powershell
Get-FileHash .\FireTwins-Setup-0.3.0.exe -Algorithm SHA256
```

The hash printed must match the line in `SHA256SUMS`. If it does not, do not run the file.
A rebuilt installer is not byte-identical to the published one (timestamps differ), so its checksum will differ.
Only compare a downloaded file with `SHA256SUMS`.

The installer is not code-signed, so Windows SmartScreen may warn you. It installs for the current user only
(`%LOCALAPPDATA%\Programs\FireTwins`) and needs no administrator rights.

## Build it

Needs Windows 64-bit, Python 3.10+ with the packages in `environment.yml` and PyInstaller, and
[NSIS 3](https://nsis.sourceforge.io) (`makensis`).

```bat
rem plain, unobfuscated build (what is published)
set PYFDS_PLAIN=1
packaging\installer\build_installer.bat
```

- The script reads the version from `pyproject.toml`, builds the program folder with PyInstaller, and packs it with NSIS.
- Output: `dist\FireTwins-Setup-<version>.exe` (the `dist` folder is git-ignored).
- Optional: pass the path of an `fds_smv` folder as the first argument to offer the FDS and Smokeview solvers as an extra,
  unticked installer component. Without it the installer contains no solver; install FDS from NIST separately.
- Set `NSIS_DIR` if `makensis.exe` is not on `PATH`. The Python interpreter path is set at the top of `build_installer.bat`.

## Publish a release

1. Build the installer and compute its checksum: `Get-FileHash dist\FireTwins-Setup-<version>.exe -Algorithm SHA256`.
2. Add the line `<hash>  FireTwins-Setup-<version>.exe` to `SHA256SUMS` and commit it.
3. Upload the exe to the matching release on GitHub (Releases supports files up to 2 GB).
