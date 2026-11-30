#!/usr/bin/env python3
# put into /usr/local/bin/
#
# Adds a fixed offset (OFFSET_DB, default +6 dB) to Pianoteq's Volume each time
# a preset is freshly loaded (on start, from the midi mapping, from the web ui).
# Pianoteq's volume is part of each preset, so a plain change would be lost on
# the next preset load. The DAC already gives pianoteq its full output, so this
# is the place to make up for a lower gain on the AG03 input.
#
# A freshly loaded preset has "modified": false; changing the volume makes it
# true, so the offset is applied once per load and manual changes are kept.
# Run by pianoteq-volume.service while pianoteq.service runs.

import json
import os
import time
import urllib.request

URL = "http://127.0.0.1:8081/jsonrpc"
OFFSET_DB = float(os.environ.get("OFFSET_DB", "6"))
MAX_DB = 12.0  # pianoteq's maximum volume
POLL = 1.0


def rpc(method, params=None):
    body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params or [], "id": 1})
    req = urllib.request.Request(URL, body.encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3) as resp:
        return json.load(resp).get("result")


def volume_db():
    for p in rpc("getParameters"):
        if p["id"] == "volume":
            return float(p["text"])  # eg. "0", "+6.0", "-3.5"
    raise RuntimeError("no volume parameter")


def main():
    print(f"pianoteq-volume: offset {OFFSET_DB:+g} dB on every freshly loaded preset", flush=True)
    applied = None  # (preset, volume) we set last; guards against a lagging "modified" flag
    while True:
        try:
            info = rpc("getInfo")[0]
            if not info.get("modified", True):
                preset = info["current_preset"]["name"]
                base = volume_db()
                if applied == (preset, base):
                    time.sleep(POLL)
                    continue  # our change, pianoteq just didn't report "modified" yet
                target = min(base + OFFSET_DB, MAX_DB)
                rpc("setParameters", {"list": [{"id": "volume", "text": f"{target:+.1f}"}]})
                applied = (preset, target)
                print(f"{preset}: volume {base:+g} -> {target:+g} dB", flush=True)
        except Exception as e:  # pianoteq starting up / restarting
            print("pianoteq not reachable:", e, flush=True)
            time.sleep(5)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
