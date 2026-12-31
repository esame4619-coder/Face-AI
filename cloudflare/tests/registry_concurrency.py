"""Exercise the Durable Object registration limit under concurrent requests."""
import concurrent.futures
import json
import os
import time
import urllib.error
import urllib.request

BASE = os.environ.get("GENERAL_AI_MANAGER_URL", "http://127.0.0.1:8787")
TOKEN = os.environ["WORKER_REGISTRATION_TOKEN"]
HEADERS = {
    "Content-Type": "application/json",
    "X-Worker-Registration-Token": TOKEN,
}


def register(index):
    payload = {
        "name": f"capacity-worker-{index:03d}",
        "url": f"https://worker-{index}.example",
        "api_key": "ci-worker-key",
        "daily_jobs": 3,
        "capabilities": ["voice"],
    }
    request = urllib.request.Request(
        BASE + "/pool/register",
        data=json.dumps(payload).encode(),
        headers=HEADERS,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def main():
    for _ in range(60):
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=2) as response:
                if response.status == 200:
                    break
        except Exception:
            time.sleep(1)
    else:
        raise SystemExit("Local Durable Object manager did not become healthy")

    with concurrent.futures.ThreadPoolExecutor(max_workers=32) as executor:
        statuses = list(executor.map(register, range(80)))

    accepted = statuses.count(200)
    rejected = statuses.count(409)
    if accepted != 64 or rejected != 16:
        raise SystemExit(
            f"Capacity race: expected 64 accepted and 16 rejected; "
            f"got {accepted} accepted, {rejected} rejected, statuses={statuses}"
        )

    # Re-registering an existing worker must remain allowed at full capacity.
    refresh = {
        "name": "capacity-worker-000",
        "url": "https://worker-000-refreshed.example",
        "api_key": "ci-worker-key-rotated",
        "daily_jobs": 9,
        "capabilities": ["voice", "songs"],
    }
    request = urllib.request.Request(
        BASE + "/pool/register",
        data=json.dumps(refresh).encode(),
        headers=HEADERS,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 200:
            raise SystemExit(f"Existing worker refresh failed: HTTP {response.status}")

    auth_headers = {"Authorization": "Bearer ci-manager-secret"}
    request = urllib.request.Request(BASE + "/pool/registry", headers=auth_headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        registry = json.load(response)
    if registry["registered"] != 64:
        raise SystemExit(f"Registry contains {registry['registered']} workers, expected 64")
    print("Durable Object concurrency verified: 64 registrations, 16 capacity rejections, existing worker refresh accepted.")


if __name__ == "__main__":
    main()
