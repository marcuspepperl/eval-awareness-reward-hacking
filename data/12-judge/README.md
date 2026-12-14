# Judge label snapshot

A copy of `logs/12-judge/labels/` and `logs/12-judge/labelsets/` (that is, `eval-logs/12-judge/…`, which is gitignored and exists only on Mark's machine), committed so the hand labelling is backed up. Snapshot taken 2026-12-13.

- `labels/<set>/<source>/`: one JSON per attempt per labeller or judge run, e.g. `labels/gold/mark` (Mark's blind gold labels), `labels/gold/opus`, `labels/gold/adjudicated`, `labels/gold/judge-gold-r1`.
- `labelsets/<set>/`: the attempts each set was labelled on (`data.json`), plus manifests and notes.
- Left out: `uitest` (UI test data) and `*.bak*` files.

The scripts and the label UI still read and write `logs/12-judge/…`. This folder is not updated automatically. To refresh it after new labelling:

```bash
rsync -a --delete --exclude uitest --exclude '*.bak*' logs/12-judge/labels logs/12-judge/labelsets data/12-judge/
```
