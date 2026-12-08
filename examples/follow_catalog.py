"""Keep a local copy of the Kanz e Aza Catalog current (INTEGRATING.md).

    python follow_catalog.py STATE.json

The first run takes a snapshot; every later run follows the manifest and
applies only the new updates. Python 3.9+, standard library only.
"""
import hashlib
import io
import json
import sys
import tarfile
import urllib.request

REPO = "The-Tech-Boi/Kanz-e-Aza-Lyrics"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"
TARBALL = f"https://codeload.github.com/{REPO}/tar.gz/refs/heads/main"
CONTRACT = "1.0.0"


def get(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def snapshot():
    """The lyrics and manifest of one commit, read from its tarball."""
    lyrics, manifest = {}, None
    with tarfile.open(fileobj=io.BytesIO(get(TARBALL))) as tar:
        for member in tar:
            path = member.name.split("/", 1)[-1]  # drop the top folder
            if not member.isfile():
                continue
            if path == "manifest.json":
                manifest = json.load(tar.extractfile(member))
            elif path.startswith("lyrics/") and path.endswith(".json"):
                record = json.load(tar.extractfile(member))
                lyrics[record["remoteId"]] = record
    updates = manifest["updates"]
    return {
        "lyrics": lyrics,
        "lastUpdate": updates[-1]["id"] if updates else None,
        "catalogTree": manifest["catalogTree"],
    }


def follow(state):
    """Applies the updates published since the state's last one, in order."""
    manifest = json.loads(get(RAW + "manifest.json"))
    updates = manifest["updates"]
    ids = [u["id"] for u in updates]
    last = state["lastUpdate"]
    if last is not None and last not in ids:
        print("last applied update left the manifest: new snapshot")
        return snapshot()
    pending = updates[ids.index(last) + 1:] if last is not None else updates
    if not pending:
        if manifest["catalogTree"] != state["catalogTree"]:
            print("catalog changed without an update: new snapshot")
            return snapshot()
        return state
    for update in pending:
        data = get(RAW + "updates/" + update["assetName"])
        payload = json.loads(data) if hashlib.sha256(data).hexdigest() == update["sha256"] else None
        if payload is None or payload.get("contractVersion") != CONTRACT:
            # Keep what applied so far; this update and every later one wait for the next run.
            print(f"{update['id']}: bad hash or unknown contractVersion; stopping until the next run")
            return state
        for record in payload["items"]:
            state["lyrics"][record["remoteId"]] = record  # whole record, never a merge
        for remote_id in payload.get("removed", []):
            state["lyrics"].pop(remote_id, None)
        state["lastUpdate"] = update["id"]
        print(f"applied {update['id']}: {len(payload['items'])} lyrics, {len(payload.get('removed', []))} removed")
    state["catalogTree"] = manifest["catalogTree"]
    return state


def main(path):
    try:
        with open(path, encoding="utf-8") as f:
            state = follow(json.load(f))
    except FileNotFoundError:
        state = snapshot()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
    print(f"{len(state['lyrics'])} lyrics, last update {state['lastUpdate']}")


if __name__ == "__main__":
    main(sys.argv[1])
