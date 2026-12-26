# MouseLoop 🖱️🔁

Record, replay, and loop mouse movements — an Electron desktop app with a Python backend.

![License](https://img.shields.io/badge/license-MIT-blue)

## Features

- **Record** mouse movements, clicks, and scrolls with millisecond-accurate timing (via [pynput](https://pynput.readthedocs.io/))
- **Playback** with adjustable speed multiplier
- **Repeat** any number of times, or loop forever (repeat = 0)
- **Save / load** recordings as JSON files
- Dark UI with live status and event log

## Prerequisites

- [Node.js](https://nodejs.org) (LTS)
- Python 3.10+ with `pynput`:

  ```
  python -m pip install pynput
  ```

  The app looks for Python at `%LOCALAPPDATA%\Programs\Python\Python313\python.exe` first, then falls back to `python` on PATH (override with the `MOUSE_REC_PYTHON` environment variable).

## Run

```bash
npm install
npm start
```

## Usage

1. Click **● Record**, move/click/scroll the mouse, then click **■ Stop Recording**.
2. Set a repeat count (0 = infinite loop) and an optional speed multiplier.
3. Click **▶ Play**. Use **■ Stop** to cancel (restarts the backend).

## How it works

- `main.js` spawns `recorder.py` and exchanges line-delimited JSON over stdio.
- `recorder.py` captures mouse events with pynput and replays them with original timing (scaled by speed).
- The renderer (`index.html`) talks to the main process through a `preload.js` context bridge (contextIsolation enabled, no nodeIntegration).

## Notes

- Windows-only playback of recorded absolute coordinates across monitors is not resolution-aware — record and play at the same resolution/monitor setup.
