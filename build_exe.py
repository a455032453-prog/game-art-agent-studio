r"""
一键打包成独立零端口 Windows EXE：
python build_exe.py
输出路径：当前目录下的 游戏角色美术工作台.exe
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST_EXE = ROOT / "dist" / "游戏角色美术工作台.exe"
TARGET_EXE = ROOT / "游戏角色美术工作台.exe"


def build():
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        "--name",
        "游戏角色美术工作台",
        "--add-data",
        f"{ROOT / 'ui'};ui",
        "--hidden-import",
        "webview.platforms.edgechromium",
        "--hidden-import",
        "webview.platforms.winforms",
        "--hidden-import",
        "clr",
        "--hidden-import",
        "pythonnet",
        "--hidden-import",
        "cv2",
        "--hidden-import",
        "numpy",
        "--hidden-import",
        "PIL",
        "--hidden-import",
        "PIL.Image",
        str(ROOT / "main.py"),
    ]
    print("Running PyInstaller:", " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    if DIST_EXE.exists():
        shutil.copy2(DIST_EXE, TARGET_EXE)
        print(f"\nSUCCESS! EXE ready at: {TARGET_EXE} ({TARGET_EXE.stat().st_size / (1024*1024):.1f} MB)")
        # Clean temporary PyInstaller build artifacts to keep folder clean
        shutil.rmtree(ROOT / "build", ignore_errors=True)
        shutil.rmtree(ROOT / "dist", ignore_errors=True)
        spec_file = ROOT / "游戏角色美术工作台.spec"
        if spec_file.exists():
            spec_file.unlink()
    else:
        raise FileNotFoundError(f"Expected EXE not found: {DIST_EXE}")


if __name__ == "__main__":
    build()
