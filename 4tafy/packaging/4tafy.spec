# -*- mode: python ; coding: utf-8 -*-
"""Recette PyInstaller de 4tafy.exe (dossier « onedir » : démarrage rapide, rien à décompresser).

Ne pas lancer à la main : utiliser packaging/build_exe.bat (ou python packaging/build.py).
"""
import os
import re

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

# tout le code de 4tafy, plugins intégrés compris (leurs imports sont ainsi inclus dans l'exe)
hidden = collect_submodules("fourtafy")
hidden += collect_submodules("yt_dlp")
hidden += collect_submodules("yt_dlp_ejs")   # scripts JavaScript de YouTube (résolution des signatures)
hidden += ["truststore", "certifi", "lameenc", "soundfile", "mutagen", "curl_cffi", "scipy.ndimage",
           "scipy.signal", "http.server", "fractions", "mimetypes", "secrets", "qrcode", "qrcode.main", "qrcode.image.pure"]

# les plugins intégrés sont aussi chargés depuis leurs fichiers .py (comme ceux de l'utilisateur)
datas = [(os.path.join(ROOT, "fourtafy", "plugins_builtin", "*.py"), os.path.join("fourtafy", "plugins_builtin"))]
datas += collect_data_files("certifi")
datas += collect_data_files("yt_dlp")
datas += collect_data_files("yt_dlp_ejs")

a = Analysis(
    [os.path.join(SPECPATH, "entry.py")],
    pathex=[ROOT],
    # moteur JavaScript Deno (packaging/vendor/deno.exe, pas dans git) : yt-dlp en a besoin pour YouTube
    binaries=[(p, ".") for p in [os.path.join(ROOT, "packaging", "vendor", "deno.exe" if os.name == "nt" else "deno")]
              if os.path.exists(p)],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    # bibliothèques parfois installées sur le PC de build mais inutiles à 4tafy (scipy & co les citent en
    # import facultatif) : sans cette liste l'appli passait de ~400 Mo à 1,2 Go
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "PyQt5", "PyQt6", "PySide2", "pandas", "pygame",
              "torch", "torchvision", "torchaudio", "transformers", "tokenizers", "onnxruntime", "tensorflow",
              "jax", "cupy", "dask", "sympy", "sklearn", "numba", "llvmlite", "cv2", "imageio", "imageio_ffmpeg",
              "av", "PIL", "lxml", "bs4", "emoji", "gevent", "zope", "pydantic", "pydantic_core", "notebook",
              "jupyter", "pythonwin", "win32com", "pythoncom",
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQuick", "PySide6.QtQml",
              "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf"],
    noarchive=False,
)
pyz = PYZ(a.pure)

# nom et version de l'appli dans les propriétés de 4tafy.exe (demandés pour la signature du code)
version_info = None
if os.name == "nt":
    from PyInstaller.utils.win32 import versioninfo as vi
    with open(os.path.join(ROOT, "fourtafy", "config.py"), encoding="utf-8") as f:
        ver = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)
    nums = tuple(([int(n) for n in re.findall(r"\d+", ver)] + [0, 0, 0, 0])[:4])
    version_info = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=nums, prodvers=nums),
        kids=[vi.StringFileInfo([vi.StringTable("040C04B0", [
                  vi.StringStruct("CompanyName", "4tafy"), vi.StringStruct("FileDescription", "4tafy"),
                  vi.StringStruct("ProductName", "4tafy"), vi.StringStruct("ProductVersion", ver),
                  vi.StringStruct("FileVersion", ver), vi.StringStruct("OriginalFilename", "4tafy.exe"),
                  vi.StringStruct("LegalCopyright", "© 2026 4tafy, licence MIT")])]),
              vi.VarFileInfo([vi.VarStruct("Translation", [0x040C, 1200])])])
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="4tafy",
    console=False,               # pas de fenêtre de terminal
    icon=os.path.join(SPECPATH, "4tafy.ico"),
    version=version_info,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="4tafy")
