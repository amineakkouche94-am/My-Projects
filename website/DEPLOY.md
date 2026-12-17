# Publishing and updating the website

The website is served by GitHub Pages from the `docs/` folder of this repository, at
**https://amineakkouche94-am.github.io/My-Projects/**. Hosting is free; no domain or paid plan is needed.

## 1. Turn it on (once)

1. On https://github.com/amineakkouche94-am/My-Projects: **Settings → Pages**.
2. *Build and deployment* → Source: **Deploy from a branch**; Branch: **main**, folder: **/docs** → **Save**.
3. Wait one or two minutes (Actions tab: *pages build and deployment*), then open
   https://amineakkouche94-am.github.io/My-Projects/.
4. On the repository main page, click the ⚙ next to **About** → Website: paste the site address and tick
   *Use your GitHub Pages website*. The link then shows at the top right of the repository.

## 2. Change the text, then republish

```bash
git clone https://github.com/amineakkouche94-am/My-Projects.git
```

```bash
cd My-Projects/website
```

Edit `data/site.yaml` (all the text is there), then:

```bash
pip install pyyaml pytest
```

```bash
python3 build.py && python3 -m pytest -q tests
```

```bash
git add -A .. && git commit -m "Update website" && git push
```

GitHub Pages republishes a minute or two after the push. To preview before pushing, run
`python3 -m http.server 8765 -d ../docs` and open http://localhost:8765/.

Common edits in `data/site.yaml`:

- **LinkedIn:** set `profile.linkedin: https://www.linkedin.com/in/<your-handle>/`. A LinkedIn link then appears in
  the footer and the contact section.
- **Updated report:** rebuild the report in the project folder, then run `build.py` again.

## 3. Get people to see it

- **GitHub profile:** *Edit profile* → Website: the site address. *Customize your pins* → pin `My-Projects`.
- **LinkedIn:** Contact info → Website (type *Portfolio*); *Featured* → add the site and the two or three strongest
  project pages, for example `https://amineakkouche94-am.github.io/My-Projects/projects/fpga-fir-uart.html`.
- **CV:** the site address and the repository address in the header.
- **Applications:** in each email or form, link the one or two project pages closest to the position.
- **Search engines:** Google indexes GitHub Pages sites after a few days to weeks. Adding the site in Google Search
  Console (free, *URL prefix* property, HTML-tag verification) speeds this up.

## 4. If something goes wrong

- **404 at the site address:** check Settings → Pages (branch `main`, folder `/docs`) and that `docs/index.html` exists.
- **Old content after a push:** wait two minutes, then reload without the cache (Ctrl+F5).
