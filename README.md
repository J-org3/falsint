![Falsint — Question Every Finding.](assets/banner.png)

# Falsint

![CLI v0.2.0](https://img.shields.io/badge/CLI-v0.2.0-e93439)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab)
[![MIT license](https://img.shields.io/badge/license-MIT-374151)](LICENSE)

**Which OSINT findings need a second look?**

Falsint reviews saved **Sherlock** and **Maigret** exports. It flags conflicting results, groups repeated URLs and links findings to fixes merged by each project. You can trace every observation back to its original record.

The review runs offline. Falsint reads local files and a bundled catalog of 50 documented corrections. It never contacts the sites in your exports and requires no API keys or third-party Python packages.

## Interactive console

Open a terminal in the folder containing `pyproject.toml` and run the following command.

```console
python -m falsint
```

On Windows you can also use `py -3 -m falsint`. With the portable archive use `python falsint.pyz`. Once installed, the command is simply `falsint`.

![Falsint interactive console showing the demo review queue](docs/console.png)

At the `falsint >` prompt, type `demo`, then `show F0001`. Both tools reported the same URL. Compare their correction dates with the capture date to see why one result needs a closer look.

Type `help` for available commands and `exit` to quit. The [console guide](docs/console.md) covers multi-file audits, keyboard controls and export options.

## Run a single command

If you downloaded the standalone Python archive, run `python falsint.pyz demo`. Replace `python -m falsint` with `python falsint.pyz` in the examples below.

For the source ZIP, run these commands from the extracted source directory. Use `python3` or `py -3` if needed.

```console
python -m falsint demo
python -m falsint demo --all
```

The demo uses seven synthetic observations and reserved `.example` URLs. You should see this summary.

```text
7 records    5 groups    2 repeated URL rows    Review queue  4
conflict 1    inconclusive 1    review 2    unlisted 1
```

For an installable command, use a virtual environment and install this local project with `python -m pip install .`. Building from source needs setuptools 68 or newer. If you have the wheel, install it offline with `python -m pip install --no-index falsint-0.2.0-py3-none-any.whl`. Then run `falsint demo`.

## Review a saved case

```console
python -m falsint audit examples/sherlock.csv examples/maigret.json --captured-on 2026-11-01
python -m falsint audit examples/maigret.csv --all -o review.csv
python -m falsint audit examples/sherlock.csv examples/maigret.json -o review.json
python -m falsint catalog --all
```

- **Capture date.** Supply the actual UTC date only if it applies to every file. For different capture dates, run separate reviews or omit the date for a joint comparison with unknown timing. Falsint never infers dates from file timestamps.
- **Traceability.** `S2:3` means input 2 in command order, record 3. CSV numbering starts after the header, JSON follows object order, and NDJSON uses physical line numbers. Keep the original files and their order for later review.
- **Output.** The default view shows groups needing review and all repeated URLs. Use `--all` for every group or `--json` for full JSON on stdout. `-o` writes the full review as JSON or one CSV row per observation. Existing files are protected.
- **Exit codes.** A completed audit returns 0. With `--fail-on-review`, a nonempty review queue returns 1. Invalid inputs and file errors return 2. A malformed record stops the audit before any report is created.

## Read the results

Each group has one state. When several conditions apply, the first applicable state wins. All original observations and relevant references remain available in the JSON.

| State | Meaning | In review queue |
| --- | --- | --- |
| `conflict` | Both positive and negative outcomes for the same URL | Yes |
| `inconclusive` | Missing URL, unclear outcome or inconsistent HTTP evidence | Yes |
| `review` | A positive result matches a correction merged after capture, on the same day or at an unknown interval | Yes |
| `history` | All matching corrections predate the supplied capture date. Check whether they were deployed | No |
| `unlisted` | A positive result has no matching correction in the loaded catalog | No |
| `not_claimed` | There is no positive observation to review | No |

**A catalog match is a reason to check the original evidence.** The merge date alone cannot establish when a defect began, which rules a local installation used, or whether any individual observation was wrong. An unlisted result has unknown accuracy. Falsint makes no identity or account-ownership judgments.

Repeated URL rows are counted separately from the review states. Two records referencing the same URL do not establish independent corroboration. Different URLs can also rely on the same source. Falsint cannot infer that relationship from URL text alone.

## Supported inputs

| Source | Format | Identification |
| --- | --- | --- |
| [Sherlock 0.16.2](https://github.com/sherlock-project/sherlock/blob/v0.16.2/sherlock_project/sherlock.py#L850-L890) | CSV | `response_time_s` column |
| [Maigret 0.6.7](https://github.com/soxoj/maigret/blob/v0.6.7/maigret/report.py#L808-L899) | CSV | `error_reason` column |
| Maigret | JSON | Object keyed by site name with a status object per entry |
| Maigret | NDJSON or JSONL | One object per line with `sitename` or `status.site_name` |

CSV files also need `name`, `url_user`, `exists` and `http_status`. Inputs must be UTF-8. A leading byte-order mark is supported. Exports can omit negative results, so an absent row tells you nothing about a particular account. The examples follow published formats and contain synthetic data.

Grouping normalizes scheme, host and default port while preserving path case, trailing slashes, query strings and fragments. Missing URLs stay separate. Use local files from the same investigation. Input files are read into memory.

## Historical catalog

The [seed catalog](falsint/data/advisories.csv) contains 50 selected, publicly documented corrections, 25 per project. It is a limited snapshot compiled on December 30, 2026. Each entry covers one tool and site label. A pull request addressing several sites may only be represented for one. Matching ignores case and surrounding whitespace. Renames, spelling variants and unlisted sites can be missed.

Falsint records the SHA-256 of the catalog in each JSON review. To review a different catalog, supply a local UTF-8 CSV using the same header and a short English note per entry. Check the linked pull requests and UTC merge dates before use.

```console
python -m falsint catalog --catalog falsint/data/advisories.csv --all
python -m falsint audit examples/maigret.json --catalog falsint/data/advisories.csv
```

A supplied catalog replaces the built-in snapshot for that run. No automatic updates or online checks occur.

## Privacy and testing

Falsint never visits a target URL. It omits usernames, target URLs, filenames and extracted profile metadata from successful audit output. Site labels, status values, source positions and public advisory links remain. Review these fields before sharing, especially if labels or custom notes contain sensitive text. Keep original exports private.

Run the test suite from the source directory with `python -m unittest discover -s tests`. The [GitHub Actions workflow](.github/workflows/tests.yml) runs the tests and the synthetic demo on Linux, Windows and macOS.

The tests cover each catalog entry with earlier, same-day, later and unknown capture dates. These synthetic tests check the software's behavior. They do not measure real-world accuracy.

See [LICENSE](LICENSE) for the MIT terms. Falsint is independent of the upstream projects.
