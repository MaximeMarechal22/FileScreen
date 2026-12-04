"""Gel de FileScreen en exécutable Windows (cx_Freeze).

Utilisé par build.ps1 :  python setup_freeze.py build_exe
Résultat : dist/FileScreen/FileScreen.exe (+ lib/, DLL Python…)

cx_Freeze est utilisé plutôt que PyInstaller : le lanceur PyInstaller est
régulièrement mis en quarantaine par Windows Defender (faux positif), ce qui
supprimait l'exécutable dès sa création.
"""
import re
from pathlib import Path

from cx_Freeze import Executable, setup

ROOT = Path(__file__).resolve().parent
VERSION = re.search(r'^APP_VERSION = "([^"]+)"',
                    (ROOT / "config.py").read_text(encoding="utf-8"), re.M).group(1)

setup(
    name="FileScreen",
    version=VERSION,
    description="FileScreen - overlay Discord",
    options={
        "build_exe": {
            "build_exe": str(ROOT / "dist" / "FileScreen"),
            # modules importés dynamiquement (chargement différé) + paquets internes de l'appli
            # (ui est importé après le splash, une fois les bibliothèques lourdes chargées)
            "packages": [
                "customtkinter", "discord", "aiohttp", "PIL", "pygame", "cv2",
                "numpy", "static_ffmpeg", "pystray", "requests", "certifi", "tkinter",
                # token dans le Gestionnaire d'identifiants Windows : keyring charge son backend
                # (keyring.backends.Windows -> win32ctypes) et ses utilitaires jaraco dynamiquement
                "keyring", "keyring.backends", "win32ctypes", "jaraco", "more_itertools",
                # paquets de FileScreen (découpage de main.py)
                "bot", "overlay", "ui", "updater",
            ],
            # import optionnel (try/except) -> cx_Freeze ne le détecte pas tout seul
            "includes": ["config", "commands", "libs", "theme"]
                        + (["_brand_defaults"] if (ROOT / "_brand_defaults.py").exists() else []),
            "include_msvcr": True,
        }
    },
    executables=[
        Executable(
            str(ROOT / "main.py"),
            base="gui",
            target_name="FileScreen.exe",
            icon=str(ROOT / "assets" / "filescreen.ico"),
        )
    ],
)
