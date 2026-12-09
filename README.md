# fusion2solidcraft

A Fusion add-in that exports a design as a `fusion-bundle/1` file, and a Python converter that rebuilds it in SolidCraft.

## Layout

- `addin/FusionBundleExport/` - the Fusion add-in (runs in Fusion's Python).
- `converter/fusion2solidcraft/` - the converter. It uses only the Python standard library.
- `tests/` - the test suite.
- `docs/specs/` - the bundle design. `docs/research/` - the options study.
- `tasks/` - the task plan and lessons.

## Tests

Run from the repository root. No install is needed; `pyproject.toml` sets the import paths.

```powershell
python -m pip install pytest
python -m pytest
```

Tests marked `fusion` need Fusion and run only when `F2S_FUSION=1`. Tests marked `solidcraft` need `solidcraft-cli` on the PATH.

## License

MIT.
