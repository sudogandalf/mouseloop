#!/usr/bin/env bash
# MouseLoop Linux setup: system deps for pynput + Python package + Electron deps
set -e

distro=$(grep -m1 '^ID=' /etc/os-release | cut -d= -f2 | tr -d '"')

echo "==> Installing system dependencies for pynput (distro: $distro)"
case "$distro" in
  ubuntu|debian|pop|linuxmint)
    sudo apt-get update
    sudo apt-get install -y python3 python3-pip python3-tk python3-dev python3-xlib \
      libxtst-dev libxkbcommon-dev libdbus-1-dev
    ;;
  fedora)
    sudo dnf install -y python3 python3-pip python3-tkinter python3-xlib \
      libXtst-devel libxkbcommon-devel dbus-devel
    ;;
  arch|manjaro)
    sudo pacman -S --needed python python-pip tk python-xlib libxtst libxkbcommon dbus
    ;;
  *)
    echo "Unrecognized distro ('$distro'). Install manually: python3, pip, python3-tk, python3-xlib, libxtst, libxkbcommon."
    ;;
esac

echo "==> Installing Python dependencies (pynput)"
if command -v pip3 >/dev/null 2>&1; then
  pip3 install --user pynput || python3 -m pip install --user pynput
else
  python3 -m pip install --user pynput
fi

echo "==> Installing Node dependencies"
npm install

cat <<'EOF'

Setup complete. Start the app with:

  npm start

NOTES:
- Requires an X11 session. pynput cannot control/inject input on Wayland;
  if your session is Wayland, log into an "Xorg" session at the login screen.
- If the app cannot find Python, set MOUSE_REC_PYTHON=/path/to/python3.
EOF
