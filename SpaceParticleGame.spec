# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for Space Particle Hand Game
- 包含 mediapipe 的数据文件和原生库
- 显式包含 anaconda 的 DLL（_ctypes 等需要的）
"""
import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

# === MediaPipe 数据和库 ===
mp_datas = collect_data_files('mediapipe')
mp_binaries = collect_dynamic_libs('mediapipe')
mp_hidden = collect_submodules('mediapipe')
# 显式加入 solutions 子模块（lazy-load 容易被遗漏）
mp_hidden += [
    'mediapipe.python',
    'mediapipe.python.solutions',
    'mediapipe.python.solutions.hands',
    'mediapipe.python.solutions.hands_connections',
    'mediapipe.python.solutions.drawing_utils',
    'mediapipe.python.solutions.drawing_styles',
    'mediapipe.python._framework_bindings',
    'mediapipe.python.solution_base',
]

# === 收集 anaconda 的关键 DLL（_ctypes / lzma / bz2 需要）===
candidates = [
    r"D:\anaconda\Library\bin",
    r"D:\anaconda3\Library\bin",
    r"C:\anaconda\Library\bin",
    r"C:\anaconda3\Library\bin",
    r"C:\ProgramData\anaconda3\Library\bin",
    r"C:\ProgramData\Anaconda3\Library\bin",
    os.path.expanduser(r"~\anaconda3\Library\bin"),
    os.path.expanduser(r"~\Anaconda3\Library\bin"),
]

dll_files = ['ffi.dll', 'liblzma.dll', 'libbz2.dll', 'libcrypto-3-x64.dll', 'libssl-3-x64.dll']
extra_binaries = []
anaconda_bin = None
for path in candidates:
    if os.path.isdir(path):
        anaconda_bin = path
        break

if anaconda_bin:
    for dll in dll_files:
        full_path = os.path.join(anaconda_bin, dll)
        if os.path.isfile(full_path):
            extra_binaries.append((full_path, '.'))
    print(f"[spec] anaconda DLLs from: {anaconda_bin}, found: {[b[0] for b in extra_binaries]}")
else:
    print("[spec] WARNING: anaconda not found, _ctypes DLLs may be missing")


a = Analysis(
    ['space_hand_game.py'],
    pathex=[],
    binaries=mp_binaries + extra_binaries,
    datas=mp_datas,
    hiddenimports=mp_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'IPython', 'jupyter', 'notebook', 'pytest', 'torch', 'tensorflow'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SpaceParticleGame',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
