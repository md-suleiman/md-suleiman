# Maintaining MIDNIGHT

Open [the visual preview](preview/index.html) in a browser. It loads the checked-in artwork directly from disk. Its theme picker switches the preview between light and dark. Resize the browser to see the phone composition. The root [README](README.md) is the GitHub profile.

## First publication

1. When ready to publish, sign in as `md-suleiman` and check for an existing repository named `md-suleiman`. If one exists, bring its current contents into a local checkout and merge this bundle there. Preserve its history and unrelated files.
2. For a new repository, create an empty **public** repository named exactly `md-suleiman`. Place this folder’s **contents** at the repository root, including `.github/`, `.gitattributes`, the assets, data, scripts, preview and licenses. Commit the initial profile on the default branch with your own Git identity. The local folder is prepared on `main`. A ZIP extraction can be copied into a fresh clone.
3. After the approved initial push, open **Actions → Refresh MIDNIGHT → Run workflow** on the default branch. The workflow uses GitHub’s built-in `GITHUB_TOKEN`. It declares repository contents write access for the generated-asset commit. There are no personal tokens, custom secrets or package installations to configure. Repository or organization policies must permit Actions to write to the default branch.
4. Check the workflow result, then open the profile at desktop and phone widths. Check the hero’s loop, the arcade, the theme-specific footer and the expandable `hidden.exe`. The profile becomes available at the account overview when GitHub recognizes the public profile repository. [GitHub profile README guide](https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme) · [Suleiman’s profile](https://github.com/md-suleiman)

## Refresh schedule and data definitions

The workflow is scheduled every **15 minutes**, at minutes **07, 22, 37 and 52** of each UTC hour. Manual dispatch is also available. One run collects and validates all metrics before publishing the snapshot, statistics cards and arcade together. Only a data or graphic change produces a commit, attributed to `github-actions[bot]`. Pushes do not trigger the workflow. A rolling date range can change even on a day with zero contributions.

Each run requests cache revalidation and batches language queries for up to 50 repositories at once. The last successful snapshot stays visible through temporary failures. GitHub’s search index, contribution processing, image caches and Actions queue can introduce display delays. [GitHub schedule behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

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

The date range on the streak and arcade cards applies to commits and contributions. Repository inventory, stars, languages and all-time search totals reflect the time of collection. Counts can differ from third-party widgets with other scopes. The [public snapshot](data/profile.json) includes the language bytes and daily counts, ordered from `from` through `through`.

The scheduled collector uses GitHub’s REST API and GraphQL contribution calendar. Local collection without a token uses GitHub’s public calendar pages and reads exact counts from date-linked tooltips. If GitHub omits today, both graphics use the 365 reported dates ending yesterday. The snapshot records the refresh date in `as_of_date` so offline rendering preserves the same interpretation. Missing completed dates, unexpected tooltip text, incomplete search results and API errors abort the refresh. Transient failures receive bounded retries. A longer rate-limit reset leaves the last successful snapshot in place. [REST search](https://docs.github.com/en/rest/search/search) · [GraphQL contribution calendar](https://docs.github.com/en/graphql/reference/users#contributioncalendar)

## Arcade

One square represents one date, with Sunday at the top. Blues map to 0, 1, 2–3, 4–7 and 8+ contributions. Every active date receives a pellet. Pac-Man follows a deterministic closed route through those dates, and two ghosts follow the same route a few cells behind. Eating a pellet preserves the underlying activity colour. Reduced-motion clients see a stationary board. Phones display the same board in two consecutive strips.

The existing Pac-Man contribution generator was reviewed during design. This implementation uses its own SVG renderer so the same checked snapshot drives both the streak and the arcade, with no runtime dependency on another service. [Existing generator](https://github.com/abozanona/pacman-contribution-graph)

## Local commands

Run from the repository root with Python 3.12 or later. On systems using `python3`, substitute that executable.

```sh
python -B scripts/refresh.py           # Fetch new GitHub data and regenerate data artwork
python -B scripts/refresh.py --offline # Rebuild from data/profile.json
python -B scripts/hero.py              # Rebuild both animated hero sizes
python -B scripts/identity.py          # Rebuild the dock, links, invader and signature
python -B scripts/preview.py           # Sync the offline preview after a README edit
python -B scripts/test_refresh.py      # Exercise calendar, route and failure cases
python -B scripts/check.py             # Verify assets, links, snapshot and preview
```

Edit the timing and scene in `scripts/hero.py`. If the design changes, refresh `assets/hero/terminal-still.png` with a native-size 960 × 384 browser capture of the desktop SVG during the first phrase’s hold. The PNG is the hero fallback for clients without responsive picture support.

The live refresh stages and validates all graphics before replacing them. The workflow commits only after the integrity check passes. If a refresh fails, inspect its log and retry with **Run workflow** after GitHub recovers. If a push is rejected because the branch advanced, rerun the workflow against the new head.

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
