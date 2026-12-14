# Maintaining MIDNIGHT

Open [the visual preview](preview/index.html) in a browser. It loads the checked-in artwork directly from disk. Its theme picker switches the preview between light and dark. Resize the browser to see the phone composition. The root [README](README.md) is the GitHub profile.

## Live profile

[Suleiman’s profile](https://github.com/md-suleiman) loads its statistics, streak and arcade from the separate `midnight-md-suleiman` Vercel project. [Inspect the public data](https://midnight-md-suleiman.vercel.app/profile.json) or [run the collector manually](https://github.com/md-suleiman/md-suleiman/actions/workflows/snapshot.yml) on `main`. The checked-in snapshot and SVGs support offline previews and recovery. Routine refreshes never change files in Git.

## Refresh schedule and data definitions

The collector is scheduled every 30 minutes at **22 and 52** past the UTC hour, for 48 scheduled checks per day. GitHub can delay or skip scheduled runs. Use the Actions event label to distinguish a schedule from a manual dispatch. The job uses GitHub’s temporary read-only repository token to fetch public data. The service checks a short-lived GitHub OIDC token bound to the exact payload, workflow, repository ID and branch. No personal access token is needed. The `id-token: write` permission lets the job request that identity. It has no access to write repository contents.

Vercel validates all eight SVGs before saving changed data to one private Blob. Each response carries the same `X-Midnight-Snapshot` identifier for a given revision. The cards switch together at a five-minute boundary after allowing at least a minute for storage propagation. GitHub’s search index, scheduler and image proxy can add delays. API errors and incomplete responses leave the last successful snapshot intact. During a storage outage the service reuses its last render, or the bundled snapshot on a cold start.

The hourly [Vercel backup](https://vercel.com/docs/schedules) is scheduled at minute 33. It skips collection for two hours after a write. For older snapshots it first looks for a successful primary run within two hours, including checks that found no changes. This avoids writing timestamps to storage. If neither is fresh, it fetches public GitHub data independently. This covers [GitHub disabling schedules after inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). Both paths skip redundant renders and unchanged writes. After 24 updates in a UTC day the minimum write interval becomes 45 minutes for the rest of that day. This leaves room within the [Hobby Blob allowance](https://vercel.com/docs/vercel-blob/usage-and-pricing). Storage, function and CDN usage still depend on traffic.

Production uses the private `midnight-profile-snapshots` store and a sensitive `CRON_SECRET` for the backup schedule. Keep Blob credentials and the schedule secret in Vercel’s production environment. For renderer changes, run the tests below and deploy to the existing `midnight-md-suleiman` project through the Vercel CLI. Use the repository root with `public/` as the static directory. Verify the project link before running `vercel deploy --prod`. Data refreshes need no redeployment.

| Display | Source and scope |
| --- | --- |
| Stars earned | Sum of current stargazer counts across all public repositories owned by the account. |
| Public repositories | All public repositories owned by the account, including forks. Paginated in batches of 100. |
| Total commits | GitHub commit-search total for the account as author in public repositories, filtered by author date. The window is the same 365 UTC dates as the contribution calendar, including today when GitHub reports it. GitHub searches indexed default branches. |
| Pull requests and issues | All-time public GitHub search counts for authored PRs and authored issues, counted separately. |
| Most-used languages | Sum of GitHub Linguist bytes per language across owned, public, non-fork repositories. The profile repository is excluded so its generated artwork does not influence the chart. Percentages use the byte totals before rounding. With more than six languages, the five largest appear individually and the rest are combined as “Other”. |
| Total contributions | Sum of GitHub’s daily contribution counts over the same 365 dates. The calendar can include activity types beyond commits and anonymized activity that GitHub makes visible. |
| Current streak | Consecutive active dates through today UTC. If today has a reported zero, yesterday’s run is retained until UTC midnight. A completed day with zero contributions breaks the run. |
| Longest streak | Largest uninterrupted sequence of nonzero dates **within the displayed window**. A run crossing the start boundary is counted from the first displayed date. |

The date range on the streak and arcade cards applies to commits and contributions. Repository inventory, stars, languages and all-time search totals reflect the time of collection. Counts can differ from third-party widgets with other scopes. The [public snapshot](https://midnight-md-suleiman.vercel.app/profile.json) includes the language bytes and daily counts, ordered from `from` through `through`.

The scheduled collector uses GitHub’s REST API and GraphQL contribution calendar. The Vercel backup and local collection without a token use GitHub’s public calendar pages and read exact counts from date-linked tooltips. If GitHub omits today, both graphics use the 365 reported dates ending yesterday. The snapshot records the refresh date in `as_of_date` so offline rendering preserves the same interpretation. Missing completed dates, unexpected tooltip text, incomplete search results and API errors abort the refresh. Transient failures receive bounded retries. A longer rate-limit reset leaves the last successful snapshot in place. [REST search](https://docs.github.com/en/rest/search/search) · [GraphQL contribution calendar](https://docs.github.com/en/graphql/reference/users#contributioncalendar)

## Arcade

One square represents one date, with Sunday at the top. Blues map to 0, 1, 2–3, 4–7 and 8+ contributions. Every active date receives a pellet. Pac-Man follows a deterministic closed route through those dates, and two ghosts follow the same route a few cells behind. Eating a pellet preserves the underlying activity colour. Reduced-motion clients see a stationary board. Phones display the same board in two consecutive strips.

The existing Pac-Man contribution generator was reviewed during design. This implementation uses its own SVG renderer so the same checked snapshot drives both the streak and the arcade, with no runtime dependency on another service. [Existing generator](https://github.com/abozanona/pacman-contribution-graph)

## Galaxy preview

[Compare the two animations](https://midnight-md-suleiman.vercel.app/preview/#galaxy) inside the profile layout. The README still uses the arcade. The comparison controls live only on the preview page.

The service draws the Galaxy on demand from the exact same serialized snapshot it serves at `/profile.json`. The desktop and phone views share 365 positions in an inclined disk. Each calendar date takes its ordinal modulo 365, so rolling the window forward preserves every surviving date’s position. Rings mark zero activity. Four-point stars scale logarithmically with contributions. Thin paths join nearby consecutive active dates. The pulse appears only when the snapshot includes the open UTC date. Tiny background points, clouds and the galactic core are decorative.

The two WebP textures in `artwork/galaxy/` were synthesized offline. To redraw the dust, run `python -B scripts/build_dust.py` in a separate environment with NumPy, SciPy and Pillow. The service embeds those files directly in the SVG and needs none of these libraries. The four rendered variants are cached in memory. They require no separate collector, storage writes or scheduled runs.

To include the comparison when deploying, run `python -B scripts/galaxy_preview.py public/preview` from the root of a clean deployment copy before uploading it. That command copies the original static images and generates the comparison HTML. Leave the generated preview out of Git. Keep `artwork/galaxy/` in the function bundle. For local inspection, `python -B scripts/galaxy.py data/profile.json preview/galaxy` renders four standalone SVGs from the offline snapshot.

## Resource estimate

Over 30 days, 1,440 primary submissions and 720 hourly backup checks amount to 2,160 function calls if every scheduled check runs once. Only the 720 backups use Vercel Schedules. The normal paths each read one private record. A full standby collection reads again before publication. The private Blob has a 15-minute cache lifetime and the function shares one in-memory render per five-minute interval. Image traffic, cache misses, retries and manual runs are additional. The [Hobby allowances](https://vercel.com/docs/plans/hobby) are shared across the account.

Only changed snapshots cause writes. One to five changed collections per day would mean 30 to 150 writes per 30 days. Even if the first 24 writes happened at the start of each day, the 45-minute minimum interval thereafter allows at most 55 writes per UTC day with serialized updates. The theoretical maximum in 31 such days is 1,705. The [Blob limits](https://vercel.com/docs/vercel-blob/usage-and-pricing) also include operations from other stores and management tools.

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
python -B scripts/test_galaxy.py       # Check real dates, stable positions and preview isolation
python -B scripts/check.py             # Verify assets, links, snapshot and preview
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
