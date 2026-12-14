import os

def scan_music(directory, extensions):
    """Return supported audio files in a directory (non-recursive)."""
    if not os.path.isdir(directory):
        return []
    found = []
    try:
        for name in os.listdir(directory):
            path = os.path.join(directory, name)
            if os.path.isfile(path) and name.lower().endswith(tuple(extensions)):
                found.append(path)
    except OSError:
        return []
    return sorted(found, key=lambda p: os.path.basename(p).lower())
