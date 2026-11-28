"""Builds the static FireTwins website into webpage/site (plain HTML, CSS, JS; no framework, no runtime build step).

Run:  python webpage/tools/build_site.py
Re-running rewrites every .html, css/style.css, js/main.js, the logo/favicon, sitemap.xml and robots.txt.
It never touches assets/media, assets/img (photos, plots) or validation/files (copied validation material).
Domain, contact email and repository address are set once in the SETTINGS block below.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent / "site"

# ---- SETTINGS ------------------------------------------------------------------------------------------------------
DOMAIN = "https://www.fire-twins.com"
EMAIL = "support@fire-twins.com"
REPO = "https://github.com/KumaranBabu/firetwins"          # public source repository (confirm before launch)
RELEASES = REPO + "/releases"
INSTALLER_VERSION = "0.3.0"
INSTALLER = REPO + "/releases/download/v" + INSTALLER_VERSION + "/FireTwins-Setup-" + INSTALLER_VERSION + ".exe"
INSTALLER_SHA256 = "1d81ff526f94e4cb291467a5f92ff1170014e744ceca4183bfe6e72e021ed4ba"
INSTALLER_SIZE = "250 MB"
FDS_VERSION = "6.10.1"
# --------------------------------------------------------------------------------------------------------------------

NAV = [("index.html", "Home"), ("services.html", "Services"), ("validation.html", "Validation"),
       ("software.html", "Software"), ("gallery.html", "Gallery"), ("about.html", "About"), ("contact.html", "Contact")]

CASES = {
    "aalto": dict(name="Aalto Woods", folder="aalto", page="aalto.html",
                  blurb="Wood combustion cases from the FDS validation suite: spruce and pine, flaming and smouldering, with and without nitrogen, plus two room-corner cases.",
                  hasl2=True),
    "arup": dict(name="ARUP Tunnel", folder="arup", page="arup.html",
                 blurb="A tunnel fire case from the FDS validation suite.", hasl2=False),
    "atf": dict(name="ATF Corridors", folder="atf_corridors", page="atf-corridors.html",
                blurb="Corridor fire cases at 50, 100, 240, 250 and 500 kW and a mixed-power case.", hasl2=False),
    "disp": dict(name="Atmospheric Dispersion", folder="atmospheric_dispersion", page="atmospheric-dispersion.html",
                 blurb="Three plume-rise cases from the FDS validation suite.", hasl2=False),
}


def case_counts(folder: str):
    """(files compared, files with no real difference) read from the comparison index that sits in the case folder."""
    p = SITE / "validation" / "files" / folder / "diff_html" / "index.html"
    t = p.read_text(encoding="utf-8")
    t = re.sub(r"<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    return t.count("generated | reference"), len(re.findall(r" identical generated", t))


# ---- shared page frame -----------------------------------------------------------------------------------------------
def frame(rel: str, title: str, desc: str, body: str, og_image: str = "assets/media/hero-couch-fire-poster.jpg", ld: str = "") -> str:
    depth = rel.count("/")
    root = "../" * depth
    url = f"{DOMAIN}/{rel}" if rel != "index.html" else DOMAIN + "/"
    nav = ""
    for href, label in NAV:
        cur = ' aria-current="page"' if (href == rel or (rel.startswith("validation/") and href == "validation.html")) else ""
        nav += f'<li><a href="{root}{href}"{cur}>{label}</a></li>'
    full_title = title if title.startswith("FireTwins") else f"{title} | FireTwins"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="FireTwins">
<meta property="og:title" content="{html.escape(full_title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{DOMAIN}/{og_image}">
<meta name="theme-color" content="#0f2742">
<link rel="icon" href="{root}assets/img/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}css/style.css">
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap bar">
    <a class="brand" href="{root}index.html" aria-label="FireTwins home"><img src="{root}assets/img/logo.svg" alt="" width="34" height="34"><span>FireTwins</span></a>
    <button class="nav-toggle" aria-expanded="false" aria-controls="site-nav" aria-label="Menu"><span></span><span></span><span></span></button>
    <nav id="site-nav" aria-label="Main"><ul>{nav}</ul></nav>
  </div>
</header>
<main id="main">
{body.replace("{ROOT}", root)}
</main>
<footer class="site-footer">
  <div class="wrap foot">
    <div>
      <strong>FireTwins</strong><br>
      Fire simulation with FDS, backed by open and reproducible validation.<br>
      <a href="mailto:{EMAIL}">{EMAIL}</a>
    </div>
    <ul class="foot-links">
      <li><a href="{root}services.html">Services</a></li>
      <li><a href="{root}validation.html">Validation</a></li>
      <li><a href="{root}software.html">Software</a></li>
      <li><a href="{root}legal.html">Legal and licence</a></li>
    </ul>
    <p class="small">Simulation results are engineering aids and must be checked by a qualified engineer. FDS and Smokeview are developed by NIST and are not part of FireTwins.</p>
  </div>
</footer>
<script src="{root}js/main.js" defer></script>
</body>
</html>
"""


def video(name: str, label: str, caption: str, hero: bool = False) -> str:
    cls = "media hero-media" if hero else "media"
    return f"""<figure class="{cls}">
  <video muted loop playsinline preload="none" poster="{{ROOT}}assets/media/{name}-poster.jpg" aria-label="{html.escape(label)}" controls>
    <source data-src="{{ROOT}}assets/media/{name}.webm" type="video/webm">
    <source data-src="{{ROOT}}assets/media/{name}.mp4" type="video/mp4">
  </video>
  <button class="vbtn" type="button" aria-label="Pause animation" hidden>Pause</button>
  <figcaption>{caption}</figcaption>
</figure>"""


PAGES: dict[str, str] = {}


def add(rel, title, desc, body, **kw):
    PAGES[rel] = frame(rel, title, desc, body, **kw)


# ---- Home -------------------------------------------------------------------------------------------------------------
total_files = sum(case_counts(c["folder"])[0] for c in CASES.values())
ident_files = sum(case_counts(c["folder"])[1] for c in CASES.values())

org_ld = f"""<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"FireTwins","url":"{DOMAIN}/","email":"{EMAIL}","logo":"{DOMAIN}/assets/img/logo.svg"}}</script>"""

add("index.html", "FireTwins: fire simulation you can verify",
    "FDS fire and smoke modelling for buildings, tunnels and industrial spaces, backed by open tools and published validation.",
    f"""
<section class="hero">
  <div class="hero-bg">{video("hero-couch-fire", "Animated 3D view of a simulated couch fire with smoke and temperature slices", "Couch-fire demonstration model, computed with FDS and shown in the FireTwins results viewer.", hero=True)}</div>
  <div class="wrap hero-text">
    <p class="eyebrow">Fire dynamics consulting</p>
    <h1>Fire simulation you can verify.</h1>
    <p class="lead">FDS fire and smoke modelling for buildings, tunnels and industrial spaces. Open tools, and validation cases you can download and repeat.</p>
    <p class="cta"><a class="btn" href="mailto:{EMAIL}?subject=Project%20enquiry">Request a consultation</a> <a class="btn ghost" href="{{ROOT}}validation.html">See the validation</a></p>
  </div>
</section>

<section class="wrap section">
  <h2>What we do</h2>
  <div class="cards">
    <article class="card"><h3>Fire and smoke modelling</h3><p>Fire scenarios in buildings and infrastructure, modelled with the NIST Fire Dynamics Simulator.</p></article>
    <article class="card"><h3>Smoke control and ventilation</h3><p>Smoke movement, ventilation and tenability studies, checked against your design criteria.</p></article>
    <article class="card"><h3>Model review and training</h3><p>Independent review of existing FDS models, and practical training for engineering teams.</p></article>
  </div>
  <p><a href="{{ROOT}}services.html">All services</a></p>
</section>

<section class="band">
  <div class="wrap section">
    <h2>Validation in the open</h2>
    <p class="lead2">We publish our validation work so you can check it. Today that is {len(CASES)} case sets from the FDS validation suite: FireTwins builds each FDS input file, and an automatic comparison against the official input shows <strong>no real differences in {ident_files} of {total_files} input files</strong>. The Aalto Woods case also compares simulated results with the experiment.</p>
    <p><a class="btn" href="{{ROOT}}validation.html">Open the validation</a></p>
  </div>
</section>

<section class="wrap section two">
  <div>
    <h2>Free, open-source software</h2>
    <p>FireTwins is a desktop program for building, running and viewing FDS models. It is free software under the GNU General Public License, and its source code is public.</p>
    <p><a class="btn ghost-dark" href="{{ROOT}}software.html">About the software</a></p>
  </div>
  <div>{video("room-temperature", "Animated temperature slice through a compartment with a door opening", "Compartment with a door opening, temperature slice. Demonstration model.")}</div>
</section>
""", ld=org_ld)

# ---- Services ---------------------------------------------------------------------------------------------------------
add("services.html", "Services",
    "FDS fire and smoke modelling, smoke control and tenability studies, model review and training.",
    f"""
<section class="wrap section page-head">
  <h1>Services</h1>
  <p class="lead2">We use the NIST Fire Dynamics Simulator (FDS) to answer practical fire-safety questions. Every study follows the same open, checkable method.</p>
</section>
<section class="wrap section">
  <div class="cards">
    <article class="card"><h3>Fire and smoke modelling</h3><p>Design fires, smoke spread, temperatures and visibility in buildings, tunnels, car parks and industrial spaces.</p></article>
    <article class="card"><h3>Tenability studies</h3><p>Conditions along escape routes over time: temperature, smoke and visibility, compared with the criteria you specify.</p></article>
    <article class="card"><h3>Ventilation and smoke control</h3><p>Natural and mechanical ventilation, smoke-control concepts and their effect on the fire environment.</p></article>
    <article class="card"><h3>Model review</h3><p>Independent review of an existing FDS input: geometry, meshes, fire definition, boundary conditions and output.</p></article>
    <article class="card"><h3>Training</h3><p>Hands-on introductions to FDS and to the FireTwins software for engineering teams.</p></article>
  </div>
</section>
<section class="band"><div class="wrap section">
  <h2>How a study runs</h2>
  <ol class="steps">
    <li><strong>Brief.</strong> We agree the questions, the criteria and the information needed.</li>
    <li><strong>Model.</strong> We build the FDS model from your drawings and state every assumption.</li>
    <li><strong>Run and check.</strong> We run the simulation, check the model and the numerics, and test sensitivity where it matters.</li>
    <li><strong>Report.</strong> You receive the results, the inputs and the assumptions, so the work can be reviewed and repeated.</li>
  </ol>
  <p class="small">Simulation results are engineering aids and must be checked by a qualified engineer before they are used for design decisions.</p>
  <p><a class="btn" href="mailto:{EMAIL}?subject=Quote%20request">Request a quote</a></p>
</div></section>
""")

# ---- Validation index -----------------------------------------------------------------------------------------------
rows = ""
for c in CASES.values():
    n, k = case_counts(c["folder"])
    rows += (f'<tr><td><a href="{{ROOT}}validation/{c["page"]}">{c["name"]}</a></td><td>{n}</td><td>{k} of {n}</td>'
             f'<td>{"Yes" if c["hasl2"] else "Not yet published"}</td></tr>')
add("validation.html", "Validation",
    "Open validation cases from the FDS validation suite: input reproduction and results comparison, with downloadable files.",
    f"""
<section class="wrap section page-head">
  <h1>Validation</h1>
  <p class="lead2">We validate our own work in the open. The cases come from the FDS validation suite, published by NIST with the FDS source. Each case page says exactly what has been shown, and what has not.</p>
</section>
<section class="wrap section">
  <h2>Two levels of evidence</h2>
  <div class="cards two-cards">
    <article class="card"><h3>Level 1: input reproduction</h3><p>FireTwins builds the FDS input file of a case. An automatic comparison with the official input, after normalising order and default values, lists every real difference. This shows that FireTwins writes correct FDS input. It says nothing about the results of FDS.</p></article>
    <article class="card"><h3>Level 2: results comparison</h3><p>The case is run with FDS and the results are compared with the experiment. We publish this level per case, only after the run has been completed and reviewed.</p></article>
  </div>
  <h2>The cases</h2>
  <div class="table-wrap"><table>
    <thead><tr><th>Case</th><th>Input files compared</th><th>No real difference</th><th>Results comparison</th></tr></thead>
    <tbody>{rows}</tbody>
  </table></div>
  <p class="small">Reference inputs: the Validation folder of the FDS repository (firemodels/fds). Results use FDS {FDS_VERSION}.</p>
  <h2>What this does not claim</h2>
  <ul>
    <li>NIST develops and validates FDS. These cases test how FireTwins prepares and runs FDS. NIST does not endorse FireTwins or our services.</li>
    <li>Level 1 does not show that FDS predicts a given fire. Level 2 does, for the cases where it is published, and only within the stated differences.</li>
  </ul>
</section>
""")


def case_page(key, c):
    n, k = case_counts(c["folder"])
    f = f"{{ROOT}}validation/files/{c['folder']}"
    l2 = ""
    if key == "aalto":
        l2 = f"""
<h2>Level 2: results comparison</h2>
<p>Case: spruce, flaming, 25 kW/m². We ran the input built in FireTwins and the official reference input with the same FDS version ({FDS_VERSION}) and compared the heat release rate per unit area with the experiment.</p>
<figure class="plot"><img src="{{ROOT}}assets/img/aalto-hrr.png" width="1120" height="644" loading="lazy" alt="Heat release rate per unit area over 30 minutes: the experiment, the reference input run and the FireTwins-built input run. The two FDS curves lie on top of each other and stay below the experiment.">
<figcaption>The two FDS curves coincide. Both stay below the experiment in the early peak and the second maximum.</figcaption></figure>
<div class="table-wrap"><table><thead><tr><th>Measure</th><th>Value</th></tr></thead><tbody>
<tr><td>Peak, experiment</td><td>141.8 kW/m²</td></tr>
<tr><td>Peak, input built in FireTwins</td><td>51.6 kW/m²</td></tr>
<tr><td>Peak, reference input</td><td>51.8 kW/m²</td></tr>
<tr><td>Largest difference between the two FDS runs</td><td>0.44 kW/m²</td></tr>
<tr><td>RMS difference from the experiment</td><td>25.94 (FireTwins input) and 25.91 (reference input) kW/m²</td></tr>
</tbody></table></div>
<p>What this shows: an input built in FireTwins gives the same FDS result as the official input. It also shows that FDS under-predicts this experiment in both cases, which is consistent with the FDS curve published in the NIST validation guide. We report the difference as it is.</p>"""
    else:
        l2 = """
<h2>Level 2: results comparison</h2>
<p>Not yet published for this case. Until the run has been completed and reviewed, this page claims Level 1 only.</p>"""
    body = f"""
<section class="wrap section page-head">
  <p class="eyebrow"><a href="{{ROOT}}validation.html">Validation</a></p>
  <h1>{c['name']}</h1>
  <p class="lead2">{c['blurb']}</p>
</section>
<section class="wrap section prose">
  <h2>Level 1: input reproduction</h2>
  <p><strong>{k} of {n} input files show no real difference</strong> between the file FireTwins generated and the official reference input. Both files are normalised first: references merged, keywords sorted, numbers written alike, and FDS default values, names and identical ramps hidden. What remains is a real difference.</p>
  <ul>
    <li><a href="{f}/diff_html/index.html">Browse the comparison, file by file</a> (each case folder also holds the generated and the merged reference input)</li>
    <li><a href="{f}/diff_report.md">Comparison report (text)</a></li>
  </ul>
  {l2}
  <h2>Repeat it</h2>
  <p>The generated and reference input files are in the comparison download above. Run both with FDS {FDS_VERSION} and compare the output. The reference data and experiment descriptions are in the NIST FDS Validation Guide.</p>
</section>"""
    add(f"validation/{c['page']}", f"{c['name']} validation", f"{c['name']}: FireTwins input reproduction against the official FDS validation inputs" + (" and results comparison." if c["hasl2"] else "."), body)


for key, c in CASES.items():
    case_page(key, c)

# ---- Software ---------------------------------------------------------------------------------------------------------
sw_ld = f"""<script type="application/ld+json">{{"@context":"https://schema.org","@type":"SoftwareApplication","name":"FireTwins","applicationCategory":"EngineeringApplication","operatingSystem":"Windows","license":"https://www.gnu.org/licenses/gpl-3.0.html","isAccessibleForFree":true,"url":"{DOMAIN}/software.html"}}</script>"""
add("software.html", "Software",
    "FireTwins is free, open-source software for building, running and viewing FDS fire models.",
    f"""
<section class="wrap section page-head">
  <h1>FireTwins software</h1>
  <p class="lead2">A desktop program for building, running and viewing FDS models. Free software under the GNU General Public License, with public source code.</p>
  <p class="cta"><a class="btn" href="{INSTALLER}">Download for Windows</a> <a class="btn ghost-dark" href="{REPO}">Source code</a> <span class="badge">Microsoft Store: coming soon</span></p>
</section>
<section class="wrap section">
  <h2>Download</h2>
  <p><a href="{INSTALLER}">FireTwins-Setup-{INSTALLER_VERSION}.exe</a> for Windows, {INSTALLER_SIZE}. No account is needed. All releases are on the <a href="{RELEASES}">releases page</a>.</p>
  <p>To check the download, compare its SHA-256 checksum:<br><code>{INSTALLER_SHA256}</code></p>
  <p>The installer is not code-signed, so Windows may show a warning on first run. FDS and Smokeview are installed separately.</p>
</section>
<section class="wrap section two">
  <div>
    <h2>What it does</h2>
    <ul>
      <li>Builds the FDS input file from a 3D model: meshes, obstructions, vents, surfaces, materials, reactions and devices.</li>
      <li>Imports building models and converts them into FDS geometry.</li>
      <li>Checks the model, runs FDS and Smokeview, and monitors the run.</li>
      <li>Shows results in 3D with slices, smoke and plots, and exports animations.</li>
      <li>Keeps scenarios, libraries and an undo history, and can be scripted from Python.</li>
    </ul>
    <p class="small">FDS and Smokeview are developed by NIST and are installed separately. They are not part of FireTwins.</p>
  </div>
  <div><figure class="plot"><img src="{{ROOT}}assets/img/app-model.webp" width="1200" height="655" loading="lazy" alt="The FireTwins window with the project tree on the left and a 3D model of a test enclosure"><figcaption>The FireTwins editor with a validation model open.</figcaption></figure></div>
</section>
<section class="band"><div class="wrap section">
  <h2>Licence</h2>
  <p>FireTwins is free software under the GNU General Public License, version 3 or later. You may use, study, change and share it under the terms in the <a href="{{ROOT}}legal.html">licence information</a>.</p>
</div></section>
""", ld=sw_ld)

# ---- Gallery ----------------------------------------------------------------------------------------------------------
add("gallery.html", "Gallery",
    "Animated FDS simulations rendered in the FireTwins results viewer.",
    f"""
<section class="wrap section page-head">
  <h1>Gallery</h1>
  <p class="lead2">Short animations of FDS simulations, rendered in the FireTwins results viewer. These are demonstration models, not project results.</p>
</section>
<section class="wrap section gallery">
  {video("hero-couch-fire", "Animated 3D view of a simulated couch fire with smoke and temperature slices", "Couch fire: heat release, smoke and temperature slices.")}
  {video("couch-plume", "Animated temperature plume rising from a burning couch", "Couch fire: temperature slice through the plume.")}
  {video("room-temperature", "Animated temperature slice through a compartment with a door opening", "Compartment with a door opening: temperature slice.")}
</section>
""")

# ---- About ------------------------------------------------------------------------------------------------------------
add("about.html", "About",
    "How FireTwins works: open tools, stated assumptions, and validation that can be repeated.",
    f"""
<section class="wrap section page-head">
  <h1>About FireTwins</h1>
  <p class="lead2">FireTwins is a fire-simulation consultancy and an open-source software project, built around one idea: a simulation result is only useful if someone else can check it.</p>
</section>
<section class="wrap section prose">
  <h2>How we work</h2>
  <ul>
    <li><strong>Open tools.</strong> We use FDS from NIST and our own free, open-source software, so clients are never locked in.</li>
    <li><strong>Stated assumptions.</strong> Every report lists the inputs, the assumptions and the version of FDS used.</li>
    <li><strong>Published validation.</strong> We test our tools against the FDS validation suite and publish the outcome, including the differences.</li>
    <li><strong>Honest limits.</strong> Results are engineering aids. They need review by a qualified engineer.</li>
  </ul>
  <!-- OWNER: add a short, factual biography and background here before launch. -->
  <h2>Get in touch</h2>
  <p>Write to <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
</section>
""")

# ---- Contact ----------------------------------------------------------------------------------------------------------
add("contact.html", "Contact",
    "Contact FireTwins about a fire-simulation project, a model review or training.",
    f"""
<section class="wrap section page-head">
  <h1>Contact</h1>
  <p class="lead2">Tell us about your project. We work with clients worldwide.</p>
  <p class="cta"><a class="btn" href="mailto:{EMAIL}?subject=Project%20enquiry">Email {EMAIL}</a></p>
</section>
<section class="wrap section prose">
  <h2>Helpful to include</h2>
  <ul>
    <li>What the building or space is, and where it is.</li>
    <li>The question you need answered, and any criteria or codes that apply.</li>
    <li>Drawings or models you already have, and your time frame.</li>
  </ul>
  <p class="small">We use your email only to reply to your enquiry. See the <a href="{{ROOT}}legal.html#privacy">privacy notice</a>.</p>
</section>
""")

# ---- Legal ------------------------------------------------------------------------------------------------------------
add("legal.html", "Legal and licence",
    "Software licence, third-party notices, privacy notice and disclaimer for FireTwins.",
    f"""
<section class="wrap section page-head"><h1>Legal and licence</h1></section>
<section class="wrap section prose">
  <h2 id="licence">Software licence</h2>
  <p>FireTwins is free software under the GNU General Public License, version 3 or later, with no warranty. The licence text, the third-party notices and the additional permission for plug-ins are in the <a href="{REPO}">source repository</a> and in the licenses folder installed with the program.</p>
  <h2 id="thirdparty">Third-party software</h2>
  <p>The Fire Dynamics Simulator (FDS) and Smokeview are developed by the National Institute of Standards and Technology (NIST). They are not part of FireTwins, and NIST does not endorse FireTwins or its services. Other components and their licences are listed in the third-party notices in the repository.</p>
  <h2 id="disclaimer">Disclaimer</h2>
  <p>Simulation results are engineering aids. They depend on the model and its assumptions, and must be checked by a qualified engineer before they are used for design or safety decisions. The software and the information on this site are provided without warranty.</p>
  <h2 id="privacy">Privacy</h2>
  <p>This site sets no cookies and uses no analytics. If you email us, we use your address and message only to reply to you. The hosting provider may keep standard server logs.</p>
  <h2 id="names">Names</h2>
  <p>FireTwins is the name of this software and service. Other product names belong to their owners.</p>
</section>
""")

PAGES["404.html"] = frame("404.html", "Page not found", "Page not found.",
    '<section class="wrap section page-head"><h1>Page not found</h1><p class="lead2">The page you asked for does not exist. <a href="{ROOT}index.html">Go to the home page</a>.</p></section>')

# ---- CSS / JS / images / SEO files ----------------------------------------------------------------------------------------
CSS = r""":root{--navy:#0f2742;--navy2:#16365c;--accent:#e8590c;--accent-d:#c24a08;--bg:#fff;--bg2:#f2f5f9;--text:#1b2733;--muted:#566574;--line:#d9e0e8;--max:1100px}
@media (prefers-color-scheme:dark){:root{--bg:#10171f;--bg2:#17212c;--text:#e6ebf0;--muted:#a3b1bf;--line:#2a3846}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;font:1rem/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--text);background:var(--bg)}
img,video{max-width:100%;height:auto;display:block}
a{color:var(--accent-d)}
@media (prefers-color-scheme:dark){a{color:#ff9a5c}}
.wrap{max-width:var(--max);margin:0 auto;padding:0 16px}
.skip{position:absolute;left:-999px;top:0;background:#fff;color:#000;padding:8px 12px;z-index:100}
.skip:focus{left:8px;top:8px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.site-header{background:var(--navy);color:#fff;position:sticky;top:0;z-index:50}
.bar{display:flex;align-items:center;justify-content:space-between;min-height:60px}
.brand{display:flex;align-items:center;gap:10px;color:#fff;text-decoration:none;font-weight:700;font-size:1.2rem}
nav ul{list-style:none;margin:0;padding:0;display:flex;gap:4px}
nav a{display:block;padding:10px 12px;color:#dbe6f3;text-decoration:none;border-radius:6px}
nav a:hover,nav a[aria-current]{background:var(--navy2);color:#fff}
.nav-toggle{display:none;background:none;border:0;padding:10px;cursor:pointer}
.nav-toggle span{display:block;width:24px;height:2px;background:#fff;margin:5px 0}
@media (max-width:760px){
  .nav-toggle{display:block}
  nav{position:absolute;left:0;right:0;top:100%;background:var(--navy);display:none;border-top:1px solid var(--navy2)}
  nav.open{display:block}
  nav ul{flex-direction:column;padding:8px 16px}
}
h1{font-size:clamp(1.9rem,5vw,3rem);line-height:1.15;margin:.2em 0 .4em}
h2{font-size:clamp(1.4rem,3.2vw,1.9rem);margin:1.6em 0 .5em;line-height:1.25}
h3{margin:.2em 0 .3em}
.section{padding-top:24px;padding-bottom:24px}
.page-head{padding-top:40px}
.eyebrow{text-transform:uppercase;letter-spacing:.08em;font-size:.8rem;color:var(--accent-d);font-weight:700;margin:0}
.lead{font-size:1.2rem;max-width:40em}
.lead2{font-size:1.1rem;color:var(--muted);max-width:46em}
.small{font-size:.88rem;color:var(--muted)}
.btn{display:inline-block;background:var(--accent);color:#fff!important;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:600;margin:4px 8px 4px 0}
.btn:hover{background:var(--accent-d)}
.btn.ghost{background:transparent;border:2px solid #fff}
.btn.ghost-dark{background:transparent;border:2px solid var(--accent);color:var(--accent-d)!important}
.badge{display:inline-block;border:1px dashed var(--line);padding:8px 12px;border-radius:8px;color:var(--muted);font-size:.9rem}
.hero{position:relative;background:#14171c;color:#fff;overflow:hidden}
.hero-bg{position:absolute;inset:0;opacity:.55}
.hero-bg .media{margin:0;height:100%}
.hero-bg video{width:100%;height:100%;object-fit:cover}
.hero-bg figcaption{display:none}
.hero-bg .vbtn{display:none}
.hero-text{position:relative;padding-top:72px;padding-bottom:84px}
.hero-text h1{max-width:14em}
.hero::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(15,39,66,.92),rgba(15,39,66,.35));pointer-events:none}
.hero-text{z-index:2}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.two-cards{grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
.card{border:1px solid var(--line);border-radius:10px;padding:16px 18px;background:var(--bg)}
.band{background:var(--bg2)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:28px;align-items:center}
@media (max-width:760px){.two{grid-template-columns:1fr}}
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px}
.media{margin:0;position:relative}
.media video{width:100%;border-radius:10px;background:#1d1f23}
.media figcaption,.plot figcaption{font-size:.88rem;color:var(--muted);margin-top:6px}
.vbtn{position:absolute;right:10px;top:10px;background:rgba(0,0,0,.6);color:#fff;border:0;border-radius:6px;padding:6px 10px;cursor:pointer;font-size:.8rem}
.plot{margin:0}
.plot img{width:100%;border:1px solid var(--line);border-radius:8px}
.table-wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;min-width:480px}
th,td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
th{background:var(--bg2)}
.steps{padding-left:1.2em}.steps li{margin:.5em 0}
.prose{max-width:46em}
.site-footer{background:var(--navy);color:#cfdbe9;padding:28px 0;margin-top:40px}
.site-footer a{color:#fff}
.foot{display:grid;grid-template-columns:2fr 1fr;gap:20px}
.foot .small{grid-column:1/-1;color:#a9bbd0}
.foot-links{list-style:none;margin:0;padding:0}
@media (max-width:760px){.foot{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""

JS = r"""(function(){
  var t=document.querySelector('.nav-toggle'),n=document.getElementById('site-nav');
  if(t&&n){t.addEventListener('click',function(){var o=n.classList.toggle('open');t.setAttribute('aria-expanded',o);});}
  var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  var c=navigator.connection||{};var save=c.saveData||/(^|-)2g$/.test(c.effectiveType||'');
  document.querySelectorAll('.media').forEach(function(fig){
    var v=fig.querySelector('video'),b=fig.querySelector('.vbtn');if(!v)return;
    function load(){v.querySelectorAll('source[data-src]').forEach(function(s){s.src=s.dataset.src;s.removeAttribute('data-src');});v.load();}
    function setBtn(){if(b){b.textContent=v.paused?'Play':'Pause';b.setAttribute('aria-label',v.paused?'Play animation':'Pause animation');}}
    if(b){b.hidden=false;v.removeAttribute('controls');
      b.addEventListener('click',function(){if(!v.querySelector('source').src){load();}if(v.paused){v.play();}else{v.pause();}});
      v.addEventListener('play',setBtn);v.addEventListener('pause',setBtn);}
    if(reduce||save){setBtn();if(b)b.textContent='Play';return;}
    if(!('IntersectionObserver' in window)){return;}
    var io=new IntersectionObserver(function(es){es.forEach(function(e){
      if(e.isIntersecting){if(!v.querySelector('source').src){load();}var p=v.play();if(p&&p.catch){p.catch(function(){});}}
      else{v.pause();}});},{threshold:0.25});
    io.observe(v);
  });
})();
"""

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="FireTwins"><path d="M24 6c2 9 12 13 12 25 0 8-5 13-12 13S12 39 12 31c0-6 3-9 5-12 1 4 3 5 4 5-1-7 0-13 3-18z" fill="#e8590c"/><path d="M40 20c2 8 11 12 11 23 0 8-5 15-14 15-6 0-10-3-12-8 9 1 15-4 15-13 0-6-3-10-5-14 2 0 4-1 5-3z" fill="#ffb27a"/></svg>"""
FAVICON = LOGO

SITEMAP_PAGES = [r for r in PAGES if r != "404.html"]


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    for rel, text in PAGES.items():
        write(SITE / rel, text)
    write(SITE / "css" / "style.css", CSS)
    write(SITE / "js" / "main.js", JS)
    write(SITE / "assets" / "img" / "logo.svg", LOGO)
    write(SITE / "assets" / "img" / "favicon.svg", FAVICON)
    urls = "".join(f"  <url><loc>{DOMAIN}/{'' if r == 'index.html' else r}</loc></url>\n" for r in sorted(SITEMAP_PAGES))
    write(SITE / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    write(SITE / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n")
    print(f"wrote {len(PAGES)} pages to {SITE}")


if __name__ == "__main__":
    main()
