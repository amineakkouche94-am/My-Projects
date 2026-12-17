#!/usr/bin/env python3
"""Build the website from data/site.yaml into ../docs (served by GitHub Pages from the /docs folder).

No framework, no JavaScript, no external requests: plain HTML pages, one stylesheet, self-hosted fonts, and the
figures and report PDFs copied from the project folders next to this one (override with PROJECTS_DIR).

    python3 build.py            # writes ../docs/
"""
from __future__ import annotations

import html
import os
import re
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
PROJECTS = Path(os.environ.get('PROJECTS_DIR', ROOT.parent))
OUT = Path(os.environ.get('SITE_OUT', ROOT.parent / 'docs'))
UNITS = r'(s|ms|m|mm|%|K|°C|kB|KB|B|Hz|dB|V|mV|LUT|FF|DSP|cycles|seeds|samples|bytes)'


def E(text) -> str:
    """Escape for HTML and keep numbers with their units on one line (non-breaking space)."""
    out = html.escape(str(text))
    return re.sub(r'(\d) ' + UNITS + r'(?=[\s.,;:)\]]|$)', '\\1\u00a0\\2', out)


def load() -> dict:
    return yaml.safe_load((ROOT / 'data' / 'site.yaml').read_text(encoding='utf-8'))


def repo_url(site: dict, p: dict) -> str | None:
    repo = site['profile'].get('repository')
    return f"{repo.rstrip('/')}/tree/main/{p['repo']}" if repo else None


# --------------------------------------------------------------------------------------------- graphics
SHORT = {'p1': 'FPGA', 'p2': 'FIRMWARE', 'p3': 'SIL / V&amp;V', 'p4': 'PLC', 'p5': 'ROS 2', 'p6': 'CORTEX-M4',
         'p7': 'PYTHON'}


def board_svg(site: dict) -> str:
    """Hero graphic: a small circuit board whose seven pads are the seven projects (each pad is a link)."""
    P = {p['id']: p for p in site['projects']}
    pads = [('p1', 30, 70), ('p2', 30, 183), ('p3', 30, 296), ('p4', 370, 70), ('p5', 370, 183), ('p6', 370, 296),
            ('p7', 200, 334)]
    traces = {'p1': 'M150 87 H172 L182 97 V155 L192 165 H200', 'p2': 'M150 200 H200',
              'p3': 'M150 313 H172 L182 303 V245 L192 235 H200', 'p4': 'M370 87 H348 L338 97 V155 L328 165 H320',
              'p5': 'M370 200 H320', 'p6': 'M370 313 H348 L338 303 V245 L328 235 H320', 'p7': 'M260 334 V260'}
    vias = {'p1': (182, 126), 'p3': (182, 274), 'p4': (338, 126), 'p6': (338, 274), 'p7': (260, 297)}
    out = ['<svg class="board" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 400" '
           'aria-labelledby="board-t board-d" role="group">',
           '<title id="board-t">The seven projects as the pads of one circuit board</title>',
           '<desc id="board-d">A green circuit board with a central chip. Seven traces lead from the chip to seven '
           'labelled pads; each pad links to one project page.</desc>',
           '<rect x="4" y="4" width="512" height="392" rx="18" class="b-mask"/>',
           '<rect x="14" y="14" width="492" height="372" rx="12" class="b-silk-frame"/>']
    for cx, cy in ((26, 26), (494, 26), (26, 374), (494, 374)):
        out.append(f'<circle cx="{cx}" cy="{cy}" r="7" class="b-hole"/>')
    # chip with pins on four sides
    out.append('<g class="b-chip-pins">')
    for i in range(8):
        o = 147 + i * 15
        out += [f'<rect x="{o + 50}" y="133" width="6" height="8"/>', f'<rect x="{o + 50}" y="259" width="6" height="8"/>',
                f'<rect x="193" y="{o - 3}" width="8" height="6"/>', f'<rect x="319" y="{o - 3}" width="8" height="6"/>']
    out.append('</g>')
    out += ['<rect x="200" y="140" width="120" height="120" rx="6" class="b-chip"/>',
            '<circle cx="214" cy="154" r="3.5" class="b-pin1"/>',
            '<text x="260" y="196" class="b-chip-t">M.A.A.</text>',
            '<text x="260" y="214" class="b-chip-s">E3A · 2027</text>',
            '<text x="260" y="34" class="b-silk-t">AKKOUCHE-2026 · REV A</text>']
    for pid, x, y in pads:
        p = P[pid]
        out.append(f'<a href="projects/{p["slug"]}.html" class="b-link">')
        out.append(f'<title>{E(p["ref"])}: {E(p["title"])}</title>')
        out.append(f'<path d="{traces[pid]}" class="b-trace"/>')
        if pid in vias:
            out.append(f'<circle cx="{vias[pid][0]}" cy="{vias[pid][1]}" r="4.5" class="b-via"/>')
        out.append(f'<rect x="{x - 4}" y="{y - 4}" width="128" height="42" rx="7" class="b-silk-box"/>')
        out.append(f'<rect x="{x}" y="{y}" width="120" height="34" rx="5" class="b-pad"/>')
        out.append(f'<text x="{x + 60}" y="{y + 22}" class="b-pad-t">{E(p["ref"])} · {SHORT[pid]}</text>')
        out.append('</a>')
    out.append('</svg>')
    return '\n'.join(out)


def p6_svg() -> str:
    """Diagram for P6 (the repository has no figure of this): three verification levels."""
    boxes = [('Unicorn', 'instruction set', '51 / 51 tests'),
             ('QEMU netduinoplus2', 'STM32F405 model:|TIM2, USART2, NVIC', '42 / 42 + 7 / 7 checks'),
             ('Register model', 'GPIO in Python', '6 / 6 tests')]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 300" role="img" aria-labelledby="p6t p6d">',
             '<title id="p6t">Verification levels of the Cortex-M4 work</title>',
             '<desc id="p6d">The same firmware sources are checked on three levels: Unicorn executes the assembly '
             'functions instruction by instruction, QEMU runs whole images on an STM32F405 model, and a Python '
             'register model checks GPIO configuration.</desc>',
             '<rect x="0" y="0" width="720" height="300" fill="#FFFFFF"/>',
             '<rect x="225" y="16" width="270" height="56" rx="8" fill="#1F4A3D"/>',
             '<text x="360" y="40" text-anchor="middle" font-size="15" font-weight="600" fill="#F2F5F1" '
             'font-family="IBM Plex Sans, sans-serif">Firmware sources</text>',
             '<text x="360" y="60" text-anchor="middle" font-size="12" fill="#CFE0D6" '
             'font-family="IBM Plex Mono, monospace">C + Thumb-2 assembly, GNU</text>']
    for k, (t, sub, res) in enumerate(boxes):
        x = 20 + k * 236
        parts += [f'<path d="M360 72 V100 H{x + 106} V136" fill="none" stroke="#B8692E" stroke-width="2.5"/>',
                  f'<circle cx="{x + 106}" cy="100" r="4" fill="#FFFFFF" stroke="#B8692E" stroke-width="2"/>',
                  f'<rect x="{x}" y="136" width="212" height="132" rx="8" fill="#FBFAF6" stroke="#CFC9BA" stroke-width="1.5"/>',
                  f'<text x="{x + 106}" y="170" text-anchor="middle" font-size="15" font-weight="600" fill="#172026" '
                  f'font-family="IBM Plex Sans, sans-serif">{E(t)}</text>',
                  *[f'<text x="{x + 106}" y="{194 + 16 * i}" text-anchor="middle" font-size="12" fill="#4B5560" '
                    f'font-family="IBM Plex Sans, sans-serif">{E(line_)}</text>' for i, line_ in enumerate(sub.split('|'))],
                  f'<text x="{x + 106}" y="240" text-anchor="middle" font-size="14" font-weight="500" fill="#8C4A17" '
                  f'font-family="IBM Plex Mono, monospace">{E(res)}</text>']
    parts.append('</svg>')
    return '\n'.join(parts)


# --------------------------------------------------------------------------------------------- pages
def page(title: str, body: str, depth: int, site: dict, description: str, base: str | None = None) -> str:
    up = base if base else '../' * depth
    nav = [('Projects', f'{up}index.html#projects'), ('Skills', f'{up}index.html#skills'),
           ('About', f'{up}index.html#about'), ('Contact', f'{up}index.html#contact')]
    nav_html = ''.join(f'<li><a href="{h}">{E(t)}</a></li>' for t, h in nav)
    pr = site['profile']
    name = E(pr['name'])
    links = []
    if pr.get('email'):
        links.append(f'<a href="mailto:{E(pr["email"])}">Email</a>')
    if pr.get('github'):
        links.append(f'<a href="{E(pr["github"])}">GitHub</a>')
    if pr.get('linkedin'):
        links.append(f'<a href="{E(pr["linkedin"])}">LinkedIn</a>')
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(description)}">
<meta name="author" content="{name}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(description)}">
<meta property="og:type" content="website">
<link rel="preload" href="{up}assets/fonts/ibm-plex-sans-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/site.css">
<link rel="icon" href="{up}assets/favicon.svg" type="image/svg+xml">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{up}index.html"><span class="brand-chip" aria-hidden="true"></span>{name}</a>
    <nav aria-label="Main"><ul>{nav_html}</ul></nav>
  </div>
</header>
<main id="main" tabindex="-1">
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-inner">
    <p>© 2026 {name} · Electronics and embedded systems</p>
    <p class="footer-links">{' · '.join(links)}</p>
  </div>
</footer>
</body>
</html>
'''


def card(site: dict, p: dict) -> str:
    repo = repo_url(site, p)
    repo_html = f'<a class="btn btn-ghost" href="{E(repo)}">Code</a>' if repo else ''
    return f'''<article class="card" aria-labelledby="t-{p['id']}">
  <p class="card-meta"><span class="ref">{E(p['ref'])}</span><span class="domain">{E(p['domain'])}</span></p>
  <h3 id="t-{p['id']}"><a href="projects/{p['slug']}.html">{E(p['title'])}</a></h3>
  <p class="problem">{E(p['problem'])}</p>
  <div class="result"><p>{E(p['key_result']['text'])}</p></div>
  <ul class="chips" aria-label="Technologies">{''.join(f'<li>{E(t)}</li>' for t in p['tech'])}</ul>
  <div class="actions">
    <a class="btn" href="projects/{p['slug']}.html">Details</a>
    <a class="btn btn-ghost" href="reports/{p['slug']}.pdf">Report (PDF)</a>
    {repo_html}
  </div>
</article>'''


def figure_html(p: dict, fig: dict, depth: int) -> str:
    if fig['src'] == 'SVG_P6':
        return f'<figure>{p6_svg()}<figcaption>{E(fig["caption"])}</figcaption></figure>'
    src = f'{"../" * depth}assets/img/{p["slug"]}/{Path(fig["src"]).name}'
    # the image links to itself so that a dense figure can be opened full size (on a phone in particular)
    return (f'<figure><a class="fig-link" href="{src}"><img src="{src}" alt="{E(fig["alt"])}" loading="lazy"></a>'
            f'<figcaption>{E(fig["caption"])} <span class="fig-hint">Open the image for full size.</span>'
            f'</figcaption></figure>')


def index(site: dict) -> str:
    pr = site['profile']
    cards = '\n'.join(card(site, p) for p in site['projects'])
    by_id = {p['id']: p for p in site['projects']}
    skills = ''.join(
        f'<div class="skill"><h3>{E(s["group"])}</h3><p>{E(s["items"])}</p><p class="used-in">Used in '
        + ', '.join(f'<a href="projects/{by_id[i]["slug"]}.html">{E(by_id[i]["ref"])}</a>' for i in s['evidence'])
        + '</p></div>' for s in site['skills'])
    edu = ''.join(f'<li><span class="when">{E(e["period"])}</span><span class="what"><strong>{E(e["title"])}</strong>'
                  f'<br>{E(e["place"])}</span></li>' for e in pr['education'])
    exp = ''.join(f'<li><span class="when">{E(e["period"])}</span><span class="what"><strong>{E(e["title"])}</strong>'
                  + (f'<br>{E(e["place"])}' if e['place'] else '') + f'<br>{E(e["detail"])}</span></li>'
                  for e in pr['experience'])
    about = ''.join(f'<p>{E(t)}</p>' for t in pr['about'])
    contact = []
    if pr.get('email'):
        contact.append(f'<li><span class="c-label">Email</span><a href="mailto:{E(pr["email"])}">{E(pr["email"])}</a></li>')
    if pr.get('github'):
        contact.append(f'<li><span class="c-label">GitHub</span><a href="{E(pr["github"])}">'
                       f'{E(pr["github"].replace("https://", ""))}</a></li>')
    if pr.get('linkedin'):
        contact.append(f'<li><span class="c-label">LinkedIn</span><a href="{E(pr["linkedin"])}">'
                       f'{E(pr["linkedin"].replace("https://www.", "").replace("https://", ""))}</a></li>')
    contact.append(f'<li><span class="c-label">Location</span>{E(pr["location"])}</li>')
    hero_links = [f'<a class="btn" href="#projects">See the projects</a>']
    if pr.get('email'):
        hero_links.append(f'<a class="btn btn-ghost" href="mailto:{E(pr["email"])}">Email me</a>')
    if pr.get('github'):
        hero_links.append(f'<a class="btn btn-ghost" href="{E(pr.get("repository") or pr["github"])}">Code on GitHub</a>')
    body = f'''
<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-text">
      <p class="eyebrow">{E(pr['location'])}</p>
      <h1>{E(pr['name'])}</h1>
      <p class="lead">{E(pr['positioning'])}. M1 E3A, Université d'Évry Paris-Saclay.</p>
      <p class="objective">{E(pr['objective'])}</p>
      <p class="hero-actions">{''.join(hero_links)}</p>
    </div>
    <div class="hero-board">{board_svg(site)}<p class="board-hint">Each pad opens a project.</p></div>
  </div>
</section>
<section id="projects" class="section" aria-labelledby="h-projects">
  <div class="wrap">
    <p class="section-ref">Section 01</p>
    <h2 id="h-projects">Projects</h2>
    <p class="section-intro">Seven projects, from a multiplier-free FIR filter on an FPGA to a ROS 2 robot. Each has its
    code, tests, recorded results and an engineering report.</p>
    <div class="grid">
{cards}
    </div>
  </div>
</section>
<section id="skills" class="section section-alt" aria-labelledby="h-skills">
  <div class="wrap">
    <p class="section-ref">Section 02</p>
    <h2 id="h-skills">Technical skills</h2>
    <div class="skills">{skills}</div>
  </div>
</section>
<section id="about" class="section" aria-labelledby="h-about">
  <div class="wrap two-col">
    <div><p class="section-ref">Section 03</p><h2 id="h-about">About</h2>{about}</div>
    <div>
      <h2 class="h2-small">Education</h2><ul class="timeline">{edu}</ul>
      <h2 class="h2-small">Experience</h2><ul class="timeline">{exp}</ul>
      <h2 class="h2-small">Languages</h2><p>{E(pr['languages'])}</p>
    </div>
  </div>
</section>
<section id="contact" class="section section-alt" aria-labelledby="h-contact">
  <div class="wrap">
    <p class="section-ref">Section 04</p>
    <h2 id="h-contact">Contact</h2>
    <p class="section-intro">{E(pr['objective'])}</p>
    <ul class="contact">{''.join(contact)}</ul>
  </div>
</section>'''
    return page(f"{pr['name']} | Electronics and embedded systems", body, 0, site,
                f"{pr['name']}: {pr['positioning']}. Seven engineering projects in FPGA, embedded firmware, "
                "verification, industrial automation, robotics and Python.")


def project_page(site: dict, p: dict, prev: dict, nxt: dict) -> str:
    repo = repo_url(site, p)
    figs = [figure_html(p, p['figure'], 1)]
    if p.get('figure2'):
        figs.append(figure_html(p, p['figure2'], 1))
    lst = lambda xs: '<ul>' + ''.join(f'<li>{E(x)}</li>' for x in xs) + '</ul>'  # noqa: E731
    links = [f'<a class="btn" href="../reports/{p["slug"]}.pdf">Engineering report (PDF)</a>']
    if repo:
        links.append(f'<a class="btn btn-ghost" href="{E(repo)}">Source code on GitHub</a>')
    body = f'''
<article class="wrap project">
  <p class="crumbs"><a href="../index.html#projects">Projects</a> / <span class="ref">{E(p['ref'])}</span> {E(p['domain'])}</p>
  <h1>{E(p['title'])}</h1>
  <p class="period">{E(p['period'])}</p>
  <p class="lead">{E(p['problem'])}</p>
  <div class="result result-wide"><p>{E(p['key_result']['text'])}</p></div>
  <p class="project-links">{''.join(links)}</p>
  {figs[0]}
  <section aria-labelledby="h-arch"><h2 id="h-arch">Architecture</h2><p>{E(p['architecture'])}</p></section>
  <section aria-labelledby="h-impl"><h2 id="h-impl">Implementation</h2>{lst(p['implementation'])}</section>
  <section aria-labelledby="h-val"><h2 id="h-val">Verification and results</h2>{lst(p['validation'])}</section>
  {''.join(figs[1:])}
  <section aria-labelledby="h-next"><h2 id="h-next">Next steps</h2>{lst(p['next_steps'])}</section>
  <section aria-labelledby="h-tools"><h2 id="h-tools">Tools</h2>
    <ul class="chips">{''.join(f'<li>{E(t)}</li>' for t in p['tech'])}</ul></section>
  <nav class="pager" aria-label="Other projects">
    <a href="{prev['slug']}.html"><span class="ref">{E(prev['ref'])}</span> {E(prev['title'])}</a>
    <a href="{nxt['slug']}.html"><span class="ref">{E(nxt['ref'])}</span> {E(nxt['title'])}</a>
  </nav>
</article>'''
    return page(f"{p['title']} | {site['profile']['name']}", body, 1, site, p['problem'])


def main() -> int:
    site = load()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'projects').mkdir(parents=True)
    (OUT / 'reports').mkdir()
    (OUT / 'assets').mkdir()
    for f in ('site.css', 'favicon.svg', 'pcb-bg.svg'):
        shutil.copy(ROOT / 'src' / f, OUT / 'assets' / f)
    shutil.copytree(ROOT / 'src' / 'fonts', OUT / 'assets' / 'fonts')
    projects = site['projects']
    for k, p in enumerate(projects):
        repo = PROJECTS / p['repo']
        img_dir = OUT / 'assets' / 'img' / p['slug']
        img_dir.mkdir(parents=True)
        for key in ('figure', 'figure2'):
            f = p.get(key)
            if f and f['src'] != 'SVG_P6':
                shutil.copy(repo / f['src'], img_dir / Path(f['src']).name)
        shutil.copy(repo / p['report'], OUT / 'reports' / f"{p['slug']}.pdf")   # fails loudly if absent
        page_html = project_page(site, p, projects[k - 1], projects[(k + 1) % len(projects)])
        (OUT / 'projects' / f"{p['slug']}.html").write_text(page_html, encoding='utf-8')
    (OUT / 'index.html').write_text(index(site), encoding='utf-8')
    (OUT / '404.html').write_text(page('Page not found', '<div class="wrap notfound"><h1>Page not found</h1>'
                                       f'<p><a href="{E(site["profile"]["site_path"])}index.html">Back to the home page</a></p></div>', 0, site,
                                       'Page not found', base=site['profile']['site_path']), encoding='utf-8')
    (OUT / '.nojekyll').write_text('')
    n = sum(1 for _ in OUT.rglob('*') if _.is_file())
    print(f'docs/ written: {n} files')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
