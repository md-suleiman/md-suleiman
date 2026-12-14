"""Collect public GitHub data and submit it using a short-lived Actions identity."""

import hashlib
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from github_data import collect
from refresh import validate

SERVICE = "https://midnight-md-suleiman.vercel.app"


def upload(data):
    validate(data)
    body = json.dumps(data, separators=(",", ":")).encode()
    audience = "midnight-profile:" + hashlib.sha256(body).hexdigest()
    identity_request = Request(
        os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&" + urlencode({"audience": audience}),
        headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
    )
    with urlopen(identity_request, timeout=15) as response:
        identity = json.load(response)["value"]
    request = Request(
        SERVICE + "/api/profile",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + identity},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=35) as response:
                status = response.read().decode()
            if status not in {"published", "unchanged", "deferred by write budget"}:
                raise RuntimeError("Unexpected service response")
            print(
                f"Snapshot through {data['through']} · {sum(data['daily_counts'])} contributions · {status}"
            )
            return
        except HTTPError as error:
            if error.code not in (502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(3 * (attempt + 1))


if __name__ == "__main__":
    upload(collect())
