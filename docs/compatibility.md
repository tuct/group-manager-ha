# Compatibility

[All documentation](README.md)

Each night, Group Manager runs a check with the newest Home Assistant and with its beta. The check uses the real code of Home Assistant and of the integrations, with example data. It does not use real devices. A change in an integration thus shows here, before you update.

[![Nightly check](https://img.shields.io/github/actions/workflow/status/tuct/group-manager-ha/compat.yml?event=schedule&label=nightly%20check)](https://github.com/tuct/group-manager-ha/actions/workflows/compat.yml)

## Results

<!-- results -->
The [documentation site](https://tuct.github.io/group-manager-ha/docs/compatibility/) shows the results of the last night. [GitHub](https://github.com/tuct/group-manager-ha/actions/workflows/compat.yml) shows all runs.
<!-- /results -->

## If a check fails

- **Release** fails: a function of Group Manager possibly does not work now. Look for an update of Group Manager.
- **Beta** fails: the function works with your release. It possibly stops with the next version of Home Assistant.

If you find a problem that is not here, [open an issue](https://github.com/tuct/group-manager-ha/issues).
