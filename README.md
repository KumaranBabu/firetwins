# FireTwins

A desktop application and Python library for building, running and viewing
[NIST Fire Dynamics Simulator (FDS)](https://pages.nist.gov/fds-smv/) models.
It generates the FDS input file, runs FDS and Smokeview, monitors the run and shows the results.

FDS and Smokeview are free software from NIST and are **not** part of this repository; install them separately.

## Licence

The core application in this repository is free software under the
**GNU General Public License v3.0 or later** (see [LICENSE](LICENSE)).

Separate paid add-ons (for example the AI agent, BIM import and reporting packs) are distributed as closed,
independently licensed packages that load through the plug-in interface (`src/pyfds/plugins`).
They are not part of this repository. The terms under which add-ons may be written are in
[ADDITIONAL-PERMISSION.md](ADDITIONAL-PERMISSION.md); the interface is `src/pyfds/plugins/addon.py`.

Third-party components and their licences are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Windows installer

The installer is published on the [Releases page](https://github.com/KumaranBabu/firetwins/releases), not in the repository (it is too large for git). It installs for the current user and needs no administrator rights. Verify the download against `SHA256SUMS`; [BUILDING.md](BUILDING.md) explains the check and how to build it yourself.

## Install (developers)

```
conda env create -f environment.yml
conda activate pyfds
python main.py          # editor
python results_main.py  # results viewer
```

## Contributing

Contributions need a signed Contributor License Agreement, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Disclaimer

Results are engineering aids. They must be checked by a qualified engineer. The software is provided without warranty (see the licence).
