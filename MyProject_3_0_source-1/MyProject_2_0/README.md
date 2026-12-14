# MyProject 3.0 — Hybrid DJ Studio

Android DJ-player prototype with local files and an online independent-music catalogue.

## Included

- Two independent playback decks (A/B) using Android `MediaPlayer`.
- Per-deck play, pause, volume and device-supported 3-band EQ controls.
- Equal-power crossfader.
- Local Music-folder scan, filename search and file picker.
- Online search through the Jamendo read API; choose a result for Deck A or B.
- Online playback URL resolution through Jamendo's documented track-file endpoint.
- PCM WAV waveform and approximate BPM analysis.

## Online catalogue setup

1. Create your own Jamendo developer application at https://developer.jamendo.com/.
2. Copy its **client ID** (the read-only API uses a client ID; do not put a client secret in this app).
3. Launch MyProject, enter the client ID, type a track/artist/genre in the search field, and press **SEARCH ONLINE**.
4. Press **A** or **B** beside a result to load it into that deck.

Jamendo documents the required `client_id` for API calls, the track search endpoint, and the track-file endpoint used to resolve stream URLs. Check the provider's current API terms and each track's licence before using or sharing mixes. A catalogue listing is not blanket permission to redistribute or publish a remix.

## Build on Ubuntu / WSL

Install system dependencies (Buildozer requirements can change):

```bash
sudo apt update
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip \
  python3-virtualenv autoconf libtool pkg-config zlib1g-dev \
  libncurses5-dev libncursesw5-dev libtinfo6 cmake libffi-dev \
  libssl-dev automake autopoint gettext
```

Create a virtual environment and build:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install buildozer cython==0.29.36
buildozer android debug
```

The first build downloads Android SDK/NDK components. The APK should appear under `bin/`. No APK is included in this source archive.

## Project layout

```text
main.py
requirements.txt
buildozer.spec
myproject/
  __init__.py
  analysis.py
  dj_engine.py
  jamendo.py
  library.py
android_src/com/carterdj/audio/DJAudioEngine.java
```

## Known limitations — read before treating this as finished

- This is source code, not a tested production APK. It has not been validated on your phone.
- Online catalogue access requires your own Jamendo client ID and internet access. API availability, terms and track-level licences are controlled by Jamendo.
- Online stream preparation currently uses the synchronous native `MediaPlayer.prepare()` path; a slow connection may freeze the interface briefly. A production build should move native preparation to an asynchronous state machine.
- The crossfader combines two `MediaPlayer` outputs with gain curves; it is not sample-accurate DJ mixing.
- Android's built-in Equalizer varies by device and may expose limited bands or be unavailable.
- Waveform/BPM analysis currently supports PCM WAV files only. BPM is an estimate, not a beat grid. Streamed tracks do not currently get waveform/BPM analysis.
- No beat-grid sync, pitch fader, cue points, looping, scratching, background audio service, audio-focus handling, playlist persistence or offline caching yet.
- Shared-storage permissions differ across Android versions. A production release should use Android's Storage Access Framework instead of relying on a fixed `/storage/emulated/0/Music` path.
- Test only with audio you own or are licensed to use.
