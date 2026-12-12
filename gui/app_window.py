"""GUI layer: modern dark CustomTkinter window.

Layout: gradient header, left panel (input settings, big mic button, waveform,
status), right panel (transcript and activity log).

The GUI never touches the speech library directly. Background threads send
results through a queue, because widgets may only be changed from the main thread.
"""

import math
import queue
import random
import threading
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core import diagnostics, engines
from core.file_transcriber import TranscriptionError, transcribe_file
from core.recognizer import SpeechRecognizer
from utils.file_handler import default_filename, save_text

LANGUAGES = {
    "English (India)": "en-IN",
    "English (US)": "en-US",
    "English (UK)": "en-GB",
    "Hindi": "hi-IN",
}
ENGINES = {
    "Google (internet)": engines.GOOGLE,
    "Vosk (offline)": engines.VOSK_LARGE,
}
DEFAULT_ENGINE = "Google (internet)"
DEFAULT_MIC = "System default"

# palette
BG = "#0e1126"
CARD = "#171b36"
FIELD = "#10132a"
CONTROL = "#232848"
CONTROL_HOVER = "#2e3560"
TEXT = "#e8ebff"
MUTED = "#98a2c8"
ACCENT = "#7c6cff"
ACCENT_HOVER = "#6a59f0"
TEAL = "#22d3ee"
LISTEN = "#ef4467"
BUSY = "#f5a524"

PILLS = {  # key: (label, background, text colour)
    "ready": ("READY", "#232848", "#98a2c8"),
    "listening": ("LISTENING", "#12382f", "#34d399"),
    "working": ("WORKING", "#3a2c10", "#f5a524"),
    "retry": ("TRY AGAIN", "#3a2c10", "#f5a524"),
    "done": ("DONE", "#12382f", "#34d399"),
    "error": ("PROBLEM", "#40192a", "#f87171"),
}


def mix(c1, c2, t):
    """Blend two #rrggbb colours; t=0 gives c1, t=1 gives c2."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class App:
    BARS = 38

    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.root = ctk.CTk()
        self.root.title("Speech to Text")
        self.root.geometry("1140x760")
        self.root.minsize(1020, 700)
        self.root.configure(fg_color=BG)
        self.scale = getattr(self.root, "_get_window_scaling", lambda: 1.0)()

        self.events = queue.Queue()
        self.recognizer = SpeechRecognizer(
            on_text=lambda t: self.events.put(("text", t)),
            on_status=lambda s: self.events.put(("status", s)),
            on_error=lambda e: self.events.put(("error", e)),
            on_stopped=lambda: self.events.put(("idle", None)),
        )
        self.mic_indexes = {}
        self.mode = "idle"
        self.phase = 0.0
        self.boost = 0.0
        self._last_result = None

        self._build_ui()
        self._refresh_microphones()
        self._set_mode("idle")
        self._set_status("Tap the microphone to begin.")
        self._draw_mic()
        self._draw_wave()
        self.root.after(100, self._process_events)
        self.root.after(50, self._animate)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def s(self, value):
        return int(value * self.scale)

    # ---------- building the window ----------

    def _build_ui(self):
        root = self.root
        bold = ctk.CTkFont(size=14, weight="bold")
        small = ctk.CTkFont(size=12)

        # gradient header
        self.banner = ctk.CTkCanvas(root, height=self.s(96), highlightthickness=0, bd=0, bg=BG)
        self.banner.pack(fill="x")
        self.banner.bind("<Configure>", self._draw_banner)

        body = ctk.CTkFrame(root, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=22, pady=18)

        # ---- left panel ----
        left = ctk.CTkFrame(body, fg_color=CARD, corner_radius=18, width=380)
        left.pack(side="left", fill="y", padx=(0, 16))
        left.pack_propagate(False)

        ctk.CTkLabel(left, text="Settings", font=bold, text_color=TEXT).pack(anchor="w", padx=20, pady=(16, 8))
        caption = dict(font=ctk.CTkFont(size=12), text_color=MUTED, anchor="w")
        menu_style = dict(fg_color=CONTROL, button_color=CONTROL_HOVER, button_hover_color=ACCENT,
                          dropdown_fg_color=CONTROL, dropdown_hover_color=CONTROL_HOVER,
                          text_color=TEXT, dropdown_text_color=TEXT, height=34, corner_radius=10)

        ctk.CTkLabel(left, text="Microphone", **caption).pack(fill="x", padx=22)
        mic_row = ctk.CTkFrame(left, fg_color="transparent")
        mic_row.pack(fill="x", padx=20, pady=(2, 8))
        self.mic_var = ctk.StringVar(value=DEFAULT_MIC)
        self.mic_menu = ctk.CTkOptionMenu(mic_row, variable=self.mic_var, values=[DEFAULT_MIC],
                                          dynamic_resizing=False, **menu_style)
        self.mic_menu.pack(side="left", fill="x", expand=True)
        self.refresh_btn = ctk.CTkButton(mic_row, text="Refresh", width=70, height=34, corner_radius=10,
                                         fg_color=CONTROL, hover_color=CONTROL_HOVER, text_color=TEXT,
                                         command=lambda: self._refresh_microphones(announce=True))
        self.refresh_btn.pack(side="left", padx=(6, 0))
        self.test_btn = ctk.CTkButton(mic_row, text="Test", width=64, height=34, corner_radius=10,
                                      fg_color=CONTROL, hover_color=CONTROL_HOVER, text_color=TEXT,
                                      command=self.test_microphone)
        self.test_btn.pack(side="left", padx=(6, 0))

        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", padx=20)
        row.columnconfigure((0, 1), weight=1, uniform="a")
        ctk.CTkLabel(row, text="Language", **caption).grid(row=0, column=0, sticky="ew", padx=(2, 0))
        ctk.CTkLabel(row, text="Engine", **caption).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.lang_var = ctk.StringVar(value="English (India)")
        self.lang_menu = ctk.CTkOptionMenu(row, variable=self.lang_var, values=list(LANGUAGES),
                                           dynamic_resizing=False, **menu_style)
        self.lang_menu.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(2, 0))
        self.engine_var = ctk.StringVar(value=DEFAULT_ENGINE)
        self.engine_menu = ctk.CTkOptionMenu(row, variable=self.engine_var, values=list(ENGINES),
                                             dynamic_resizing=False, **menu_style)
        self.engine_menu.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=(2, 0))

        # big mic button
        size = self.s(170)
        self.mic_canvas = ctk.CTkCanvas(left, width=size, height=size, bg=CARD, highlightthickness=0, bd=0)
        self.mic_canvas.pack(pady=(14, 0))
        self.mic_canvas.bind("<Button-1>", self._on_mic_click)
        self.mic_hint = ctk.CTkLabel(left, text="Tap to start", font=bold, text_color=TEXT)
        self.mic_hint.pack(pady=(0, 6))

        # waveform
        self.wave_w, self.wave_h = self.s(320), self.s(56)
        self.wave = ctk.CTkCanvas(left, width=self.wave_w, height=self.wave_h, bg=CARD, highlightthickness=0, bd=0)
        self.wave.pack()

        # status
        self.pill = ctk.CTkLabel(left, text="READY", width=120, height=28, corner_radius=14,
                                 font=ctk.CTkFont(size=12, weight="bold"))
        self.pill.pack(pady=(10, 4))
        self.status_var = ctk.StringVar(value="Tap the microphone to begin.")
        self.status_label = ctk.CTkLabel(left, textvariable=self.status_var, font=ctk.CTkFont(size=13),
                                         text_color=MUTED, wraplength=330, justify="center")
        self.status_label.pack(padx=20, pady=(0, 14))

        # ---- right panel ----
        right = ctk.CTkFrame(body, fg_color=CARD, corner_radius=18)
        right.pack(side="left", fill="both", expand=True)

        head = ctk.CTkFrame(right, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 8))
        ctk.CTkLabel(head, text="Transcript", font=ctk.CTkFont(size=16, weight="bold"), text_color=TEXT).pack(side="left")
        self.count_label = ctk.CTkLabel(head, text="0 words", text_color=MUTED, font=small)
        self.count_label.pack(side="left", padx=12)
        tool = dict(height=32, corner_radius=10, font=ctk.CTkFont(size=13))
        self.clear_btn = ctk.CTkButton(head, text="Clear", width=70, command=self.clear_text,
                                       fg_color="transparent", border_width=1, border_color=CONTROL_HOVER,
                                       hover_color=CONTROL, text_color=TEXT, **tool)
        self.clear_btn.pack(side="right")
        self.save_btn = ctk.CTkButton(head, text="Save as TXT", width=100, command=self.save_transcript,
                                      fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="white", **tool)
        self.save_btn.pack(side="right", padx=8)
        self.open_btn = ctk.CTkButton(head, text="Open audio file", width=120, command=self.open_audio_file,
                                      fg_color="transparent", border_width=1, border_color=CONTROL_HOVER,
                                      hover_color=CONTROL, text_color=TEXT, **tool)
        self.open_btn.pack(side="left", padx=(16, 0))
        self.copy_btn = ctk.CTkButton(head, text="Copy", width=70, command=self.copy_text,
                                      fg_color=CONTROL, hover_color=CONTROL_HOVER, text_color=TEXT, **tool)
        self.copy_btn.pack(side="right")

        # bottom first so the log is never clipped
        self.log_box = ctk.CTkTextbox(right, height=104, font=ctk.CTkFont(family="Consolas", size=12),
                                      fg_color=FIELD, text_color=MUTED, corner_radius=12, state="disabled")
        self.log_box.pack(side="bottom", fill="x", padx=20, pady=(0, 18))
        ctk.CTkLabel(right, text="Activity log", font=small, text_color=MUTED
                     ).pack(side="bottom", anchor="w", padx=22)

        self.text_box = ctk.CTkTextbox(right, wrap="word", font=ctk.CTkFont(size=18), fg_color=FIELD,
                                       text_color=TEXT, corner_radius=12)
        self.text_box.pack(fill="both", expand=True, padx=20, pady=(0, 10))

    # ---------- drawing ----------

    def _draw_banner(self, event=None):
        canvas = self.banner
        width, height = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        step = 4
        for x in range(0, width + step, step):
            t = x / max(width, 1)
            colour = mix("#6d5cff", "#2f7bf5", t / 0.55) if t < 0.55 else mix("#2f7bf5", "#16c7e0", (t - 0.55) / 0.45)
            canvas.create_rectangle(x, 0, x + step, height, fill=colour, outline=colour)
        canvas.create_text(self.s(32), self.s(34), anchor="w", text="Speech to Text", fill="white",
                           font=("Segoe UI", 24, "bold"))
        canvas.create_text(self.s(34), self.s(68), anchor="w", fill="#e4e9ff", font=("Segoe UI", 11),
                           text="Speak or open an audio file and get text instantly")
        canvas.create_text(width - self.s(28), self.s(48), anchor="e", fill="#e4e9ff", font=("Segoe UI", 10),
                           text="Smart Engineering Project  |  CUTM 1023")

    def _draw_mic(self):
        c = self.mic_canvas
        c.delete("all")
        size = self.s(170)
        cx = cy = size / 2
        radius = self.s(50)
        fill = {"idle": ACCENT, "mic": LISTEN, "busy": BUSY}[self.mode]

        if self.mode == "mic":  # pulsing rings
            for k in range(2):
                p = (self.phase * 0.5 + k * 0.5) % 1.0
                r = radius + p * self.s(30)
                colour = mix(fill, CARD, 0.25 + 0.75 * p)
                c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=colour, width=self.s(3))
        else:
            ring = mix(fill, CARD, 0.7)
            r = radius + self.s(10)
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=ring, width=self.s(3))

        c.create_oval(cx - radius, cy - radius, cx + radius, cy + radius, fill=fill, outline=fill)

        # microphone icon
        oy = -self.s(4)
        w, white = self.s(10), "white"
        top, bottom = cy - self.s(26) + oy, cy + self.s(8) + oy
        c.create_oval(cx - w, top, cx + w, top + 2 * w, fill=white, outline=white)
        c.create_oval(cx - w, bottom - 2 * w, cx + w, bottom, fill=white, outline=white)
        c.create_rectangle(cx - w, top + w, cx + w, bottom - w, fill=white, outline=white)
        c.create_arc(cx - self.s(18), cy - self.s(10) + oy, cx + self.s(18), cy + self.s(24) + oy,
                     start=180, extent=180, style="arc", outline=white, width=self.s(3))
        c.create_line(cx, cy + self.s(24) + oy, cx, cy + self.s(34) + oy, fill=white, width=self.s(3))
        c.create_line(cx - self.s(10), cy + self.s(34) + oy, cx + self.s(10), cy + self.s(34) + oy,
                      fill=white, width=self.s(3), capstyle="round")

    def _draw_wave(self):
        c = self.wave
        c.delete("all")
        n, gap = self.BARS, self.s(3)
        bar_w = (self.wave_w - gap * (n - 1)) / n
        mid = self.wave_h / 2
        self.boost *= 0.93
        for i in range(n):
            t = i / (n - 1)
            if self.mode == "mic":
                level = abs(math.sin(self.phase * 3 + i * 0.55) * math.sin(self.phase * 1.7 + i * 0.23))
                level = 0.12 + 0.55 * level + 0.33 * self.boost * random.random()
            elif self.mode == "busy":
                level = 0.15 + 0.5 * max(0.0, math.sin(self.phase * 4 - i * 0.4))
            else:
                level = 0.07
            half = max(self.s(2), level * mid)
            x = i * (bar_w + gap)
            colour = mix(ACCENT, TEAL, t) if self.mode != "idle" else CONTROL_HOVER
            c.create_rectangle(x, mid - half, x + bar_w, mid + half, fill=colour, outline=colour)

    def _animate(self):
        self.phase += 0.045 if self.mode == "mic" else 0.03
        self._draw_mic()
        self._draw_wave()
        self.root.after(50, self._animate)

    # ---------- helpers ----------

    def _log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"{datetime.now():%H:%M:%S}  {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_status(self, message, kind="idle"):
        self.status_var.set(message)
        if message.startswith("Listening"):
            key = "listening"
        elif message.startswith("Heard something"):
            key = "retry"
        elif kind == "error":
            key = "error"
        elif kind == "busy" or message.startswith("Heard speech"):
            key = "working"
        elif kind == "ok":
            key = "done"
        else:
            key = "ready"
        label, background, foreground = PILLS[key]
        self.pill.configure(text=label, fg_color=background, text_color=foreground)

    def _update_count(self):
        words = len(self.text_box.get("1.0", "end").split())
        self.count_label.configure(text=f"{words} word{'s' if words != 1 else ''}")

    def _set_mode(self, mode):
        """mode: 'idle', 'mic' (listening), 'busy' (file or mic test)."""
        self.mode = mode
        state = "normal" if mode == "idle" else "disabled"
        for widget in (self.open_btn, self.test_btn, self.refresh_btn, self.mic_menu, self.lang_menu, self.engine_menu):
            widget.configure(state=state)
        self.mic_hint.configure(text={"idle": "Tap to start", "mic": "Tap to stop", "busy": "Working..."}[mode])
        self.mic_canvas.configure(cursor="hand2" if mode in ("idle", "mic") else "arrow")

    def _on_mic_click(self, _event=None):
        if self.mode == "idle":
            self.start_listening()
        elif self.mode == "mic":
            self.stop_listening()

    def _refresh_microphones(self, announce=False):
        previous = self.mic_var.get()
        self.mic_indexes = {DEFAULT_MIC: None}
        try:
            for device in diagnostics.list_input_devices():
                label = device["name"]
                self.mic_indexes[label] = device["index"]
            if announce:
                self._log(f"Found {len(self.mic_indexes) - 1} input device(s).")
        except diagnostics.MicrophoneError as exc:
            self._log(str(exc))
            self._set_status(str(exc), "error")
        self.mic_menu.configure(values=list(self.mic_indexes))
        self.mic_var.set(previous if previous in self.mic_indexes else DEFAULT_MIC)

    def _selected_mic(self):
        return self.mic_indexes.get(self.mic_var.get())

    # ---------- button actions ----------

    def start_listening(self):
        self.recognizer.language = LANGUAGES[self.lang_var.get()]
        self.recognizer.engine = ENGINES[self.engine_var.get()]
        self.recognizer.device_index = self._selected_mic()
        self._set_mode("mic")
        self._set_status("Starting microphone...", "busy")
        self.recognizer.start()

    def stop_listening(self):
        self.recognizer.stop()
        self.mic_hint.configure(text="Stopping...")
        self._set_status("Stopping...", "busy")

    def clear_text(self):
        self.text_box.delete("1.0", "end")
        self._update_count()
        self._set_status("Text cleared.")

    def copy_text(self):
        text = self.text_box.get("1.0", "end").strip()
        if not text:
            self._set_status("Nothing to copy yet.", "busy")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._set_status("Copied to clipboard.", "ok")

    def save_transcript(self):
        text = self.text_box.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Nothing to save", "There is no text to save yet.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=default_filename(),
                                            filetypes=[("Text file", "*.txt")])
        if not path:
            return
        try:
            save_text(path, text)
        except OSError as exc:
            messagebox.showerror("Could not save", str(exc))
            return
        self._set_status(f"Saved to {path}", "ok")
        self._log(f"Saved transcript to {path}")

    def test_microphone(self):
        index = self._selected_mic()
        self._set_mode("busy")
        self._set_status("Testing microphone: speak normally for 3 seconds...", "busy")

        def work():
            try:
                level, message = diagnostics.test_microphone(index)
                self.events.put(("result", (message, "ok" if level >= 5 else "error")))
            except diagnostics.MicrophoneError as exc:
                self.events.put(("result", (str(exc), "error")))
            except Exception as exc:
                self.events.put(("result", (f"Unexpected error: {exc}", "error")))
            finally:
                self.events.put(("idle", None))

        threading.Thread(target=work, daemon=True).start()

    def open_audio_file(self):
        path = filedialog.askopenfilename(filetypes=[
            ("Audio files", "*.wav *.mp3 *.m4a *.aac *.ogg *.opus *.flac *.aiff *.aif *.wma *.mp4"),
            ("All files", "*.*")])
        if not path:
            return
        language = LANGUAGES[self.lang_var.get()]
        engine = ENGINES[self.engine_var.get()]
        self._set_mode("busy")
        self._set_status("Transcribing file... this may take a moment.", "busy")

        def work():
            try:
                self.events.put(("text", transcribe_file(path, language, engine)))
                self.events.put(("result", ("File transcribed.", "ok")))
            except TranscriptionError as exc:
                self.events.put(("error", str(exc)))
            except Exception as exc:
                self.events.put(("error", f"Unexpected error: {exc}"))
            finally:
                self.events.put(("idle", None))

        threading.Thread(target=work, daemon=True).start()

    # ---------- receiving results from background threads ----------

    def _process_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self._handle_event(kind, payload)
        except queue.Empty:
            pass
        self.root.after(100, self._process_events)

    def _handle_event(self, kind, payload):
        if kind == "text":
            self.text_box.insert("end", payload + " ")
            self.text_box.see("end")
            self._update_count()
            self._log(f"Recognized: {payload}")
        elif kind == "status":
            if payload.startswith("Heard speech"):
                self.boost = 1.0
            self._set_status(payload, "ok" if payload.startswith("Listening") else "busy")
            self._log(payload)
        elif kind == "result":
            message, status_kind = payload
            self._set_status(message, status_kind)
            self._log(message)
            self._last_result = message
        elif kind == "error":
            self._set_status("Error: " + payload, "error")
            self._log("ERROR: " + payload)
            self._last_result = "error"
            messagebox.showerror("Error", payload)
        elif kind == "idle":
            self._set_mode("idle")
            if self._last_result is None:
                self._set_status("Stopped. Tap the microphone to continue.")
            self._last_result = None

    # ---------- running and closing ----------

    def _on_close(self):
        self.recognizer.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
