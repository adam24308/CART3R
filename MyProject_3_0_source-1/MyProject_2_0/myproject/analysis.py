"""
Small dependency-free WAV analyzer.

Supports uncompressed PCM WAV (8/16/24/32-bit). MP3/AAC/FLAC playback is
handled by Android; waveform/BPM analysis for those formats needs a decoder.
BPM is an estimate based on onset-energy changes, not a beat-grid guarantee.
"""
import math
import struct
import wave

def _read_mono_samples(path):
    with wave.open(path, "rb") as wav:
        channels = wav.getnchannels()
        width = wav.getsampwidth()
        rate = wav.getframerate()
        frames = wav.readframes(wav.getnframes())

    if width not in (1, 2, 3, 4):
        raise ValueError("Unsupported WAV sample width")

    samples = []
    frame_size = width * channels
    for offset in range(0, len(frames) - frame_size + 1, frame_size):
        vals = []
        for ch in range(channels):
            b = frames[offset + ch * width: offset + (ch + 1) * width]
            if width == 1:
                value = (b[0] - 128) / 128.0
            elif width == 2:
                value = struct.unpack("<h", b)[0] / 32768.0
            elif width == 3:
                n = int.from_bytes(b, "little", signed=False)
                if n & 0x800000:
                    n -= 1 << 24
                value = n / 8388608.0
            else:
                value = struct.unpack("<i", b)[0] / 2147483648.0
            vals.append(value)
        samples.append(sum(vals) / channels)
    return samples, rate

def analyze_wav(path, bars=180):
    samples, rate = _read_mono_samples(path)
    if not samples or rate <= 0:
        return {"waveform": [], "bpm": 0.0}

    # Peak envelope for the UI waveform.
    block = max(1, len(samples) // bars)
    waveform = []
    for i in range(0, len(samples), block):
        chunk = samples[i:i + block]
        waveform.append(min(1.0, max(abs(x) for x in chunk)))

    # Short-window RMS energy; positive energy changes approximate onsets.
    window = max(256, int(rate * 0.01))
    energies = []
    for i in range(0, len(samples) - window, window):
        chunk = samples[i:i + window]
        energies.append(math.sqrt(sum(x*x for x in chunk) / len(chunk)))

    if len(energies) < 30:
        return {"waveform": waveform, "bpm": 0.0}

    novelty = [max(0.0, energies[i] - energies[i-1]) for i in range(1, len(energies))]
    hop_seconds = window / rate
    best_bpm, best_score = 0.0, 0.0

    # Autocorrelation search over 60–180 BPM.
    for bpm in range(60, 181):
        lag = round(60.0 / bpm / hop_seconds)
        if lag <= 0 or lag >= len(novelty):
            continue
        score = sum(novelty[i] * novelty[i-lag] for i in range(lag, len(novelty)))
        if score > best_score:
            best_score, best_bpm = score, float(bpm)

    return {"waveform": waveform, "bpm": best_bpm}
