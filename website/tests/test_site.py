"""Content and link tests for the built site (run build.py first).

- every local href/src in ../docs/ resolves to a file; no external requests (no http(s) src/stylesheet)
- every <img> has a non-empty alt; inline SVGs have <title>; one <h1> per page; headings do not skip levels
- every project has a page, a report PDF and a card
- every headline number exists in its source: the evidence quote is found in the named file of the project
  repository, and every number in the key result and validation bullets appears in that repository's README or
  results summaries
- no placeholder text and no private data patterns
"""
import os
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DIST = Path(os.environ.get('SITE_OUT', ROOT.parent / 'docs'))
PROJECTS = Path(os.environ.get('PROJECTS_DIR', ROOT.parent))
SITE = yaml.safe_load((ROOT / 'data' / 'site.yaml').read_text(encoding='utf-8'))
PAGES = sorted(DIST.rglob('*.html'))


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.imgs, self.headings, self.svg_titles, self.svgs, self.ids = [], [], [], 0, 0, []
        self._in_svg = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.append(a['id'])
        if tag in ('a', 'link') and 'href' in a:
            self.links.append(a['href'])
        if tag in ('img', 'script') and 'src' in a:
            self.links.append(a['src'])
        if tag == 'img':
            self.imgs.append(a.get('alt', ''))
        if re.fullmatch(r'h[1-6]', tag):
            self.headings.append(int(tag[1]))
        if tag == 'svg':
            self.svgs += 1
            self._in_svg = True
        if tag == 'title' and self._in_svg:
            self.svg_titles += 1

    def handle_endtag(self, tag):
        if tag == 'svg':
            self._in_svg = False


def parse(path):
    c = Collector()
    c.feed(path.read_text(encoding='utf-8'))
    return c


def test_site_was_built():
    assert (DIST / 'index.html').exists() and len(PAGES) == len(SITE['projects']) + 2


@pytest.mark.parametrize('page', PAGES, ids=lambda p: str(p.relative_to(DIST)))
def test_links_images_headings(page):
    c = parse(page)
    for href in c.links:
        if href.startswith(('mailto:', 'https://github.com', 'https://www.linkedin.com', 'https://linkedin.com',
                            'https://mail.google.com/mail/')):
            continue
        assert not href.startswith(('http://', 'https://', '//')), f'external resource {href}'
        target, _, frag = href.partition('#')
        if not target:
            assert frag in c.ids, f'missing anchor #{frag}'
            continue
        base = SITE['profile']['site_path']
        resolved = (DIST / target[len(base):]) if target.startswith(base) else (page.parent / target).resolve()
        assert resolved.exists(), f'{page.name}: broken link {href}'
        if frag:
            assert f'id="{frag}"' in resolved.read_text(encoding='utf-8'), f'missing anchor {href}'
    assert all(alt.strip() for alt in c.imgs), 'image without alt text'
    assert c.svg_titles >= c.svgs, 'inline SVG without <title>'
    assert c.headings.count(1) == 1, 'exactly one h1 per page'
    for a, b in zip(c.headings, c.headings[1:]):
        assert b <= a + 1, f'heading level jumps from h{a} to h{b}'


def test_links_leaving_the_home_page_open_a_new_tab():
    page = (DIST / 'index.html').read_text(encoding='utf-8')
    for tag in re.findall(r'<a [^>]*>', page):
        href = re.search(r'href="([^"]*)"', tag).group(1)
        if href.startswith(('#', 'mailto:')) or 'index.html' in href:   # in-page navigation stays in the tab
            continue
        assert 'target="_blank"' in tag and 'rel="noopener"' in tag, f'opens in the same tab: {tag}'


def test_email_opens_gmail_compose_and_shows_the_address():
    page = (DIST / 'index.html').read_text(encoding='utf-8')
    address = SITE['profile']['email']
    assert f'https://mail.google.com/mail/?view=cm&amp;fs=1&amp;to={address}' in page
    assert f'>{address}</a>' in page and f'mailto:{address}' in page


@pytest.mark.parametrize('p', SITE['projects'], ids=lambda p: p['id'])
def test_project_has_page_report_and_card(p):
    assert (DIST / 'projects' / f"{p['slug']}.html").exists()
    assert (DIST / 'reports' / f"{p['slug']}.pdf").stat().st_size > 10_000
    assert f'projects/{p["slug"]}.html' in (DIST / 'index.html').read_text(encoding='utf-8')
    for k in ('problem', 'architecture', 'implementation', 'validation', 'next_steps', 'tech'):
        assert p.get(k), f'{p["id"]} lacks {k}'


def numbers(text: str) -> set[str]:
    """Numbers with at least two significant characters (skip lone digits such as '3 seeds')."""
    out = set()
    for m in re.finditer(r'\d[\d,  ]*(?:\.\d+)?', text):
        n = re.sub(r'[,  ]', '', m.group(0)).rstrip('.')
        if len(n.replace('.', '')) >= 2:
            out.add(n)
    return out


def repo_text(p) -> str:
    repo = PROJECTS / p['repo']
    parts = [(repo / 'README.md').read_text(encoding='utf-8')]
    for f in list((repo / 'results').glob('*.md')) + list((repo / 'docs').glob('*.md')):
        parts.append(f.read_text(encoding='utf-8'))
    return re.sub(r'[,  ]', '', '\n'.join(parts))


@pytest.mark.parametrize('p', SITE['projects'], ids=lambda p: p['id'])
def test_headline_numbers_exist_in_the_repository(p):
    ev = p['key_result']['evidence']
    src = (PROJECTS / p['repo'] / ev['file']).read_text(encoding='utf-8')
    assert ev['quote'] in src, f"{p['id']}: quote {ev['quote']!r} not in {ev['file']}"
    corpus = repo_text(p)
    claims = [p['key_result']['text']] + list(p['validation'])
    missing = sorted(n for t in claims for n in numbers(t) if n not in corpus)
    assert not missing, f"{p['id']}: numbers not found in the repository text: {missing}"


def test_no_placeholders_or_private_data():
    text = '\n'.join(pg.read_text(encoding='utf-8') for pg in PAGES)
    for bad in ('P5_', 'TODO', 'lorem', 'XXX', '<to-complete>'):
        assert bad not in text, bad
    assert not re.search(r'\+?\d{2}[ .]?\d{2}[ .]\d{2}[ .]\d{2}[ .]\d{2}', text), 'phone-number-like pattern'
    public = SITE['profile']['email']
    stripped = re.sub(r'mailto:[^"]+', '', text).replace('&#x27;', '').replace(public, '')
    assert '@' not in stripped, 'email-like text other than the public contact address'
