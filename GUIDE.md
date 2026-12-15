# Maintaining MIDNIGHT

Run `python -B scripts/preview.py` from the repository root to create a local preview in `preview/index.html`. Open the file in a browser and use its theme picker or resize the window. The generated files stay local. The root [README](README.md) is the GitHub profile.

## Live profile

[Suleiman’s profile](https://github.com/md-suleiman) loads all twelve image variants from [MIDNIGHT on Netlify](https://midnight-md-suleiman.netlify.app/profile.json). The README and static art stay on GitHub. The [status feed](https://midnight-md-suleiman.netlify.app/status.json) distinguishes collection time from the last data change and calendar change. Its eight most recent successful checks include next-run times. Use the function logs to corroborate automatic execution.

The published production function `refresh` runs at minutes 07, 22, 37 and 52 UTC. For a manual retry use **Functions → refresh → Run now** in the [MIDNIGHT project](https://app.netlify.com/projects/midnight-md-suleiman). No public URL triggers a collection. GitHub and Vercel jobs are reserved for rollback. There are no routine commits or builds.

## Collection and storage

The collector uses signed-out public data. An optional read-only `MIDNIGHT_GITHUB_TOKEN` in Netlify's production function environment can provide additional REST capacity. Never place credentials in source or deploy artifacts. Language bytes are reused for unchanged repositories for up to four hours. The original Python renderers run inside the scheduled function using the packaged Pyodide runtime. The image function serves pre-rendered files without loading Python.

A conditional lease in site-scoped, strongly consistent Netlify Blobs prevents overlapping collections. The manifest advances only after a changed archive passes a read-back integrity check. Three slots allow staging without overwriting either retained set. Failed refreshes keep the last good revision. Storage read failures can fall back to the preceding set, in-memory data or the bundled emergency copy. Changed sets switch on a UTC minute boundary. Responses include a shared `X-Midnight-Snapshot` identifier and individual ETags. Netlify caches to the boundary. Downstream caches receive a 60-second shared lifetime. GitHub indexing and Camo can still delay visible changes.

## Data definitions

| Display | Source and scope |
| --- | --- |
| Stars earned | Sum of current stargazer counts across all public repositories owned by the account. |
| Public repositories | All public repositories owned by the account, including forks. Paginated in batches of 100. |
| Public commits | GitHub commit-search total for the account as author in public repositories, filtered by author date. The window uses the public calendar’s actual first and last reported dates. GitHub searches indexed default branches. |
| Pull requests and issues | All-time public GitHub search counts for authored PRs and authored issues, counted separately. |
| Most-used languages | Sum of GitHub Linguist bytes per language across owned, public, non-fork repositories. The profile repository is excluded so its generated artwork does not influence the chart. Percentages use the byte totals before rounding. With more than six languages, the five largest appear individually and the rest are combined as “Other”. |
| Total contributions | Sum of GitHub’s daily contribution counts over the same public dates. The calendar can include activity types beyond commits and anonymized activity that GitHub makes visible. |
| Current streak | Consecutive active dates through today UTC. If today has a reported zero, yesterday’s run is retained until UTC midnight. A completed day with zero contributions breaks the run. |
| Longest streak | Largest uninterrupted sequence of nonzero dates **within the displayed window**. A run crossing the start boundary is counted from the first displayed date. |

The date range on the streak and timeline cards applies to commits and contributions. Repository inventory, stars, languages and all-time search totals reflect the time of collection. Counts can differ from third-party widgets with other scopes. The [public snapshot](https://midnight-md-suleiman.netlify.app/profile.json) includes the language bytes and daily counts, ordered from `from` through `through`.

Scheduled and manual runs use the same signed-out GitHub profile calendar, including its leading Sunday and open day when available. Each tooltip is matched by its cell ID. Accepted windows span 365–372 contiguous dates, with the displayed public total checked against the sum. GitHub API credentials apply only to repository and search data. If GitHub omits today near midnight, retain the last reported date without inventing a day. The snapshot records the refresh date in `as_of_date` so offline rendering preserves the same interpretation. Missing completed dates, unexpected tooltip text, incomplete search results and API errors abort the refresh. Transient failures receive bounded retries. A longer rate-limit reset leaves the last successful snapshot in place. [REST search](https://docs.github.com/en/rest/search/search) · [GraphQL contribution calendar](https://docs.github.com/en/graphql/reference/users#contributioncalendar)

## Galactic timeline

Read the months clockwise from the centre. Each bright star on the spiral is one active calendar date. Size scales logarithmically and the core brightens with activity. The faint track contains the inactive dates. The pulse appears only if the snapshot includes the open day. The oldest partial month can repeat the current month, so only the later occurrence gets a label. Both portions count toward GitHub’s public date range.

The service renders [the desktop image](https://midnight-md-suleiman.netlify.app/galaxy/timeline-dark.svg) and its other theme and size variants when the shared snapshot changes. No separate storage writes or timers are needed. The background uses the original textures in `artwork/galaxy/`. Its dust and tiny points are decorative.

For emergency restoration, copy only section 03 of `README.md` from commit `60a4fb0` into a new commit. The original `scripts/arcade.py`, checked-in graphics and `/pacman/calendar-*.svg` endpoints remain available. The previous comparison page is retired.

## Hidden contribution arcade

Expand `hidden.exe` on GitHub to see the original animated contribution calendar. The four `/pacman/calendar-*.svg` variants are rendered from the same public data as the statistics and Galactic Timeline. The compact board folds the year into two strips.

The standalone playable version is preserved in `public/arcade/` with its tests in `scripts/test_arcade.mjs`. Its previous launch link is in the disclosure in commit `71f489d`. Restoring the game requires serving those files alongside `/profile.json`, then updating the disclosure and its checks.

## Deployment and recovery

Use Node 24 and Python 3.12 or later. Run `npm ci --ignore-scripts`, `python3 -B netlify/seed.py` and `npm test`. Supply a recent validated public snapshot as the seed script's optional argument before production deployment. The default seed is the offline fixture. Only `netlify/static` is published as static content. Confirm the CLI is linked to the existing `midnight-md-suleiman` Netlify site and the free team has credit headroom. Deploy from this root with `netlify deploy --no-build --dir netlify/static --functions netlify/functions --prod` following verification. Do not create another project. Allow for 2,976 checks in a 31-day month plus visitor traffic and any manual runs. Check [current credit rates](https://docs.netlify.com/manage/billing/billing-for-credit-based-plans/how-credits-work/) before deploying.

For rollback, resume only the original `midnight-md-suleiman` Vercel project. Keep its private Blob, credentials and deployment intact. Re-enable its `profile-backup` schedule and the profile repository's `snapshot.yml` workflow. Run that workflow and verify the original host first. Restore the image host from commit `82b2de9` in a new commit, including the preview host, then verify GitHub Camo. Pause the replacement schedule once the original service is healthy. Never reset history.

## Local commands

Run from the repository root with Python 3.12 or later. On systems using `python3`, substitute that executable.

```sh
python -B scripts/refresh.py           # Fetch new GitHub data and regenerate data artwork
python -B scripts/refresh.py --offline # Rebuild from data/profile.json
python -B scripts/hero.py              # Rebuild both animated hero sizes
python -B scripts/identity.py          # Rebuild the dock, links, invader and signature
python -B scripts/preview.py           # Sync the offline preview after a README edit
python -B scripts/test_refresh.py      # Exercise calendar, route and failure cases
python -m pip install -r requirements.txt  # In a virtual environment for service tests
python -B scripts/test_service.py      # Check identity, caching, failover and write limits
python -B scripts/test_galaxy.py       # Check the original Galaxy renderer
python -B scripts/test_timeline.py     # Verify the timeline against the bundled year
python -B scripts/check.py             # Verify assets, links, snapshot and preview
node scripts/test_arcade.mjs           # Test the game against the bundled snapshot
```

Edit the timing and scene in `scripts/hero.py`. If the design changes, refresh `assets/hero/terminal-still.png` with a native-size 960 × 384 browser capture of the desktop SVG during the first phrase’s hold. The PNG is the hero fallback for clients without responsive picture support.

For a failed collection, check the refresh logs and status feed before retrying. Compare image revision headers directly and through GitHub’s proxy.

## Stack evidence

The dock uses 24 selected technologies. C, C++, Node.js and Express appear explicitly in the supplied stack and the public portfolio’s skill list. The portfolio also identifies Git, GitHub and Vercel. The public repository inventory included both portfolio implementations and the Folioforge source. [Portfolio](https://mdsuleiman.vercel.app/) · [Folioforge](https://github.com/md-suleiman/Folioforge) · [Portfolio_Suleiman](https://github.com/md-suleiman/Portfolio_Suleiman)

| Repository evidence | Selection |
| --- | --- |
| [Roadscan manifest](https://github.com/md-suleiman/Roadscan/blob/main/package.json) and [map component](https://github.com/md-suleiman/Roadscan/blob/main/src/components/Map.jsx) | React, Vite, Firebase and Leaflet. |
| [Nestly requirements](https://github.com/md-suleiman/nestly/blob/main/requirements.txt) and [Stockly database](https://github.com/md-suleiman/Stockly/blob/main/database.py) | Python, Flask, PostgreSQL and SQLite. |
| [React portfolio app](https://github.com/md-suleiman/react-portfolio/blob/main/src/App.jsx) and [manifest](https://github.com/md-suleiman/react-portfolio/blob/main/package.json) | JavaScript and the frontend toolchain. Portfolio markup and styles also confirm HTML and CSS. |
| [GeoSentinel-V2 API](https://github.com/md-suleiman/GeoSentinel-V2/blob/main/backend/main.py) and [LiquiSense requirements](https://github.com/md-suleiman/LiquiSense/blob/main/backend/requirements.txt) | FastAPI. |
| [Stocklyy build](https://github.com/md-suleiman/Stocklyy/blob/main/pom.xml) | Java and SQL-backed storage. |

## Artwork and dependencies

The hero, horizon, social button artwork, game sprites, cards and signature are custom SVGs. The SQL tile uses a custom database cylinder. Logos identify their respective technologies and services. The dock embeds local vector paths. Monochrome marks use a light foreground on dark tiles. Upstream originals are kept in `assets/technologies/originals/`.

- **Devicon** supplies 20 technology marks at revision `54cfe13ac10eaa1ef817a343ab0a9437eb3c2e08`. [Upstream source](https://github.com/devicons/devicon/tree/54cfe13ac10eaa1ef817a343ab0a9437eb3c2e08) · [MIT license](licenses/Devicon.txt)
- **Leaflet** supplies its coloured leaf favicon at revision `d2ca577a1fa011f80f552416a9a1cd4ae514f3a7`. [Original vector](https://github.com/Leaflet/Leaflet/blob/d2ca577a1fa011f80f552416a9a1cd4ae514f3a7/docs/docs/images/favicon.svg) · [License](licenses/Leaflet.txt)
- **Simple Icons** supplies the Render and Netlify glyphs at revision `3fd92a7d0656c3d780bccdf7b5a3e9b9991dd6e5`. [Render vector](https://github.com/simple-icons/simple-icons/blob/3fd92a7d0656c3d780bccdf7b5a3e9b9991dd6e5/icons/render.svg) · [Netlify vector](https://github.com/simple-icons/simple-icons/blob/3fd92a7d0656c3d780bccdf7b5a3e9b9991dd6e5/icons/netlify.svg) · [CC0 notice](licenses/Simple-Icons.txt)
- **actions/checkout** is the only external workflow action. The workflow pins the verified commit for v6.0.3. Review the release, commit and action definition when upgrading. [Pinned action](https://github.com/actions/checkout/blob/df4cb1c069e1874edd31b4311f1884172cec0e10/action.yml) · [Release](https://github.com/actions/checkout/releases/tag/v6.0.3)
