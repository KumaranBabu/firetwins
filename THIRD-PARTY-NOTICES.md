# Third-party notices

FireTwins is licensed under GPL-3.0-or-later. It uses the components below under their own licences.
Licence texts are shipped with each package (see its `dist-info` folder) and in the installer's `licenses` folder.
Audit date: 2026-11-26 (bundle dist/FireTwins checked: gmsh 4.15 DLL and FFmpeg 7.1 exe are inside); update it when dependencies change.

| Component | Licence | Use |
|---|---|---|
| PySide6 / Shiboken6 (Qt for Python) | LGPL-3.0 (or GPL) | GUI. Qt libraries are shipped as separate DLLs and can be replaced; Qt source: https://code.qt.io |
| gmsh (Python API and library) | GPL-2.0-or-later | Optional mesh engine. Source: https://gmsh.info |
| FFmpeg 7.1 (gyan.dev "essentials" build) | GPL-3.0 build | Separate program used to encode animations. Source: https://ffmpeg.org/download.html and https://www.gyan.dev/ffmpeg/builds/ |
| ifcopenshell | LGPL-3.0-or-later | IFC import. Source: https://ifcopenshell.org |
| netgen-mesher, netgen_occt (OpenCASCADE) | LGPL-2.1 | Optional mesh engine |
| paramiko | LGPL-2.1 | Remote runs |
| tqdm | MPL-2.0 and MIT | Progress bars |
| pypdfium2 / PDFium | BSD-3-Clause / Apache-2.0 | Reading PDF floor plans |
| pyvista, pyvistaqt, VTK | MIT / BSD | 3D viewport |
| numpy, scipy, matplotlib, pillow, imageio, pydantic, psutil | BSD / PSF / MIT-CMU / MIT | Core |
| cryptography, attrs | Apache-2.0 / BSD | Remote runs (SSH). aiohttp, httpx and anthropic are not in the Store package; the separately licensed AI add-on uses them |
| pandas, PyTables, PyYAML, numexpr, kiwisolver, contourpy, lark, pytz, charset-normalizer, bcrypt, PyNaCl, tzdata, invoke, setuptools | BSD / MIT / Apache-2.0 | Data handling, support libraries |
| certifi | MPL-2.0 | CA certificates (unmodified) |
| pywin32 | PSF | Windows integration |
| FDS and Smokeview (NIST) | US government work, NIST notices | Run as external programs; not included |

Optional, not bundled: tetgen (Python wrapper MIT; TetGen itself has its own licence, check before use), wildmeshing.
