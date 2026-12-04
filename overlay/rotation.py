"""Rotation des écrans (!vertical, !envers, !horizontal, !rotation)."""

import sys
import threading
import re
import atexit as _atexit

from config import log


# ══════════════════════════════════════════════════════════════════════════════
#  ROTATION DES ÉCRANS  (!vertical  !envers  !horizontal  !rotation 90|180|270)
#  Garde-fous : option à activer par chaque utilisateur (désactivée par défaut),
#  retour automatique (10 s, 30 s avec !long), retour à la fermeture de l'app,
#  changement « dynamique » jamais enregistré (un redémarrage remet tout droit).
# ══════════════════════════════════════════════════════════════════════════════
SCREEN_ROTATION_S      = 10
SCREEN_ROTATION_LONG_S = 30
_ROT_RE = re.compile(r'(?<!\S)!(vertical|envers|horizontal|rotation\s*(0|90|180|270))(?![\w-])', re.I)
_rotation_state = {"orig": None, "timer": None}
_rotation_lock  = threading.Lock()

if sys.platform == "win32":
    import ctypes as _ct
    from ctypes import wintypes as _wt

    class _DEVMODEW(_ct.Structure):
        _fields_ = [
            ("dmDeviceName", _wt.WCHAR * 32), ("dmSpecVersion", _wt.WORD),
            ("dmDriverVersion", _wt.WORD), ("dmSize", _wt.WORD), ("dmDriverExtra", _wt.WORD),
            ("dmFields", _wt.DWORD), ("dmPositionX", _wt.LONG), ("dmPositionY", _wt.LONG),
            ("dmDisplayOrientation", _wt.DWORD), ("dmDisplayFixedOutput", _wt.DWORD),
            ("dmColor", _wt.SHORT), ("dmDuplex", _wt.SHORT), ("dmYResolution", _wt.SHORT),
            ("dmTTOption", _wt.SHORT), ("dmCollate", _wt.SHORT), ("dmFormName", _wt.WCHAR * 32),
            ("dmLogPixels", _wt.WORD), ("dmBitsPerPel", _wt.DWORD), ("dmPelsWidth", _wt.DWORD),
            ("dmPelsHeight", _wt.DWORD), ("dmDisplayFlags", _wt.DWORD),
            ("dmDisplayFrequency", _wt.DWORD), ("dmICMMethod", _wt.DWORD),
            ("dmICMIntent", _wt.DWORD), ("dmMediaType", _wt.DWORD), ("dmDitherType", _wt.DWORD),
            ("dmReserved1", _wt.DWORD), ("dmReserved2", _wt.DWORD),
            ("dmPanningWidth", _wt.DWORD), ("dmPanningHeight", _wt.DWORD),
        ]

    class _DISPLAY_DEVICEW(_ct.Structure):
        _fields_ = [("cb", _wt.DWORD), ("DeviceName", _wt.WCHAR * 32),
                    ("DeviceString", _wt.WCHAR * 128), ("StateFlags", _wt.DWORD),
                    ("DeviceID", _wt.WCHAR * 128), ("DeviceKey", _wt.WCHAR * 128)]

def _display_devices():
    """Noms des écrans branchés au bureau (\\\\.\\DISPLAY1…)."""
    out, i = [], 0
    while True:
        dd = _DISPLAY_DEVICEW(); dd.cb = _ct.sizeof(dd)
        if not _ct.windll.user32.EnumDisplayDevicesW(None, i, _ct.byref(dd), 0):
            break
        if dd.StateFlags & 0x1:            # DISPLAY_DEVICE_ATTACHED_TO_DESKTOP
            out.append(dd.DeviceName)
        i += 1
    return out

def _current_mode(name):
    dm = _DEVMODEW(); dm.dmSize = _ct.sizeof(dm)
    if not _ct.windll.user32.EnumDisplaySettingsW(name, -1, _ct.byref(dm)):  # ENUM_CURRENT_SETTINGS
        raise OSError(f"mode d'affichage illisible pour {name}")
    return dm

# Champs DEVMODE : orientation | largeur | hauteur | position
_DM_POSITION = 0x20; _DM_ORIENT = 0x80; _DM_W = 0x80000; _DM_H = 0x100000
_CDS_TEST = 2   # vérifie sans appliquer ; 0 = changement dynamique NON enregistré

def _set_orientation(name, orient, test=False):
    """orient : 0 = normal, 1 = 90°, 2 = 180°, 3 = 270°. True si accepté."""
    dm = _current_mode(name)
    if (dm.dmDisplayOrientation % 2) != (orient % 2):
        dm.dmPelsWidth, dm.dmPelsHeight = dm.dmPelsHeight, dm.dmPelsWidth
    dm.dmDisplayOrientation = orient
    dm.dmFields = _DM_ORIENT | _DM_W | _DM_H
    res = _ct.windll.user32.ChangeDisplaySettingsExW(name, _ct.byref(dm), None, _CDS_TEST if test else 0, None)
    return res == 0                            # DISP_CHANGE_SUCCESSFUL

def _apply_mode(name, dm):
    """Réapplique un DEVMODE complet (orientation + résolution + position), dynamiquement."""
    dm.dmFields = _DM_ORIENT | _DM_W | _DM_H | _DM_POSITION
    _ct.windll.user32.ChangeDisplaySettingsExW(name, _ct.byref(dm), None, 0, None)

def parse_rotation(text):
    """Angle demandé par le message (0, 90, 180, 270) ou None."""
    m = _ROT_RE.search(text or "")
    if not m:
        return None
    word = m.group(1).lower()
    if word == "vertical":   return 90
    if word == "envers":     return 180
    if word == "horizontal": return 0
    return int(m.group(2))

def restore_screens():
    """Remet chaque écran dans son orientation d'origine."""
    with _rotation_lock:
        t = _rotation_state["timer"]
        if t is not None:
            t.cancel()
        _rotation_state["timer"] = None
        orig, _rotation_state["orig"] = _rotation_state["orig"], None
    if not orig:
        return False
    for name, dm in orig.items():
        try:
            _apply_mode(name, dm)    # mode complet : orientation + résolution + position
        except Exception as e:
            log(f"[ECRAN] Restauration impossible ({name}) : {e}")
    log("[ECRAN] Orientation d'origine rétablie")
    return True

def rotate_screens(angle, seconds=SCREEN_ROTATION_S):
    """Tourne tous les écrans de `angle` degrés, puis les rétablit après `seconds`."""
    if sys.platform != "win32":
        return []
    if angle == 0:
        restore_screens()
        return []
    orient = {90: 1, 180: 2, 270: 3}[angle]
    seconds = max(1, min(int(seconds), SCREEN_ROTATION_LONG_S))
    with _rotation_lock:
        devs = _display_devices()
        if _rotation_state["orig"] is None:      # mémorise le mode COMPLET avant la 1re rotation
            _rotation_state["orig"] = {d: _current_mode(d) for d in devs}
        done = []
        for d in devs:
            try:
                if _set_orientation(d, orient):
                    done.append(d)
            except Exception as e:
                log(f"[ECRAN] Rotation impossible ({d}) : {e}")
        if _rotation_state["timer"] is not None:
            _rotation_state["timer"].cancel()
        t = threading.Timer(seconds, restore_screens); t.daemon = True; t.start()
        _rotation_state["timer"] = t
    log(f"[ECRAN] Rotation {angle}° pour {seconds}s sur {len(done)} écran(s)")
    return done


_atexit.register(restore_screens)   # jamais d'écran laissé tourné à la fermeture

def build_rotation_message(angle, target="", long=False, sender=""):
    word = {90: "!vertical", 180: "!envers", 0: "!horizontal"}.get(angle, f"!rotation {angle}")
    parts = ["@" + t.strip().lstrip("@") for t in re.split(r"[\s,;]+", target or "") if t.strip().lstrip("@")]
    parts.append(word)
    if long and angle:
        parts.append("!long")
    return f"{' '.join(parts)}\n-# 🎞 {(sender or 'Quelqu’un').strip()[:40]} via FileScreen"
