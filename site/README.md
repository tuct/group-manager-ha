# The documentation site

The site is [tuct.github.io/group-manager-ha](https://tuct.github.io/group-manager-ha/). [Starlight](https://starlight.astro.build/) builds it from the markdown in this repository. The README is the home page. The files in `docs/` are the other pages. Change the pages there, not here.

- `config.json` contains the title, the description, the logo, the picture for shared links and the menu.
- `prepare.py` copies the pages and their images into the Starlight project. It changes their links to the addresses of the site.
- `prepare.py` also writes the results of the nightly check into the page **Compatibility**. The workflow gets them from the last run of `compat.yml`.
- `astro.config.mjs` and `src/styles/custom.css` contain the settings and the colors.
- `.github/workflows/pages.yml` builds the site for each pull request that changes the documentation. It publishes the site from `main`, and again after each nightly check.

## Add a page

1. Write the page in `docs/`.
2. Add it to the menu in `config.json`.
3. Add it to the table in `docs/README.md`.

## Look at the site on your computer

You need Python 3 and Node 22.

```sh
python site/prepare.py
cd site && npm ci && npm run dev
```
