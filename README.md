# trip-map

Geotagged photos -> static gallery + interactive map, hosted on GitHub Pages.

## Workflow

```bash
uv sync                                   # first time: creates .venv, installs deps
# copy your photos into ./photos (subfolders are fine)
uv run build.py --title "Portugal 2026"   # writes docs/img/* and docs/photos.json
uv run python -m http.server -d docs 8000 # preview at http://localhost:8000
git add docs && git commit -m "Update photos" && git push
```

In the GitHub repo: Settings -> Pages -> Deploy from a branch -> `main` / `/docs`.

## VS Code

Open the folder, run **Python: Select Interpreter**, pick `.venv`. Install the
"Live Server" extension if you prefer that to `http.server`.

## Notes

- Only `docs/` is published. `photos/` (your originals) is git-ignored.
- Re-running is incremental: existing resized images are reused. Use `--force` to rebuild them.
- Photos without GPS still appear in the gallery, just not on the map.
- Resized images drop EXIF, so GPS coordinates are not embedded in files you publish.
  The coordinates are in `photos.json`, which is public. Don't publish a home address.
- GitHub Pages sites are public (unless you're on a paid plan with private Pages).
