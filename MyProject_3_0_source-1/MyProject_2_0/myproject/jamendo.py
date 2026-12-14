"""Jamendo read-only catalogue integration. Uses the user's own public client_id."""
import json
import urllib.parse
import urllib.request

API = "https://api.jamendo.com/v3.0"


def search_tracks(query, client_id, limit=30):
    if not client_id or not client_id.strip():
        raise ValueError("Enter your Jamendo client ID first.")
    params = {
        "client_id": client_id.strip(),
        "format": "json",
        "search": query.strip(),
        "limit": str(max(1, min(int(limit), 50))),
        "audioformat": "mp32",
        "include": "licenses",
    }
    url = API + "/tracks/?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "MyProject-DJStudio/3.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    headers = payload.get("headers", {})
    if headers.get("status") != "success":
        raise RuntimeError(headers.get("error_message") or "Jamendo search failed.")
    return payload.get("results", [])


def resolve_stream_url(track_id, client_id):
    """Follow Jamendo's documented track-file redirect to the stream URL."""
    params = {
        "client_id": client_id.strip(),
        "id": str(track_id),
        "action": "stream",
        "audioformat": "mp32",
    }
    url = API + "/tracks/file/?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "MyProject-DJStudio/3.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        final_url = response.geturl()
        if not final_url.startswith("https://"):
            raise RuntimeError("The catalogue did not return a secure audio stream.")
        return final_url
