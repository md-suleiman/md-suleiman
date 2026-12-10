"""Collect a complete public snapshot. Only api.github.com receives the Actions token."""

import json
import os
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER = "md-suleiman"
API = "https://api.github.com"
DAY = timedelta(days=1)


def request(url, *, query=None):
    headers = {"User-Agent": "md-suleiman-midnight", "Accept-Language": "en-US,en;q=0.9"}
    if url.startswith(API + "/"):
        headers.update(
            {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        )
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    body = None if query is None else json.dumps(query).encode()
    if body:
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            with urlopen(Request(url, data=body, headers=headers), timeout=35) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (403, 408, 429, 500, 502, 503, 504) or attempt == 2:
                raise
            delay = int(error.headers.get("Retry-After", 2 ** (attempt + 1)))
            if error.headers.get("X-RateLimit-Remaining") == "0":
                delay = max(delay, int(error.headers["X-RateLimit-Reset"]) - int(time.time()) + 1)
            if delay > 60:
                raise RuntimeError(
                    "GitHub rate limit reached. Retry after the limit resets."
                ) from error
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
            delay = 2 ** (attempt + 1)
        time.sleep(max(1, delay))


def api(path):
    return json.loads(request(API + path))


class PublicCalendar(HTMLParser):
    """Associate each calendar date with GitHub's exact, English tooltip count."""

    def __init__(self):
        super().__init__()
        self.dates = {}
        self.tips = {}
        self.active = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.dates[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip" and attrs.get("for") in self.dates:
            self.active = attrs["for"]
            self.tips[self.active] = ""

    def handle_data(self, data):
        if self.active:
            self.tips[self.active] += data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.active = None

    def counts(self):
        result = {}
        for cell, day in self.dates.items():
            count = re.fullmatch(r"(No|[\d,]+) contributions? on .+\.", self.tips[cell].strip())
            if not count:
                raise ValueError(f"Unrecognized public calendar count for {day}")
            value = count[1].replace(",", "")
            result[day] = 0 if value == "No" else int(value)
        return result


def calendar(start, end, *, as_of=None):
    counts = {}
    includes_today = as_of is not None and as_of.date() == end
    if os.environ.get("GITHUB_TOKEN"):
        query = """query($user:String!, $from:DateTime!, $to:DateTime!) {
          user(login:$user) { contributionsCollection(from:$from, to:$to) {
            contributionCalendar { weeks { contributionDays { date contributionCount } } }
          } }
        }"""
        variables = {"user": USER, "from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"}
        if includes_today:
            variables["to"] = as_of.strftime("%Y-%m-%dT%H:%M:%SZ")
        result = json.loads(
            request(API + "/graphql", query={"query": query, "variables": variables})
        )
        if result.get("errors"):
            raise RuntimeError("GitHub GraphQL could not provide a complete contribution calendar")
        weeks = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        for week in weeks:
            for day in week["contributionDays"]:
                counts[date.fromisoformat(day["date"])] = day["contributionCount"]
    else:
        for year in range(start.year, end.year + 1):
            parser = PublicCalendar()
            url = f"https://github.com/users/{USER}/contributions?from={year}-01-01&to={year}-12-31"
            parser.feed(request(url).decode())
            counts.update(parser.counts())
    # GitHub may not have returned the open date yet. Interior gaps remain errors.
    if includes_today and end not in counts:
        end -= DAY
    return [counts[start + DAY * offset] for offset in range((end - start).days + 1)]


def search_count(kind, qualifiers):
    query = urlencode({"q": f"author:{USER} is:public {qualifiers}", "per_page": 1})
    result = api(f"/search/{kind}?{query}")
    if result["incomplete_results"]:
        raise RuntimeError("GitHub returned incomplete search results. Retry the refresh.")
    return result["total_count"]


def collect(now=None):
    as_of = datetime.now(timezone.utc) if now is None else now.astimezone(timezone.utc)
    end = as_of.date()
    start = end - 364 * DAY
    daily_counts = calendar(start, end, as_of=as_of)
    if len(daily_counts) == 364:
        # Keep a full 365 reported dates ending yesterday, including its actual count.
        start -= DAY
        end -= DAY
        daily_counts = calendar(start, start) + daily_counts
    repositories = []
    page = 1
    while True:
        batch = api(f"/users/{USER}/repos?type=owner&sort=full_name&per_page=100&page={page}")
        repositories.extend(
            r for r in batch if not r["private"] and r["owner"]["login"].lower() == USER
        )
        if len(batch) < 100:
            break
        page += 1
    if len({r["id"] for r in repositories}) != len(repositories):
        raise RuntimeError("Repository inventory changed during pagination")
    language_bytes = Counter()
    for repo in repositories:
        if not repo["fork"] and repo["name"].lower() != USER:
            language_bytes.update(api(f"/repos/{repo['full_name']}/languages"))
    return {
        "user": USER,
        "from": start.isoformat(),
        "through": end.isoformat(),
        "as_of_date": as_of.date().isoformat(),
        "stars": sum(r["stargazers_count"] for r in repositories),
        "repositories": len(repositories),
        "commits": search_count("commits", f"author-date:{start}..{end}"),
        "pull_requests": search_count("issues", "is:pr"),
        "issues": search_count("issues", "is:issue"),
        "language_bytes": dict(sorted(language_bytes.items())),
        "daily_counts": daily_counts,
    }
