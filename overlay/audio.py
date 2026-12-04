"""Sons : annonce et arrêt de tous les sons."""

from config import log
from libs import _PYGAME_OK, pygame


# ── son d'annonce ──────────────────────────────────────────────────────────
_announce_sound_cache = {}

def _play_announce_sound(volume_pct):
    if not _PYGAME_OK: return
    try:
        key = round(volume_pct)
        if key in _announce_sound_cache:          # [PERF] hit rapide sans import
            _announce_sound_cache[key].play()
            return
        import numpy as np
        sr = 44100; dur = 0.18; freq = 880
        t    = np.linspace(0, dur, int(sr * dur), endpoint=False)
        wave = (np.sin(2 * np.pi * freq * t) * 32767).astype(np.int16)
        wave = (wave * np.linspace(1.0, 0.0, len(wave))).astype(np.int16)
        stereo = np.column_stack([wave, wave])
        snd = pygame.sndarray.make_sound(stereo)
        snd.set_volume(max(0.0, min(1.0, volume_pct / 100)))
        _announce_sound_cache[key] = snd
        _announce_sound_cache[key].play()
    except Exception as e:
        log(f"[SON] bip error: {e}")

def stop_all_sounds():
    if _PYGAME_OK:
        try: pygame.mixer.stop()
        except Exception: pass
        try: pygame.mixer.music.stop()
        except Exception: pass
