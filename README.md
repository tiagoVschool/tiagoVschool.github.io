# Tiago Vieira

The personal resume site of Tiago Vieira, a computer science student at Northeastern
University: projects, experience, skills and contact links on one page. It lives at
<https://tiagovschool.github.io/>.

It is plain HTML, CSS and JavaScript with no build step. `index.html` holds all the
content, and the page works with JavaScript turned off.

## Run it locally

From this folder:

```
python -m http.server
```

Then open <http://localhost:8000>. Opening `index.html` straight from disk won't run the
scripts, so use the server.

## Run the tests

The tests drive Chromium with pytest and Playwright (both need to be installed, plus
Playwright's Chromium):

```
python -m pytest tests -q
```

## Routine edits

**Add a project.** In `index.html`, copy an `<article class="project">` block inside
`.project-row` and edit the copy. Give it its own slug in five places: `data-project`, the
folder button's `aria-controls`, the detail's `id`, the close button's `aria-label` and the
h3's `id`. The comment above the first project lists them. A project with no public code simply has no GitHub link. Then add the slug to the list in
`tests/test_content.py` (`test_projects_order_and_links`).

**Add a timeline entry.** Copy an `<li class="timeline__item">` in `ol.timeline`. Newest goes
first. Jobs use `timeline__item timeline__item--compact`; the education card is full-size. The
line adjusts itself for 2 to 8 entries.

**Recognition.** The "High school recognition." section (`section#recognition`) is a school
line plus the awards list; edit both in `index.html`.

**Swap the photo.** Put the new photo at `assets/tiago.jpg`, run
`python scripts/make_assets.py` to write `assets/tiago.webp`, then set `width` and `height`
on both photo `<img>` tags in `index.html` to the new `tiago.webp` size. The original
`tiago.jpg` is never loaded by the page.

**Change the link-preview card.** Replace `scripts/og-source.jpg` (any size; it is cropped
to the centre) and run `python scripts/make_assets.py` to write the 1200×630
`assets/og.jpg`.

**Change the footer art.** The footer's animated ASCII skyline is built from
`scripts/boston-clean.jpg`. To change it, supply a retouched version of the same picture
at exactly 2000×1125 (the converter throws on any other size, and the name position and
the tests' sample points are traced to this illustration), then run
`python scripts/make_ascii.py` to rewrite the grids and fallback stills in `assets/ascii/`.
The output also depends on the monospace font Chromium picks for
`ui-monospace, "Cascadia Mono", Consolas, monospace`, so regenerate on a machine with
the same font.

**Swap the resume PDF.** Replace `assets/Tiago_Vieira_Resume.pdf`, keeping the same file
name. Both download links point to it.

**Fill in the X handle.** In the footer's `ul.social`, set the X link's `href` to the
profile, then remove `hidden` and `data-todo` from its `<li>`. Then update the X line in
`tests/test_content.py::test_social_links` to match.
