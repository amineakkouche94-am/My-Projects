# Website

Source of **https://amineakkouche94-am.github.io/My-Projects/**: one home page, one page per project, the
engineering reports (PDF) and the figures. The built site is in [`../docs`](../docs), which GitHub Pages serves.

Plain HTML and CSS, built by `build.py` from `data/site.yaml`. No framework, no JavaScript, no tracking, no external requests:
fonts (IBM Plex, OFL) and images are served from the site itself.

- `data/site.yaml`: all the text of the site.
- `build.py`: writes the site into `../docs` and copies each project's figures and report PDF from the project
  folders next to this one.
- `src/`: stylesheet, circuit-board background, favicon, fonts.
- `tests/test_site.py`: links, image alt text, heading order, one page and one report per project, every number in
  a key result found in its project folder, no placeholders.
- `tests/browser_check.cjs`: Chromium at 375, 768 and 1280 px: console errors, failed requests, broken images,
  horizontal overflow, visible keyboard focus. Screenshots in `results/screenshots/`.

## Update the site

```bash
pip install pyyaml pytest
```

```bash
python3 build.py && python3 -m pytest -q tests
```

Then commit and push (including `../docs`). Publishing and sharing: [`DEPLOY.md`](DEPLOY.md).

## Licence

Code: MIT (see `LICENSE`). Text, figures and reports: © Mohamed Amine Akkouche. IBM Plex fonts: SIL Open Font
Licence 1.1 (`src/fonts/OFL-IBM-Plex.txt`).
