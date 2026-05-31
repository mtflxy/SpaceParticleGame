# PyInstaller hook for mediapipe
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

datas = collect_data_files('mediapipe')
binaries = collect_dynamic_libs('mediapipe')
