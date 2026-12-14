# MIDNIGHT verification

## Galactic timeline

The timeline tests cover all four responsive assets, the active dates, the open-day pulse and the shared contribution counts. Run the [offline checks](GUIDE.md#local-commands) from the repository root. The public comparison page has been retired. Only an Actions run marked `schedule` verifies the primary automatic refresh. Vercel backup checks have separate execution records.

## Earlier half-hour refresh and Galaxy preview checks

The [manual run](https://github.com/md-suleiman/md-suleiman/actions/runs/49370491623) after the schedule change succeeded and returned an unchanged snapshot. Check [scheduled runs](https://github.com/md-suleiman/md-suleiman/actions/workflows/snapshot.yml?query=event%3Aschedule) separately. A dispatch does not demonstrate that GitHub has started an automatic run.

The offline suite now includes 12 collector tests, 7 service tests and 4 Galaxy tests. These cover the half-hour cadence, unchanged successful checks, stale snapshots, storage errors, date rollover, all 365 positions and whether the marker for the open UTC date is present.

The draft Galaxy section passed through GitHub’s Markdown API. Its image proxy returned the exact Vercel SVG bytes in both themes and sizes. The animations played in Chromium and Firefox. The draft was inspected in a browser-local copy of the profile layout. At that stage, the public README still showed the arcade.

## Live service verification

The [production profile](https://github.com/md-suleiman) was checked in Chromium at 1280 and 390 pixels in both themes. All eight responsive SVGs matched the original renderer byte for byte for the same input. GitHub’s image proxy served the expected graphics, Pac-Man moved in each configuration and the profile fit without horizontal overflow.

The [first read-only collection](https://github.com/md-suleiman/md-suleiman/actions/runs/49359512076) succeeded. All 365 daily counts, including the open UTC date, matched GitHub’s public calendar. The service rejected an unauthenticated upload. After these checks the legacy commit workflow was disabled. The independent Vercel backup schedule also completed a scheduled check.

Twelve collector tests and four service tests cover the date boundaries, retry behavior, shared snapshot activation, last successful render, workflow identity, backup collection and write budget. [Maintenance guide](GUIDE.md)

## Original local checks before migration

Verified locally on 11 December 2026, India time. The delivered snapshot covers **10 December 2025 through 9 December 2026**, the latest 365 complete UTC dates at collection. GitHub supplied **214 contributions**, **202 indexed public commits**, a **0-day current streak** and a **5-day longest streak**. Public repository metadata changed during the build. A successful second fetch picked up the new inventory of **14 public repositories** and regenerated the affected language and activity cards.

| Check | Result |
| --- | --- |
| Desktop and phone layouts | Chromium rendered 1280 px and 390 px in both themes, 320 px in light, and 768 px in dark. Every image decoded. Four contact links stayed on one row. The profile had no horizontal overflow. |
| Hero | Both desktop and phone variants completed the 23.682-second loop. The browser exposed all 23, 38 and 29 character widths during typing and deletion. Each full phrase held for over 2.6 seconds. The longest phrase fit the compact hero. |
| Logos and alignment | Visually inspected the dark desktop and light phone compositions. The 24 locally embedded marks have unique gradient IDs and readable labels. Phones use a four-column dock and stacked stats cards. |
| Contact links | All four rendered destinations matched the supplied URLs exactly. The portfolio responded and Instagram returned a page. LinkedIn rejected anonymous inspection. The email link was checked without sending mail. |
| Numbers and language shares | The collector retrieved real public repository lists, language bytes, author search counts and 365 exact calendar values. An offline rebuild produced zero changed files. |
| Calendar animation | The board contains 365 dated cells totalling 214 contributions. All three sprites changed position, Pac-Man’s mouth changed shape, and the route returned to its starting cell. The delivered snapshot’s chase lasts 33.6 seconds. |
| Theme and fallbacks | Dark and light calendar/footer selection passed. The compact calendar retained both halves of the year. Reduced motion selected the static hero layer. Removing the hero’s picture sources loaded the PNG fallback. A deliberately missing contact image retained its accessible link name. |
| Easter egg and footer | Keyboard activation opened and closed the native disclosure. Its sprite and both reveal lines appeared. The signature was centered and `EOF_` was the final visible content. The divider uses a filled gradient rectangle so its thin line has a paintable area. |
| GitHub Markdown | Submitted the final README to GitHub’s Markdown rendering API. It retained all three section headings, responsive picture sources, the four contact targets and native details/summary. Firefox rendered the returned markup locally at 1120 px dark and 375 px light. Pac-Man moved between image captures in both. |
| Workflow | Checksum-verified actionlint v1.7.12 passed. The only external action resolves to GitHub’s verified checkout v6.0.3 commit. The workflow runs on schedule or manual dispatch, stages generated paths, skips an empty diff and performs a normal push. |
| Failure and repeatability | Eight standard-library regression tests passed, including missing dates, failed searches, streak boundaries, closed routes, partial-write rollback, rate limits and unchanged-file timestamps. A later live request reached the anonymous GitHub rate limit. The previously generated snapshot and graphics passed integrity checks afterward. |
| Source integrity | Python 3.12 and 3.14 checked the bundle. All 43 SVGs parsed successfully. Embedded vector references resolved, every README image target existed, and all ten Python source files passed lint. |
