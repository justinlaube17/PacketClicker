"""Erstellt das native Spiel und startet die fertige Datei mit dem Pakettest."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent


def build():
    os.chdir(ROOT)
    args = [
        "--name=PacketClicker",
        "--noconfirm",
        "--log-level=WARN",
        "--specpath=build",
        "--exclude-module=cv2",
        "--exclude-module=numpy",
    ]
    if sys.platform in ("win32", "darwin"):
        args += ["--windowed", f"--icon={ROOT / 'assets' / 'packet.png'}"]
    if sys.platform != "darwin":
        args += ["--onefile"]
    for name in (
        "bgm.ogg",
        "Packet_Clicker.mp3",
        "DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf",
        "FONT_LICENSE.txt",
        "ARTWORK.md",
        "assets",
    ):
        dest = "assets" if name == "assets" else "."
        args += ["--add-data", f"{ROOT / name}{os.pathsep}{dest}"]
    PyInstaller.__main__.run([*args, str(ROOT / "packet_clicker.py")])

    binary = (
        ROOT
        / "dist"
        / {
            "win32": "PacketClicker.exe",
            "darwin": "PacketClicker.app/Contents/MacOS/PacketClicker",
        }.get(sys.platform, "PacketClicker")
    )
    # Aus einem leeren Ordner starten, damit fehlende Ressourcen sofort auffallen.
    with tempfile.TemporaryDirectory(prefix="packet-build-") as workdir:
        subprocess.run([str(binary), "--smoke-test"], cwd=workdir, check=True, timeout=90)
    print(f"Pakettest bestanden · {binary}")


if __name__ == "__main__":
    build()
