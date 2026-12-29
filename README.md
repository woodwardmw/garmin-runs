# garmin-runs

Pulls runs off a Garmin watch over USB and builds a local dashboard: pace and
heart-rate trends, mile splits compared run to run, route maps colored by pace
or heart rate, and per-run charts.

The code lives here. Activity files are kept in a separate private repo,
cloned into `data/` (git-ignored here), so this repo holds no personal data.

## After a run

Plug in the watch (it mounts at `/run/media/$USER/GARMIN`), then:

```
make sync
```

This imports new activities, commits and pushes their .FIT files to the data
repo, rebuilds `dashboard.html` and opens it. The watch only keeps about a
month of activities, so sync every few weeks at least.

## Setting up on a new machine

```
git clone https://github.com/woodwardmw/garmin-runs.git && cd garmin-runs
make setup data rebuild dashboard
```

`make data` clones the private data repo (override with
`make data DATA_REPO=<url>`), and `make rebuild` recreates `data/runs.db` from
its .FIT files.

## Importing history from Garmin or Strava

Request your data from Garmin (Account → Data Management → Export Your Data)
or Strava (Settings → My Account → Download or Delete Your Account), then
import the zip as-is:

```
make import FROM=~/Downloads/<export>.zip
make save dashboard
```

Nested zips (Garmin) and `.fit.gz` files (Strava) are handled. Non-activity
files are skipped, and so are Strava activities stored only as GPX/TCX.
Activities already imported are skipped, so re-importing is safe.

## Layout

- `import_fit.py`: reads .FIT files from the watch, folders or zips; copies
  new ones to `data/fit/` and loads them into `data/runs.db` (SQLite tables
  `activities` and `records`).
- `build_dashboard.py`: writes `dashboard.html` from `dashboard_template.html`
  with the running activities embedded.
- `data/`: the private data repo (`fit/` is committed; `runs.db` is rebuilt).

## License

MIT. See [LICENSE](LICENSE). This covers the code only, not the activity data in the private data repo.
