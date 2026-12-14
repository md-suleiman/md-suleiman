# Maintaining MIDNIGHT

Run `python -B scripts/preview.py` from the repository root to create a local preview in `preview/index.html`. Open the file in a browser and use its theme picker or resize the window. The generated files stay local. The root [README](README.md) is the GitHub profile.

## Live profile

[Suleiman’s profile](https://github.com/md-suleiman) loads its statistics, streak and Galactic Timeline from the separate `midnight-md-suleiman` Vercel project. [Inspect the public data](https://midnight-md-suleiman.vercel.app/profile.json) or [run the collector manually](https://github.com/md-suleiman/md-suleiman/actions/workflows/snapshot.yml) on `main`. The checked-in snapshot and SVGs support offline previews and recovery. Routine refreshes never change files in Git.

## Refresh schedule and data definitions

The collector is scheduled every 30 minutes at **17 and 47** past the UTC hour, for 48 scheduled checks per day. GitHub can delay or skip scheduled runs. Use the Actions event label to distinguish a schedule from a manual dispatch. The job uses GitHub’s temporary read-only repository token to fetch public data. The service checks a short-lived GitHub OIDC token bound to the exact payload, workflow, repository ID and branch. No personal access token is needed. The `id-token: write` permission lets the job request that identity. It has no access to write repository contents.

Vercel validates the eight base SVGs before saving changed data to one private Blob. Each response carries the same `X-Midnight-Snapshot` identifier for a given revision. The cards switch together at a two-minute boundary after allowing at least a minute for storage propagation. The X-Midnight-Collected, X-Midnight-Changed and X-Midnight-Calendar-Changed headers report Unix seconds for the successful collection, the latest snapshot change and the latest date or daily-count change. A collection with identical values only advances the check time. Browsers revalidate with ETags and downstream image caches receive a 60-second shared lifetime. Actual retention is controlled by the proxy. GETs check the snapshot and coalesce private storage reads, with a one-minute slot for overdue data. Public traffic cannot start GitHub collections or write data. GitHub’s search index, scheduler and image proxy can add delays. API errors and incomplete responses leave the last successful snapshot intact. During a storage outage the service reuses its last render, or the bundled snapshot on a cold start.

The hourly [Vercel backup](https://vercel.com/docs/schedules) is scheduled at minute 33. It skips collection for 28 minutes after a successful collection. When overdue it uses the same anonymous public contribution calendar and independent REST requests. The manual and GitHub-scheduled paths still use a short-lived Actions identity. The service caps storage writes at 50 per UTC day, including unchanged heartbeats. This leaves room within the [Hobby Blob allowance](https://vercel.com/docs/vercel-blob/usage-and-pricing). Storage, function and CDN usage still depend on traffic.

Production uses the private `midnight-profile-snapshots` store and a sensitive `CRON_SECRET` for the backup schedule. Keep Blob credentials and the schedule secret in Vercel’s production environment. For renderer changes, run the tests below and deploy to the existing `midnight-md-suleiman` project through the Vercel CLI. Use the repository root with `public/` as the static directory. Verify the project link before running `vercel deploy --prod`. Data refreshes need no redeployment.

| Display | Source and scope |
| --- | --- |
| Stars earned | Sum of current stargazer counts across all public repositories owned by the account. |
| Public repositories | All public repositories owned by the account, including forks. Paginated in batches of 100. |
| Total commits | GitHub commit-search total for the account as author in public repositories, filtered by author date. The window uses the public calendar’s actual first and last reported dates. GitHub searches indexed default branches. |
| Pull requests and issues | All-time public GitHub search counts for authored PRs and authored issues, counted separately. |
| Most-used languages | Sum of GitHub Linguist bytes per language across owned, public, non-fork repositories. The profile repository is excluded so its generated artwork does not influence the chart. Percentages use the byte totals before rounding. With more than six languages, the five largest appear individually and the rest are combined as “Other”. |
| Total contributions | Sum of GitHub’s daily contribution counts over the same public dates. The calendar can include activity types beyond commits and anonymized activity that GitHub makes visible. |
| Current streak | Consecutive active dates through today UTC. If today has a reported zero, yesterday’s run is retained until UTC midnight. A completed day with zero contributions breaks the run. |
| Longest streak | Largest uninterrupted sequence of nonzero dates **within the displayed window**. A run crossing the start boundary is counted from the first displayed date. |

The date range on the streak and timeline cards applies to commits and contributions. Repository inventory, stars, languages and all-time search totals reflect the time of collection. Counts can differ from third-party widgets with other scopes. The [public snapshot](https://midnight-md-suleiman.vercel.app/profile.json) includes the language bytes and daily counts, ordered from `from` through `through`.

The scheduled collector and backup both use the same signed-out GitHub profile calendar, including its leading Sunday and open day when available. Each tooltip is matched by its cell ID. Accepted windows span 365–372 contiguous dates, with the displayed public total checked against the sum. GitHub API credentials apply only to repository and search data. If GitHub omits today near midnight, retain the last reported date without inventing a day. The snapshot records the refresh date in `as_of_date` so offline rendering preserves the same interpretation. Missing completed dates, unexpected tooltip text, incomplete search results and API errors abort the refresh. Transient failures receive bounded retries. A longer rate-limit reset leaves the last successful snapshot in place. [REST search](https://docs.github.com/en/rest/search/search) · [GraphQL contribution calendar](https://docs.github.com/en/graphql/reference/users#contributioncalendar)

## Galactic timeline

Read the months clockwise from the centre. Each bright star on the spiral is one active calendar date. Size scales logarithmically and the core brightens with activity. The faint track contains the inactive dates. The pulse appears only if the snapshot includes the open day. The oldest partial month can repeat the current month, so only the later occurrence gets a label. Both portions count toward GitHub’s public date range.

The service renders [the desktop image](https://midnight-md-suleiman.vercel.app/galaxy/timeline-dark.svg) and its other theme and size variants on demand from the same serialized snapshot as the cards. The existing `/galaxy/` route and cache are shared. No separate storage writes or timers are needed. The background uses the original textures in `artwork/galaxy/`. Its dust and tiny points are decorative.

For emergency restoration, copy only section 03 of `README.md` from commit `60a4fb0` into a new commit. The original `scripts/arcade.py`, checked-in graphics and `/pacman/calendar-*.svg` endpoints remain available. The previous comparison page is retired.

## Hidden contribution arcade

Open [the arcade](https://midnight-md-suleiman.vercel.app/arcade/) from the expanded hidden.exe section. One request for `/profile.json` initializes the board. Each active date holds one pellet worth its actual contribution count. Clear every pellet to earn the calendar total. The gold pilot and two ghosts can travel through empty days. Narrow screens fold the calendar into two strips. Steer with arrows, WASD, swipes or the direction pad. Space pauses and R restarts.

Gameplay runs locally, including restarts. Sound starts muted. Only the best score is saved in browser storage. To hide the game, remove the link and its line break inside `README.md` and adjust the link assertions in `scripts/check.py`. To retire it completely, also remove `public/arcade/` and `scripts/test_arcade.mjs` and redeploy the same project. No collector, timeline or schedule changes are needed.

## Resource estimate

Over 30 days, 1,440 primary submissions and 720 hourly backup checks amount to 2,160 function calls if every scheduled check runs once. Only the 720 backups use Vercel Schedules. The normal paths each read one private record. A full standby collection reads again before publication. The private Blob has a 15-minute cache lifetime and the function shares an in-memory render with a one- or two-minute cache window. Image traffic, cache misses, retries and manual runs are additional. The [Hobby allowances](https://vercel.com/docs/plans/hobby) are shared across the account.

The 31-day maximum is 1,550 successful snapshot writes for serialized updates, including unchanged check times. The [Blob limits](https://vercel.com/docs/vercel-blob/usage-and-pricing) also include operations from other stores and management tools.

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

For a failed collection, inspect the Actions log and retry with **Run workflow** after GitHub recovers. For stale artwork, compare the live snapshot to the `X-Midnight-Snapshot` response header on each SVG, then check the Vercel function logs and backup execution history.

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
