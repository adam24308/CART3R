"""Python bridge to the native Android two-deck engine."""
from kivy.utils import platform

class DJEngine:
    def __init__(self):
        self.native = None
        if platform == "android":
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            NativeEngine = autoclass("com.carterdj.audio.DJAudioEngine")
            self.native = NativeEngine(PythonActivity.mActivity)
        else:
            raise RuntimeError(
                "The native DJ engine runs on Android. Build and test this project on an Android device."
            )

    def _check(self):
        if self.native is None:
            raise RuntimeError("Native Android audio engine unavailable")

    def load(self, deck, path):
        self._check()
        self.native.load(int(deck), str(path))

    def play(self, deck):
        self._check()
        self.native.play(int(deck))

    def pause(self, deck):
        self._check()
        self.native.pause(int(deck))

    def stop(self, deck):
        self._check()
        self.native.stop(int(deck))

    def set_deck_gain(self, deck, value):
        self._check()
        self.native.setDeckGain(int(deck), float(value))

    def set_eq(self, deck, band, value):
        self._check()
        self.native.setEq(int(deck), int(band), float(value))

    def set_crossfade(self, value):
        self._check()
        self.native.setCrossfade(float(value))

    def position(self, deck):
        self._check()
        return int(self.native.position(int(deck)))

    def duration(self, deck):
        self._check()
        return int(self.native.duration(int(deck)))

    def release(self):
        if self.native is not None:
            self.native.release()
