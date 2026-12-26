# MouseLoop (Linux) 🖱️🔁

Linux port of MouseLoop — record, replay, and loop mouse movements. Electron desktop app with a Python backend.

## Prerequisites

- Node.js (LTS) and npm
- Python 3.10+
- **X11 session** (pynput cannot inject input on Wayland — select the Xorg session at your login screen)

## Setup

```bash
git clone https://github.com/<you>/mouseloop-linux.git
cd mouseloop-linux
chmod +x scripts/setup-linux.sh
./scripts/setup-linux.sh
```

The script installs the system libraries pynput needs on Debian/Ubuntu, Fedora, or Arch, installs pynput, and runs `npm install`. For other distros, install manually: `python3`, `pip`, `python3-tk`, `python3-xlib`, and the X11 `libxtst` / `libxkbcommon` development libraries.

## Run

```bash
npm start
```

## Usage

1. Click **● Record**, move/click/scroll the mouse and type on the keyboard, then click **■ Stop Recording**.
2. Set a repeat count (0 = infinite loop) and an optional speed multiplier.
3. Click **▶ Play**. Use **■ Stop** to cancel.

## How it works

- `main.js` spawns `recorder.py` (resolved to `/usr/bin/python3`, or set `MOUSE_REC_PYTHON`) and exchanges line-delimited JSON over stdio.
- `recorder.py` captures mouse events and keyboard events with pynput and replays them on one shared timeline with the original timing, scaled by the speed multiplier.
- The renderer talks to the main process through a `preload.js` context bridge (contextIsolation enabled, no nodeIntegration).

## Troubleshooting

- **"Failed to import pynput" or listener errors** — ensure you are on X11 (`echo $XDG_SESSION_TYPE` should say `x11`) and that the system deps from the setup script are installed.
- **Playback does nothing** — some desktop environments block synthetic input; run from a terminal and check the app's log pane for `[py:err]` lines.
