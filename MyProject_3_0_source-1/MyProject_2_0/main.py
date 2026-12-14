import os
import threading
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.utils import platform
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup
from kivy.graphics import Color, Line, Rectangle

from myproject.dj_engine import DJEngine
from myproject.library import scan_music
from myproject.analysis import analyze_wav
from myproject.jamendo import search_tracks, resolve_stream_url

AUDIO_EXTENSIONS = (".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac")


class Waveform(BoxLayout):
    """Compact waveform view. Values are normalized 0..1."""
    def __init__(self, **kwargs):
        super().__init__(size_hint_y=None, height=dp(68), **kwargs)
        self.samples = []
        with self.canvas:
            self.bg = Color(0.08, 0.08, 0.10, 1)
            self.rect = Rectangle(pos=self.pos, size=self.size)
            self.wave_color = Color(1, 0.16, 0.22, 1)
            self.lines = []
        self.bind(pos=self.redraw, size=self.redraw)

    def set_samples(self, samples):
        self.samples = samples or []
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(0.08, 0.08, 0.10, 1)
            Rectangle(pos=self.pos, size=self.size)
            Color(1, 0.16, 0.22, 1)
            if not self.samples:
                return
            mid = self.center_y
            step = self.width / max(1, len(self.samples))
            for i, value in enumerate(self.samples):
                x = self.x + i * step
                amp = max(0.02, min(1.0, float(value))) * self.height * 0.45
                Line(points=[x, mid - amp, x, mid + amp], width=1.2)


class DeckPanel(BoxLayout):
    def __init__(self, app, deck_id, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(5), padding=dp(7), **kwargs)
        self.app = app
        self.deck_id = deck_id
        self.track_label = Label(text=f"DECK {deck_id} — EMPTY", size_hint_y=None, height=dp(34))
        self.add_widget(self.track_label)
        self.waveform = Waveform()
        self.add_widget(self.waveform)
        self.time_label = Label(text="00:00 / 00:00", size_hint_y=None, height=dp(22))
        self.add_widget(self.time_label)

        controls = GridLayout(cols=3, spacing=dp(4), size_hint_y=None, height=dp(42))
        for title, action in (
            ("LOAD", lambda *_: app.open_picker(deck_id)),
            ("PLAY", lambda *_: app.engine.play(deck_id)),
            ("PAUSE", lambda *_: app.engine.pause(deck_id)),
        ):
            controls.add_widget(app.button(title, action))
        self.add_widget(controls)

        self.add_widget(app.label("VOLUME", 11))
        vol = Slider(min=0, max=1, value=1)
        vol.bind(value=lambda _, v: app.engine.set_deck_gain(deck_id, v))
        self.add_widget(vol)

        self.add_widget(app.label("EQ  ·  LOW / MID / HIGH", 11))
        eqs = GridLayout(cols=3, spacing=dp(4), size_hint_y=None, height=dp(52))
        self.eq_sliders = []
        for band in range(3):
            s = Slider(min=-1, max=1, value=0)
            s.bind(value=lambda _, v, b=band: app.engine.set_eq(deck_id, b, v))
            self.eq_sliders.append(s)
            eqs.add_widget(s)
        self.add_widget(eqs)


class MusicStudio(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10), spacing=dp(7), **kwargs)
        self.engine = DJEngine()
        self.music_dir = self.default_music_dir()
        self.tracks = []
        self.remote_tracks = []
        self.source_mode = "LOCAL"
        self.deck_panels = {}

        self.add_widget(self.label("MYPROJECT 3.0  //  DJ STUDIO", 22, (1, .18, .23, 1)))
        self.add_widget(self.label("HYBRID AUDIO ENGINE  ·  TWO DECKS", 11, (.7, .7, .7, 1)))

        decks = GridLayout(cols=2, spacing=dp(7), size_hint_y=None, height=dp(330))
        for deck_id in (0, 1):
            panel = DeckPanel(self, deck_id)
            self.deck_panels[deck_id] = panel
            decks.add_widget(panel)
        self.add_widget(decks)

        self.add_widget(self.label("CROSSFADER", 12))
        self.crossfader = Slider(min=0, max=1, value=.5, size_hint_y=None, height=dp(34))
        self.crossfader.bind(value=lambda _, v: self.engine.set_crossfade(v))
        self.add_widget(self.crossfader)

        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.search = TextInput(hint_text="Search your music library…", multiline=False)
        self.search.bind(text=self.on_search_text)
        row.add_widget(self.search)
        row.add_widget(self.button("SCAN", lambda *_: self.refresh_library()))
        self.add_widget(row)

        source_tabs = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        source_tabs.add_widget(self.button("LOCAL FILES", lambda *_: self.set_source("LOCAL")))
        source_tabs.add_widget(self.button("ONLINE CATALOGUE", lambda *_: self.set_source("ONLINE")))
        self.add_widget(source_tabs)

        self.client_id = TextInput(hint_text="Jamendo client ID (required for online search)",
                                   multiline=False, size_hint_y=None, height=dp(40))
        self.add_widget(self.client_id)
        self.online_hint = self.label("Online catalogue: Jamendo independent-music catalogue", 10, (.7, .7, .7, 1))
        self.add_widget(self.online_hint)
        self.online_search_button = self.button("SEARCH ONLINE", self.search_online)
        self.add_widget(self.online_search_button)

        self.song_scroll = ScrollView()
        self.song_list = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.song_list.bind(minimum_height=self.song_list.setter("height"))
        self.song_scroll.add_widget(self.song_list)
        self.add_widget(self.song_scroll)

        self.status = self.label("READY  ·  Add audio files to your Music folder", 10, (.9, .3, .3, 1))
        self.add_widget(self.status)
        self.refresh_library()
        Clock.schedule_interval(self.update_decks, .25)

    def default_music_dir(self):
        if platform == "android":
            return "/storage/emulated/0/Music"
        return os.path.join(App.get_running_app().user_data_dir, "Music")

    def label(self, text, size=14, color=(1, 1, 1, 1)):
        return Label(text=text, font_size=dp(size), color=color,
                     size_hint_y=None, height=dp(max(24, size * 1.8)))

    def button(self, text, callback):
        b = Button(text=text, size_hint_y=None, height=dp(40),
                   background_normal="", background_color=(.35, .035, .07, 1))
        b.bind(on_release=callback)
        return b

    def set_source(self, source):
        self.source_mode = source
        self.render_tracks()
        self.status.text = "LOCAL MUSIC LIBRARY" if source == "LOCAL" else "ONLINE CATALOGUE · Jamendo"

    def on_search_text(self, _instance, _query):
        if self.source_mode == "LOCAL":
            self.render_tracks()

    def refresh_library(self):
        self.tracks = scan_music(self.music_dir, AUDIO_EXTENSIONS)
        self.render_tracks()

    def render_tracks(self):
        self.song_list.clear_widgets()
        if self.source_mode == "ONLINE":
            if not self.remote_tracks:
                self.song_list.add_widget(self.label("Search the online catalogue to see available tracks.", 12))
                return
            for track in self.remote_tracks:
                title_text = f"{track.get('name', 'Unknown')} — {track.get('artist_name', 'Unknown artist')}"
                row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(4))
                row.add_widget(Label(text=title_text, halign="left", shorten=True, shorten_from="right"))
                row.add_widget(self.button("A", lambda _, t=track: self.load_online_track(0, t)))
                row.add_widget(self.button("B", lambda _, t=track: self.load_online_track(1, t)))
                self.song_list.add_widget(row)
            return
        q = (self.search.text if hasattr(self, "search") else "").lower()
        matches = [p for p in self.tracks if q in os.path.basename(p).lower()]
        if not matches:
            self.song_list.add_widget(self.label("No matching audio files found.", 12))
            return
        for path in matches:
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(4))
            title = Label(text=os.path.basename(path), halign="left", shorten=True, shorten_from="right")
            row.add_widget(title)
            row.add_widget(self.button("A", lambda _, p=path: self.load_track(0, p)))
            row.add_widget(self.button("B", lambda _, p=path: self.load_track(1, p)))
            self.song_list.add_widget(row)

    def filter_tracks(self, _instance, query):
        self.render_tracks()

    def search_online(self, *_):
        query = self.search.text.strip()
        client_id = self.client_id.text.strip()
        if not query:
            self.status.text = "ENTER A TRACK, ARTIST OR GENRE TO SEARCH"
            return
        if not client_id:
            self.status.text = "ADD YOUR JAMENDO CLIENT ID FIRST"
            return
        self.source_mode = "ONLINE"
        self.status.text = "SEARCHING ONLINE CATALOGUE…"
        def worker():
            try:
                results = search_tracks(query, client_id)
                Clock.schedule_once(lambda _dt: self.show_online_results(results), 0)
            except Exception as exc:
                message = str(exc)
                Clock.schedule_once(lambda _dt: setattr(self.status, "text", f"ONLINE SEARCH ERROR: {message}"), 0)
        threading.Thread(target=worker, daemon=True).start()

    def show_online_results(self, results):
        self.remote_tracks = results
        self.render_tracks()
        self.status.text = f"ONLINE RESULTS: {len(results)} TRACK(S)"

    def load_online_track(self, deck_id, track):
        self.status.text = "CONNECTING TO ONLINE TRACK…"
        client_id = self.client_id.text.strip()
        def worker():
            try:
                stream_url = resolve_stream_url(track.get("id"), client_id)
                def finish(_dt):
                    try:
                        self.engine.load(deck_id, stream_url)
                        title = f"{track.get('name', 'Track')} — {track.get('artist_name', 'Unknown artist')}"
                        self.deck_panels[deck_id].track_label.text = title
                        self.deck_panels[deck_id].waveform.set_samples([])
                        self.status.text = "ONLINE TRACK LOADED · WAV ANALYSIS NOT AVAILABLE FOR STREAMS"
                    except Exception as exc:
                        self.status.text = f"STREAM LOAD ERROR: {exc}"
                Clock.schedule_once(finish, 0)
            except Exception as exc:
                message = str(exc)
                Clock.schedule_once(lambda _dt: setattr(self.status, "text", f"STREAM ERROR: {message}"), 0)
        threading.Thread(target=worker, daemon=True).start()

    def open_picker(self, deck_id):
        chooser = FileChooserListView(path=self.music_dir, filters=["*.mp3", "*.wav", "*.ogg", "*.m4a", "*.aac", "*.flac"])
        content = BoxLayout(orientation="vertical", spacing=dp(5))
        content.add_widget(chooser)
        actions = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(5))
        popup = Popup(title=f"Load into Deck {'A' if deck_id == 0 else 'B'}",
                      content=content, size_hint=(.95, .9))
        actions.add_widget(self.button("CANCEL", lambda *_: popup.dismiss()))
        actions.add_widget(self.button("LOAD SELECTED", lambda *_: (
            self.load_track(deck_id, chooser.selection[0]) if chooser.selection else None,
            popup.dismiss()
        )))
        content.add_widget(actions)
        popup.open()

    def load_track(self, deck_id, path):
        if not os.path.isfile(path):
            self.status.text = "FILE NOT FOUND"
            return
        try:
            self.engine.load(deck_id, path)
            self.deck_panels[deck_id].track_label.text = os.path.basename(path)
            self.status.text = f"Loaded deck {'A' if deck_id == 0 else 'B'}"
            if path.lower().endswith(".wav"):
                result = analyze_wav(path)
                self.deck_panels[deck_id].waveform.set_samples(result["waveform"])
                bpm = result["bpm"]
                self.status.text = f"Loaded · estimated BPM: {bpm:.1f}" if bpm else "Loaded · BPM unavailable"
            else:
                self.deck_panels[deck_id].waveform.set_samples([])
                self.status.text = "Loaded · waveform/BPM analysis currently supports PCM WAV"
        except Exception as exc:
            self.status.text = f"LOAD ERROR: {exc}"

    def update_decks(self, _dt):
        for deck_id, panel in self.deck_panels.items():
            try:
                pos = self.engine.position(deck_id) // 1000
                dur = self.engine.duration(deck_id) // 1000
                panel.time_label.text = f"{pos // 60:02d}:{pos % 60:02d} / {dur // 60:02d}:{dur % 60:02d}"
            except Exception:
                pass

    def on_parent(self, *_):
        pass

    def shutdown(self):
        self.engine.release()


class MyProjectApp(App):
    def build(self):
        self.title = "MyProject DJ Studio"
        self.studio = MusicStudio()
        if platform == "android":
            try:
                from android.permissions import request_permissions, Permission
                request_permissions([
                    Permission.READ_MEDIA_AUDIO,
                    Permission.READ_EXTERNAL_STORAGE
                ])
            except Exception:
                pass
        return self.studio

    def on_stop(self):
        if hasattr(self, "studio"):
            self.studio.shutdown()


if __name__ == "__main__":
    MyProjectApp().run()
