package com.carterdj.audio;

import android.content.Context;
import android.media.MediaPlayer;
import android.media.audiofx.Equalizer;
import android.net.Uri;
import java.io.IOException;

/**
 * Two independent Android MediaPlayer decks with per-session Equalizer effects.
 * The Equalizer is attached to each player's own audio session, not the global mix.
 */
public class DJAudioEngine {
    private final Context context;
    private final MediaPlayer[] players = new MediaPlayer[2];
    private final Equalizer[] equalizers = new Equalizer[2];
    private final float[] gains = new float[]{1f, 1f};
    private float crossfade = 0.5f;

    public DJAudioEngine(Context context) {
        this.context = context.getApplicationContext();
    }

    private void checkDeck(int deck) {
        if (deck < 0 || deck > 1) throw new IllegalArgumentException("Deck must be 0 or 1");
    }

    public synchronized void load(int deck, String path) throws IOException {
        checkDeck(deck);
        releaseDeck(deck);

        MediaPlayer player = new MediaPlayer();
        player.setDataSource(path);
        player.setOnPreparedListener(mp -> {
            try { applyVolumes(); } catch (Exception ignored) {}
        });
        player.setOnErrorListener((mp, what, extra) -> true);
        player.prepare();

        players[deck] = player;
        try {
            Equalizer eq = new Equalizer(0, player.getAudioSessionId());
            eq.setEnabled(true);
            equalizers[deck] = eq;
        } catch (Exception ignored) {
            equalizers[deck] = null;
        }
        applyVolumes();
    }

    public synchronized void play(int deck) {
        checkDeck(deck);
        if (players[deck] != null) players[deck].start();
    }

    public synchronized void pause(int deck) {
        checkDeck(deck);
        if (players[deck] != null && players[deck].isPlaying()) players[deck].pause();
    }

    public synchronized void stop(int deck) {
        checkDeck(deck);
        if (players[deck] != null) {
            try { players[deck].pause(); players[deck].seekTo(0); } catch (Exception ignored) {}
        }
    }

    public synchronized void setDeckGain(int deck, float value) {
        checkDeck(deck);
        gains[deck] = clamp(value, 0f, 1f);
        applyVolumes();
    }

    public synchronized void setCrossfade(float value) {
        crossfade = clamp(value, 0f, 1f);
        applyVolumes();
    }

    // band: 0=low, 1=mid, 2=high. Values normalized -1..+1.
    public synchronized void setEq(int deck, int band, float normalized) {
        checkDeck(deck);
        if (band < 0 || band > 2) throw new IllegalArgumentException("EQ band must be 0..2");
        Equalizer eq = equalizers[deck];
        if (eq == null) return;

        try {
            short count = eq.getNumberOfBands();
            if (count <= 0) return;
            int[] targets = new int[]{60, 1000, 10000};
            short chosen = 0;
            int bestDistance = Integer.MAX_VALUE;
            for (short i = 0; i < count; i++) {
                int centerHz = eq.getCenterFreq(i) / 1000;
                int distance = Math.abs(centerHz - targets[band]);
                if (distance < bestDistance) {
                    bestDistance = distance;
                    chosen = i;
                }
            }
            short[] range = eq.getBandLevelRange();
            int level = Math.round(clamp(normalized, -1f, 1f) * Math.max(Math.abs(range[0]), Math.abs(range[1])));
            level = Math.max(range[0], Math.min(range[1], level));
            eq.setBandLevel(chosen, (short) level);
        } catch (Exception ignored) {}
    }

    public synchronized int position(int deck) {
        checkDeck(deck);
        try { return players[deck] == null ? 0 : players[deck].getCurrentPosition(); }
        catch (Exception e) { return 0; }
    }

    public synchronized int duration(int deck) {
        checkDeck(deck);
        try { return players[deck] == null ? 0 : players[deck].getDuration(); }
        catch (Exception e) { return 0; }
    }

    private synchronized void applyVolumes() {
        float a = (float)Math.cos(crossfade * Math.PI / 2.0);
        float b = (float)Math.sin(crossfade * Math.PI / 2.0);
        if (players[0] != null) {
            try { players[0].setVolume(a * gains[0], a * gains[0]); } catch (Exception ignored) {}
        }
        if (players[1] != null) {
            try { players[1].setVolume(b * gains[1], b * gains[1]); } catch (Exception ignored) {}
        }
    }

    private void releaseDeck(int deck) {
        if (equalizers[deck] != null) {
            try { equalizers[deck].release(); } catch (Exception ignored) {}
            equalizers[deck] = null;
        }
        if (players[deck] != null) {
            try { players[deck].release(); } catch (Exception ignored) {}
            players[deck] = null;
        }
    }

    public synchronized void release() {
        releaseDeck(0);
        releaseDeck(1);
    }

    private static float clamp(float value, float min, float max) {
        return Math.max(min, Math.min(max, value));
    }
}
