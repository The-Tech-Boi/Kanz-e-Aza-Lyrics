# Integrating the Catalog

A runbook for any app, website or agent that reads the Kanz e Aza Catalog. It works the same whatever language or tool you use.

There are two ways to use the Catalog:

- **Snapshot**: copy the whole Catalog once. This suits research, a one-off export or a build step.
- **Follow**: take a snapshot, then apply each published update. This suits anything that shows lyrics to people over time. Withdrawals reach you only by following, so choose follow when you show lyrics to the public.

[`examples/follow_catalog.py`](examples/follow_catalog.py) does both in one short file, using only the Python standard library. Read it alongside steps 1 and 2.

## Sources

| What | URL | From a browser |
| --- | --- | --- |
| Snapshot of `main` | `https://codeload.github.com/The-Tech-Boi/Kanz-e-Aza-Lyrics/tar.gz/refs/heads/main` | No (no CORS header). Fetch it on a server or at build time. |
| Manifest | `https://raw.githubusercontent.com/The-Tech-Boi/Kanz-e-Aza-Lyrics/main/manifest.json` | Yes |
| One update | `https://raw.githubusercontent.com/The-Tech-Boi/Kanz-e-Aza-Lyrics/main/updates/<assetName>` | Yes |

Read everything from these addresses. They need no token and have no per-user quota. The GitHub REST API allows 60 requests an hour without a token, and release assets can't be read from a browser, so neither suits an app. Raw files are cached for up to 5 minutes, so a fresh publish can take that long to appear.

## 1. Take a snapshot

1. Download the snapshot tarball. Every path in it sits under one top folder; strip that folder.
2. Parse every `lyrics/<xx>/<remoteId>.json`. Store each record whole, keyed by its `remoteId`.
3. From the **same tarball**, read `manifest.json`. Record two values: `lastUpdate`, the `id` of the last entry in `updates` (none if the list is empty), and `catalogTree`.

**Done when** the number of records you stored equals the number of lyric files in the tarball, every `remoteId` matches its file name, and `lastUpdate` and `catalogTree` come from the tarball's own manifest. A manifest fetched separately may be from another commit.

## 2. Follow updates

Run this on a schedule. Hourly is plenty; raw files are cached for 5 minutes, so polling more often gains nothing. Send `If-None-Match` with the manifest's last `ETag`. A `304 Not Modified` reply means nothing is new.

1. Fetch the manifest. Its `updates` list is in publish order, oldest first.
2. If your `lastUpdate` is no longer in the list, take a new snapshot (step 1) and stop. The oldest updates are pruned from the manifest, so a copy that hasn't followed for a long time can fall out of the window.
3. Pending updates are the entries after `lastUpdate`, or all entries if you have none.
4. If nothing is pending but `catalogTree` differs from yours, take a new snapshot and stop. A change merged as `base-only` (see README) changes the lyric files without publishing an update.
5. For each pending update, in order:
   1. Download `updates/<assetName>` as raw bytes.
   2. Check that the SHA-256 of **those exact bytes** equals the entry's `sha256`. Hash before parsing or re-encoding, so that newline or encoding changes can't break the match.
   3. Parse the JSON and check that `contractVersion` is `"1.0.0"`.
   4. Replace each record in `items` whole, by `remoteId`; add it if it is new. Each item is the lyric's complete current record, and an optional field that is missing has been removed.
   5. Delete every id in `removed` (when present), together with anything you derived from it: search indexes, caches, copies you shared.
   6. Set `lastUpdate` to this entry's `id`. Save your state now, so a run that stops halfway resumes at the next update.
6. When every pending update has applied, set `catalogTree` to the manifest's value.

**If a hash doesn't match, or `contractVersion` is one you don't know, stop at that update.** Keep what has already applied and try again on the next run. Never skip an update: later updates assume the earlier ones applied. A new `contractVersion` means the shape changed; read the README before you take it.

**Done when** `lastUpdate` is the manifest's last entry and `catalogTree` matches the manifest's.

Take a fresh snapshot about once a week even when nothing looks wrong. A `base-only` change that lands in the same window as an ordinary update moves `catalogTree` with nothing else to show for it, and step 4 can't tell the two apart.

Limits that help with sizing: an update file holds at most 500 lyrics and removals and at most 2,000,000 bytes, and one publish run can write several of them.

## 3. Show a lyric

The README's [A lyric file](README.md#a-lyric-file) section is the field reference, and `scripts/catalog.js` holds the exact rules. These points matter most when you display a lyric:

- `body` is lines separated by `\n`. A line that is exactly `<<DIVIDER>>` ends a stanza, and `<<MINI>>` is a short break inside a stanza. Render them as space; never show the markers.
- `language` is `Roman Urdu` or `Urdu`. Set Urdu text right-to-left, in a Nastaleeq or Naskh font.
- `styling` is optional presentation (a Quill delta, line *n* matching line *n* of `body`). You can ignore it; `body` alone is the lyric.
- `author` is the poet. Show it as the poet's credit.
- Expect new values: `categories` can gain new names, and `subcategory` can hold names outside `taxonomy.json`. Show unknown ones as they are. To order a browse list, use `taxonomy.json`.
- `remoteId` is permanent. Use it as your key and in your links. Titles and file contents change.

## 4. Credit, withdrawals and corrections

- **Credit**: wherever you show a lyric, name its poet (`author`, when present) and credit "Kanz e Aza" with a link to `https://kanz-e-aza.com`. The README's [Licence](README.md#licence) section says which lyrics CC BY 4.0 covers. For the rest, the rights stay with their poets and rights holders.
- **Withdrawals**: an id in `removed` was withdrawn from the Catalog. Remove it from everything you serve on your next run.
- **Corrections**: send readers to **Suggest an edit** on [kanz-e-aza.com](https://kanz-e-aza.com) or in the app. An approved edit comes back to you as an update. Pull requests that change `lyrics/` are not merged.
- **Questions**, or use beyond the licence: hello@kanz-e-aza.com.
