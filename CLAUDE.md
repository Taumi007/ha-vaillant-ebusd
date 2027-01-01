# Notes for contributors and agents

- Custom Home Assistant integration, domain `vaillant_ebusd`.
- `catalog.py` is the single table of ebusd messages worth an entity; add new
  values there and their names to `strings.json`, `translations/en.json` and
  `translations/de.json` (a test compares them). `catalog.py`, `protocol.py`
  and `energy.py` are pure Python.
- `hub.py` subscribes to `<prefix>/#`, requests at most one message per second
  (`/get`) and writes with `/set`. A write succeeds only when ebusd echoes the
  new value.
- A value is outdated after three missed polls (`hub.fresh`): `hub.value` is
  None then and the entity unavailable. Use them instead of `hub.values`.
- Entities are created when a value was seen for the first time; the keys are
  stored, so they exist after a restart.
- Maximum and minimum flow temperature stay read only (floor heating).
- The thermostat's presets and attributes are an interface for ClimateMesh,
  equal to those of ha-ecl-modbus. No dependency in either direction.
- Panel: `frontend/`, plain ES modules, no build step, Home Assistant theme
  variables only, look of ClimateMesh. Check with
  `node --input-type=module --check < file.js`; screenshots: `tests/ui/`.
- Checks: `pip install -r requirements_test.txt ruff`, `ruff check .`,
  `ruff format --check .`, `pytest`.
- Release: raise the version in `manifest.json`, add a section to
  `CHANGELOG.md`, push to `main`; it is released once `validate.yml` passed. Versions with `-beta.N` become pre-releases.
- Code and comments in English, changelog in German.
