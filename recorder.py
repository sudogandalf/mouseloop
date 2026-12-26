#!/usr/bin/env python3
"""Mouse movement recorder/player backend for the Electron app.

Protocol: line-delimited JSON on stdin, line-delimited JSON on stdout.
Commands:
  {"cmd": "record"}     -> starts recording (mouse moves, clicks, scrolls, keys)
  {"cmd": "stop"}       -> stops recording, keeps events in memory
  {"cmd": "play", "repeat": N, "speed": 1.0}
                          -> replays the recording N times (N=0 means forever)
  {"cmd": "save", "path": "..."}   -> writes events to a JSON file
  {"cmd": "load", "path": "..."}   -> loads events from a JSON file
  {"cmd": "quit"}       -> exits

Emits:
  {"event": "recording", "count": n}
  {"event": "recorded", "count": n, "duration_ms": d}
  {"event": "playing", "repeat": n, "iteration": i}
  {"event": "done", "iterations": n}
  {"event": "error", "message": "..."}
  {"event": "log", "message": "..."}
"""

import json
import sys
import time
import threading

from pynput import mouse, keyboard
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, KeyCode, Controller as KeyboardController

# Canonical pynput Key attribute names (serialized key.event values).
SPECIAL_KEYS = [k for k in dir(Key) if not k.startswith('_')]


class Recorder:
    def __init__(self):
        self.events = []          # [{t, type, ...}]
        self.start_time = 0.0
        self.recording = False
        self.player = None
        self.mouse_controller = MouseController()
        self.keyboard_controller = KeyboardController()
        self.mouse_listener = None
        self.keyboard_listener = None

    # ---------- output helpers ----------

    def emit(self, obj):
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()

    # ---------- recording ----------

    def start_recording(self):
        if self.recording:
            self.emit({"event": "log", "message": "Already recording"})
            return
        self.events = []
        self.start_time = time.perf_counter()
        self.recording = True
        self.mouse_listener = mouse.Listener(
            on_move=self._on_move,
            on_click=self._on_click,
            on_scroll=self._on_scroll,
        )
        self.mouse_listener.start()
        self.keyboard_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self.keyboard_listener.start()
        self.emit({"event": "recording", "count": 0})

    def _now(self):
        return round((time.perf_counter() - self.start_time) * 1000, 2)

    def _on_move(self, x, y):
        if self.recording:
            self.events.append({"t": self._now(), "type": "move", "x": x, "y": y})

    def _on_click(self, x, y, button, pressed):
        if self.recording:
            self.events.append({
                "t": self._now(),
                "type": "click",
                "x": x, "y": y,
                "button": button.name,
                "pressed": pressed,
            })

    def _on_scroll(self, x, y, dx, dy):
        if self.recording:
            self.events.append({
                "t": self._now(),
                "type": "scroll",
                "x": x, "y": y,
                "dx": dx, "dy": dy,
            })

    # ---------- keyboard recording ----------

    @staticmethod
    def _serialize_key(key):
        """Map a pynput key to a JSON-serializable descriptor."""
        if isinstance(key, KeyCode):
            if key.vk is not None and key.char is None:
                return {"kind": "vk", "vk": key.vk}
            return {"kind": "char", "char": key.char or ""}
        return {"kind": "special", "name": key.name}

    def _on_key_press(self, key):
        if self.recording:
            self.events.append({
                "t": self._now(),
                "type": "key",
                "action": "press",
                "key": self._serialize_key(key),
            })

    def _on_key_release(self, key):
        if self.recording:
            self.events.append({
                "t": self._now(),
                "type": "key",
                "action": "release",
                "key": self._serialize_key(key),
            })

    def stop_recording(self):
        if not self.recording:
            self.emit({"event": "log", "message": "Not recording"})
            return
        self.recording = False
        if self.mouse_listener:
            self.mouse_listener.stop()
            self.mouse_listener = None
        if self.keyboard_listener:
            self.keyboard_listener.stop()
            self.keyboard_listener = None
        # compress consecutive moves: keep the last move before a gap
        duration = self.events[-1]["t"] if self.events else 0
        self.emit({"event": "recorded", "count": len(self.events),
                   "duration_ms": duration})

    # ---------- playback ----------

    def play(self, repeat=1, speed=1.0):
        if self.recording:
            self.emit({"event": "error", "message": "Stop recording first"})
            return
        if self.player and self.player.is_alive():
            self.emit({"event": "error", "message": "Already playing"})
            return
        if not self.events:
            self.emit({"event": "error", "message": "Nothing recorded yet"})
            return
        self.player = threading.Thread(
            target=self._play_thread, args=(repeat, speed), daemon=True)
        self.player.start()

    def _play_thread(self, repeat, speed):
        try:
            speed = max(0.1, float(speed))
            repeat = int(repeat)
            iterations_done = 0
            iteration = 0
            while repeat == 0 or iteration < repeat:
                self.emit({"event": "playing",
                           "repeat": repeat, "iteration": iteration + 1})
                self._play_once(speed)
                iterations_done += 1
                iteration += 1
            self.emit({"event": "done", "iterations": iterations_done})
        except Exception as exc:  # pragma: no cover
            self.emit({"event": "error", "message": str(exc)})

    def _play_once(self, speed):
        mc = self.mouse_controller
        prev_t = 0.0
        for ev in self.events:
            delay = (ev["t"] - prev_t) / speed
            if delay > 0:
                time.sleep(delay / 1000.0)
            prev_t = ev["t"]
            if ev["type"] == "move":
                mc.position = (ev["x"], ev["y"])
            elif ev["type"] == "click":
                mc.position = (ev["x"], ev["y"])
                btn = Button.left if ev["button"] == "left" else (
                    Button.right if ev["button"] == "right" else Button.middle)
                if ev["pressed"]:
                    mc.press(btn)
                else:
                    mc.release(btn)
            elif ev["type"] == "scroll":
                mc.position = (ev["x"], ev["y"])
                mc.scroll(ev["dx"], ev["dy"])
            elif ev["type"] == "key":
                key = self._deserialize_key(ev["key"])
                if key is None:
                    continue
                if ev["action"] == "press":
                    self.keyboard_controller.press(key)
                else:
                    self.keyboard_controller.release(key)

    @staticmethod
    def _deserialize_key(desc):
        """Rebuild a pynput key object from its JSON descriptor."""
        kind = desc.get("kind")
        try:
            if kind == "special":
                name = desc["name"]
                if name in SPECIAL_KEYS:
                    return getattr(Key, name)
                return None  # unknown modifier name in the recording
            if kind == "char":
                return KeyCode.from_char(desc["char"])
            if kind == "vk":
                return KeyCode.from_vk(desc["vk"])
        except Exception:
            return None
        return None

    # ---------- persistence ----------

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"events": self.events}, f)
        self.emit({"event": "log",
                   "message": f"Saved {len(self.events)} events to {path}"})

    def load(self, path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.events = data.get("events", [])
        duration = self.events[-1]["t"] if self.events else 0
        self.emit({"event": "recorded", "count": len(self.events),
                   "duration_ms": duration})


def main():
    rec = Recorder()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            rec.emit({"event": "error", "message": f"Bad JSON: {line}"})
            continue
        cmd = msg.get("cmd")
        if cmd == "record":
            rec.start_recording()
        elif cmd == "stop":
            rec.stop_recording()
        elif cmd == "play":
            rec.play(msg.get("repeat", 1), msg.get("speed", 1.0))
        elif cmd == "save":
            rec.save(msg["path"])
        elif cmd == "load":
            try:
                rec.load(msg["path"])
            except Exception as exc:
                rec.emit({"event": "error", "message": f"Load failed: {exc}"})
        elif cmd == "quit":
            rec.emit({"event": "log", "message": "Bye"})
            return


if __name__ == "__main__":
    main()
