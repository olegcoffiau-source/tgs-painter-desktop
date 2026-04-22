#!/usr/bin/env bash
# Cross-compile TGS Painter to a Windows PE `.exe` via Wine + Windows Python + PyInstaller.
#
# Prerequisites on the host:
#   - wine, wine64 (Ubuntu: `sudo apt install wine64`)
#   - network access to download python-3.11.x-amd64.exe
#
# Produces: dist/TGSPainter.exe

set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"

WINEPREFIX="${WINEPREFIX:-$HOME/.wine-tgs}"
WINEARCH="${WINEARCH:-win64}"
PY_VER="${PY_VER:-3.11.9}"
PY_INSTALLER="${PY_INSTALLER:-$HOME/winepy/py311.exe}"

export WINEPREFIX WINEARCH
export WINEDLLOVERRIDES="mscoree,mshtml="
export DISPLAY="${DISPLAY:-}"  # headless ok

mkdir -p "$(dirname "$PY_INSTALLER")"

if [[ ! -x "$PY_INSTALLER" ]]; then
  echo "[build] downloading Windows Python $PY_VER"
  wget -q "https://www.python.org/ftp/python/${PY_VER}/python-${PY_VER}-amd64.exe" -O "$PY_INSTALLER"
fi

if [[ ! -d "$WINEPREFIX/drive_c/python311" ]]; then
  echo "[build] initializing wine prefix at $WINEPREFIX"
  wine wineboot -i >/dev/null 2>&1 || true
  echo "[build] installing Windows Python 3.11 silently"
  wine "$PY_INSTALLER" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0 \
    TargetDir=C:\\python311 Include_launcher=0 || {
      echo "[build] installer failed — retrying with user install"
      wine "$PY_INSTALLER" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 \
        TargetDir=C:\\python311 Include_launcher=0
    }
fi

WINPY="wine $WINEPREFIX/drive_c/python311/python.exe"

echo "[build] upgrading pip in wine"
$WINPY -m pip install --quiet --upgrade pip setuptools wheel

echo "[build] installing requirements inside wine"
$WINPY -m pip install --quiet -r requirements.txt

echo "[build] invoking pyinstaller"
$WINPY -m PyInstaller --noconfirm --clean app.spec

echo "[build] done: dist/TGSPainter.exe"
ls -la dist/ || true
