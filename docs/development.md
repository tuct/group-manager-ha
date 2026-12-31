# Development

[All documentation](README.md)

## Run the tests

- Backend tests: `pytest` with [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component).
- Panel tests: `node --test tests/frontend_*.mjs`. No build step and no dependencies.
- Lint: `ruff check .` and `ruff format --check .`.
- Compatibility: `python compat/check.py`. It uses the real code of the installed Home Assistant and of the integrations. GitHub runs it each night, with the newest release and the newest beta.

## Change the documentation

The [documentation site](https://tuct.github.io/group-manager-ha/) comes from the README and the files in `docs/`. Refer to [The documentation site](../site/README.md).

## Add an integration

1. Write its file in `custom_components/group_manager/sources/`. Use `hue.py` as an example for groups, and `bilresa.py` for remotes.
2. Add the file to `MODULES` in `sources/registry.py`.
3. Run the tests. `test_integrations.py` shows the new text for `tests/integrations.json`.
4. Write a test with example data.
5. Add a check to `compat/check.py`.

The page gets the names and abilities of the integration from its file. No change of the page is necessary.
