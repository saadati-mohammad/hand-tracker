"""Local desktop studio. Only this module owns Qt widgets."""

from collections import deque
from dataclasses import replace
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGridLayout, QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from .audio import AudioControl, Mailbox, Output
from .calibration import STEPS, capture, make_calibration
from .instrument import FRESH_SECONDS, Instrument, Performance, SILENCE, Voice, frequency, note_name
from .practice import Practice, Session, exercises, import_notes
from .stage import Preview, Stage
from .store import Store, write
from .vision import CameraWorker, DEMO_CAL, FrameState, demo_frame

STYLE = """
QWidget { background: #15111b; color: #f6e8df; font-size: 14px; }
QMainWindow, QWidget#shell { background: #15111b; }
QWidget#nav { background: #211824; border-radius: 10px; }
QLabel { background: transparent; }
QLabel#eyebrow { color: #e1a764; font-weight: 650; letter-spacing: 2px; }
QLabel#title { font-size: 33px; font-weight: 700; }
QLabel#note { font-size: 29px; font-weight: 700; color: #efbc79; }
QLabel#hint { color: #ccb8b1; line-height: 1.25; }
QPushButton, QComboBox, QSpinBox, QDoubleSpinBox { padding: 7px 11px; background: #251c2b;
 border: 1px solid #5c4255; border-radius: 6px; min-height: 18px; }
QPushButton:hover { background: #3b2939; }
QPushButton:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QCheckBox:focus
 { border: 2px solid #edbc80; }
QPushButton#primary { background: #e5b778; color: #20141a; font-weight: 700; }
QPushButton:disabled { color: #9d8996; background: #201925; }
QStackedWidget, QScrollArea { border: 0; }
"""
NAMES = ("Home", "Perform", "Practice", "Calibrate", "Settings", "Summary")
FA = ("خانه", "اجرا", "تمرین", "کالیبراسیون", "تنظیمات", "خلاصه")


def label(text="", kind="hint"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(kind)
    widget.setWordWrap(True)
    return widget


def button(text, function, *, primary=False, shortcut=None):
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    if shortcut:
        widget.setShortcut(shortcut)
    widget.clicked.connect(function)
    return widget


class Studio(QMainWindow):
    def __init__(self, demo=False, silent=False, store=None, output_factory=Output, worker_factory=CameraWorker):
        super().__init__()
        self.setWindowTitle("Air Violin Studio")
        self.resize(1180, 745)
        self.setMinimumSize(880, 630)
        self.setStyleSheet(STYLE)
        self.demo, self.silent = demo, silent
        self.store = store or Store()
        self.settings, self.saved_cal = self.store.load()
        self.cal = DEMO_CAL if demo else self.saved_cal
        self.instrument = self._instrument()
        self.box = Mailbox()
        self.output = output_factory(self.box)
        self.worker_factory, self.worker = worker_factory, None
        self.started = monotonic()
        self.last_frame = -10.
        self.perf = SILENCE
        self.window = deque(maxlen=10)
        self.captures = []
        self.mode = 0
        self.session = None
        self.practice = None
        self.imported = None
        self.summary = None
        self.recording = None
        self.replay = None
        self.bpm, self.drone, self.test_until = 0, None, -10.
        self.retry_at = float("inf")
        self.options = exercises(self.settings.tuning)
        self._build()
        self.navigate(0)
        if not silent:
            QTimer.singleShot(0, self.reopen_audio)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(20)

    def _instrument(self):
        s = self.settings
        return Instrument(self.cal, s.tuning, s.sensitivity, s.correction, s.double_stops) if self.cal else None

    def _build(self):
        shell = QWidget(objectName="shell")
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(23, 17, 23, 16)
        nav = QWidget(objectName="nav")
        links = QHBoxLayout(nav)
        links.addWidget(label("AIR VIOLIN  /  STUDIO", "eyebrow"), stretch=1)
        self.nav = [button(name, lambda _, n=i: self.navigate(n), shortcut=f"Ctrl+{i + 1}") for i, name in enumerate(NAMES)]
        for control in self.nav:
            links.addWidget(control)
        layout.addWidget(nav)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, stretch=1)
        self.status = label()
        layout.addWidget(self.status)
        self.setCentralWidget(shell)
        self._home()
        self._performance()
        self._practice()
        self._calibrate()
        self._settings()
        self._summary()
        self._language()

    def _page(self, section, title):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(13, 12, 13, 8)
        layout.addWidget(label(section, "eyebrow"))
        layout.addWidget(label(title, "title"))
        self.pages.addWidget(page)
        return layout

    def _home(self):
        layout = self._page("STUDIO / 01", "Play a violin made of air.")
        layout.addWidget(label("One ordinary webcam. Move the bow hand to make sound, then shape pitch with the other hand."))
        actions = QHBoxLayout()
        actions.addWidget(button("Start playing", lambda: self.navigate(1), primary=True))
        actions.addWidget(button("Open practice studio", lambda: self.navigate(2)))
        actions.addWidget(button("Calibrate hands", lambda: self.navigate(3)))
        layout.addLayout(actions)
        self.home_stage = Stage()
        layout.addWidget(self.home_stage, stretch=1)
        self.recent = label()
        layout.addWidget(self.recent)

    def _performance(self):
        layout = self._page("STAGE / 02", "Live performance")
        self.note = label("Rest", "note")
        self.metrics = label()
        row = QHBoxLayout()
        self.stage = Stage()
        row.addWidget(self.stage, stretch=4)
        aside = QVBoxLayout()
        self.preview = Preview()
        aside.addWidget(self.preview)
        aside.addWidget(self.note)
        aside.addWidget(self.metrics)
        self.live_prompt = label()
        aside.addWidget(self.live_prompt)
        aside.addStretch()
        row.addLayout(aside, stretch=2)
        layout.addLayout(row, stretch=1)
        actions = QHBoxLayout()
        self.record_box = QCheckBox("Record musical controls (no camera or audio)")
        actions.addWidget(self.record_box, stretch=1)
        actions.addWidget(button("Test A4", self.test_note))
        self.session_button = button("Start session", self.toggle_session, primary=True)
        actions.addWidget(self.session_button)
        layout.addLayout(actions)

    def _practice(self):
        layout = self._page("PRACTICE / 03", "Rehearse one skill at a time")
        self.exercise = QComboBox()
        self.exercise.setAccessibleName("Practice exercise")
        self.exercise.addItems([e.title for e in self.options])
        self.exercise.currentIndexChanged.connect(self._exercise_hint)
        self.exercise_hint = label(self.options[0].help)
        self.metro = QCheckBox("Metronome during practice")
        self.tempo = QSpinBox()
        self.tempo.setRange(30, 240)
        self.tempo.setValue(76)
        self.tempo.setSuffix(" BPM")
        self.drone_choice = QComboBox()
        self.drone_choice.addItems(["Off", "G string", "D string", "A string", "E string"])
        form = QFormLayout()
        form.addRow("Exercise", self.exercise)
        form.addRow("Tempo", self.tempo)
        form.addRow("Accompaniment", self.metro)
        form.addRow("Tuning drone", self.drone_choice)
        layout.addLayout(form)
        layout.addWidget(self.exercise_hint)
        layout.addWidget(button("Import MIDI or MusicXML pitches", self.import_score))
        layout.addWidget(button("Start exercise", self.start_practice, primary=True))
        layout.addStretch()

    def _calibrate(self):
        layout = self._page("SETUP / 04", "Set your playing position")
        self.cal_intro = label("Set the camera at chest or shoulder height. Keep both elbows, wrists and shoulders visible. Set your camera, preferred hand and audio output in Settings.")
        layout.addWidget(self.cal_intro)
        self.cal_text = label()
        self.cal_preview = Preview()
        layout.addWidget(self.cal_preview, stretch=1)
        layout.addWidget(self.cal_text)
        row = QHBoxLayout()
        self.cal_capture = button("Capture position", self.calibrate, primary=True, shortcut="Space")
        row.addWidget(self.cal_capture)
        row.addWidget(button("Retake previous", self.retake))
        row.addWidget(button("Restart calibration", self.restart_calibration))
        row.addWidget(button("Test audio", self.test_note))
        layout.addLayout(row)
        self.cal_feedback = label()
        layout.addWidget(self.cal_feedback)
        self._guide()

    def _settings(self):
        layout = self._page("PREFERENCES / 05", "Make it your instrument")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll, stretch=1)
        section = QWidget()
        scroll.setWidget(section)
        form = QFormLayout(section)
        s = self.settings
        self.controls = {}

        def combo(key, title, values, value):
            w = QComboBox()
            for text, item in values:
                w.addItem(text, item)
            w.setCurrentIndex(max(0, w.findData(value)))
            self.controls[key] = w
            form.addRow(title, w)
            return w

        def checkbox(key, title):
            w = QCheckBox()
            w.setChecked(getattr(s, key))
            self.controls[key] = w
            form.addRow(title, w)

        def number(key, title, low, high, stride):
            w = QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(low, high)
            w.setSingleStep(stride)
            w.setValue(getattr(s, key))
            self.controls[key] = w
            form.addRow(title, w)

        combo("camera", "Camera index", [(f"Camera {i}", i) for i in range(16)], s.camera)
        combo("left_handed", "Fingerboard hand", [("Left (standard violin)", False), ("Right (left-handed violin)", True)], s.left_handed)
        checkbox("mirror", "Mirror preview only")
        checkbox("show_camera", "Show camera on performance screen")
        checkbox("reduced_motion", "Reduce animation")
        combo("language", "Navigation language", [(x, x) for x in ("English", "فارسی")], s.language)
        number("sensitivity", "Bow sensitivity", .5, 2., .1)
        number("correction", "Pitch attraction to semitones", 0., 1., .05)
        checkbox("double_stops", "Experimental double stops")
        devices = [("System default", -1)]
        if not self.silent:
            try:
                import sounddevice
                devices.extend((f"{i}: {d['name']}", i) for i, d in enumerate(sounddevice.query_devices()) if d['max_output_channels'])
            except (ImportError, OSError, RuntimeError):
                pass
        if s.device not in [i for _, i in devices]:
            devices.append((f"Saved device {s.device} (not currently available)", s.device))
        combo("device", "Audio output", devices, s.device)
        combo("sample_rate", "Sample rate", [("Device default" if not v else str(v), v) for v in (0, 44100, 48000, 96000)], s.sample_rate)
        combo("block_size", "Audio frames per block", [("Host default" if not v else str(v), v) for v in (0, 128, 256, 512, 1024)], s.block_size)
        combo("backend", "Audio engine", [(x, x) for x in ("Built-in", "SoundFont")], s.backend)
        self.font_path = s.soundfont
        self.font_label = label(Path(s.soundfont).name if s.soundfont else "No SoundFont selected")
        form.addRow("Optional violin SoundFont", button("Choose .sf2", self.choose_font))
        form.addRow(self.font_label)
        number("a4", "A4 reference (Hz)", 415., 466., 1.)
        self.tuners = []
        for i in range(4):
            w = QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(45, 88)
            w.setValue(s.tuning[i])
            form.addRow(f"String {i + 1} tuning (MIDI note)", w)
            self.tuners.append(w)
        number("volume", "Master volume", 0., 1., .05)
        number("reverb", "Room reflections", 0., .45, .02)
        checkbox("stereo", "Stereo placement")
        checkbox("low_latency", "Prefer low latency")
        row = QHBoxLayout()
        row.addWidget(button("Save and apply", self.apply, primary=True))
        row.addWidget(button("Retry audio output", self.reopen_audio))
        row.addWidget(button("Test A4", self.test_note))
        layout.addLayout(row)

    def _summary(self):
        layout = self._page("SESSIONS / 06", "Listen back to your practice")
        self.report = label("Start and finish a session to see its summary.")
        self.history_text = label()
        layout.addWidget(self.report)
        layout.addWidget(self.history_text)
        row = QHBoxLayout()
        self.export = button("Export controls as JSON", self.export_recording)
        self.playback = button("Replay last capture", self.play_recording)
        self.export.setEnabled(False)
        self.playback.setEnabled(False)
        row.addWidget(self.export)
        row.addWidget(self.playback)
        layout.addLayout(row)
        layout.addStretch()

    def _language(self):
        for control, text in zip(self.nav, FA if self.settings.language == "فارسی" else NAMES):
            control.setText(text)

    def navigate(self, index):
        if self.mode != index:
            self.perf = SILENCE
            self.replay = None
            self.test_until = -10.
            self.box.control = AudioControl()
        if self.mode == 1 and index != 1 and self.session is not None:
            self.finish_session()
        if self.mode in (1, 3) and index not in (1, 3):
            self._stop_camera()
        if index == 1 and self.cal is None:
            index = 3
        self.mode = index
        self.pages.setCurrentIndex(index)
        self.cal_capture.setEnabled(index == 3 and not self.demo)
        if index in (1, 3) and not self.demo and self.worker is None:
            self.worker = self.worker_factory(self.settings.camera, self.settings.left_handed)
            self.worker.start()
            self.last_frame = -10.
        if index in (0, 5):
            self.refresh_history()
        if index == 1:
            self.live_prompt.setText("Free play" if self.session is None else self.practice.exercise.guide(self.practice.index))

    def _stop_camera(self):
        if self.worker is not None:
            self.worker.close()
            self.worker = None
        self.window.clear()
        self.last_frame = -10.

    def _guide(self):
        if self.demo:
            self.cal_text.setText("Demo uses simulated inputs. Launch without --demo to calibrate your webcam.")
        elif len(self.captures) == len(STEPS):
            self.cal_text.setText("All positions captured. Save calibration, or retake the last step.")
        else:
            i = len(self.captures)
            title, instruction = STEPS[i]
            self.cal_text.setText(f"{i + 1}/{len(STEPS)} · {title}: {instruction}")
        if hasattr(self, "cal_capture"):
            self.cal_capture.setText("Save calibration" if len(self.captures) == len(STEPS) else "Capture position")

    def calibrate(self):
        if self.mode != 3 or self.demo:
            return
        try:
            if len(self.captures) < len(STEPS):
                self.captures.append(capture(list(self.window)))
                self.window.clear()
                self.cal_feedback.setText("Position captured. Move to the next pose and hold still.")
            else:
                result = make_calibration(self.captures)
                self.store.save(self.settings, result)
                self.saved_cal = self.cal = result
                self.instrument = self._instrument()
                self.cal_feedback.setText(f"Calibration saved. Minimum lane spacing: {result.lane_spacing:.2f} shoulder widths.")
                self.navigate(1)
        except (ValueError, OSError) as exc:
            self.cal_feedback.setText(str(exc))
        self._guide()

    def retake(self):
        if self.captures:
            self.captures.pop()
        self.window.clear()
        self._guide()

    def restart_calibration(self):
        self.captures.clear()
        self.window.clear()
        self.cal_feedback.setText("Last saved geometry stays active until a replacement is saved.")
        self._guide()

    def choose_font(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a licensed SoundFont", "", "SoundFont (*.sf2)")
        if path:
            self.font_path = path
            self.font_label.setText(Path(path).name)

    def apply(self):
        raw = {}
        for key, widget in self.controls.items():
            if isinstance(widget, QComboBox):
                raw[key] = widget.currentData()
            elif isinstance(widget, QCheckBox):
                raw[key] = widget.isChecked()
            else:
                raw[key] = widget.value()
        raw.update(soundfont=self.font_path, tuning=[w.value() for w in self.tuners])
        s = type(self.settings).clean(raw)
        new_geometry = (s.camera, s.left_handed) != (self.settings.camera, self.settings.left_handed)
        saved = None if new_geometry else self.saved_cal
        try:
            self.store.save(s, saved)
        except OSError as exc:
            self.status.setText(f"Settings were not saved: {exc}")
            return
        self.settings, self.saved_cal = s, saved
        self.cal = DEMO_CAL if self.demo else saved
        self.instrument = self._instrument()
        self.options = exercises(s.tuning)
        if new_geometry:
            self.restart_calibration()
        self._language()
        self._exercise_hint()
        if not self.silent:
            self.reopen_audio()

    def reopen_audio(self):
        if not self.silent:
            self.output.open(self.settings)
            self.retry_at = monotonic() + 4.

    def test_note(self):
        self.test_until = monotonic() + 0.75
        if not self.silent and self.output.stream is None:
            self.reopen_audio()

    def _exercise_hint(self):
        index = self.exercise.currentIndex()
        if index >= 0:
            e = self.options[index] if index < len(self.options) else self.imported
            self.exercise_hint.setText(e.help)

    def import_score(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import pitch targets", "", "Scores (*.mid *.midi *.xml *.musicxml)")
        if path:
            try:
                self.imported = import_notes(path)
                if self.exercise.count() == len(self.options):
                    self.exercise.addItem(self.imported.title)
                self.exercise.setCurrentIndex(len(self.options))
                self._exercise_hint()
            except Exception as exc:
                self.exercise_hint.setText(f"Could not read score: {exc}")

    def start_practice(self):
        if self.cal is None:
            self.cal_feedback.setText("Calibrate before starting the exercise.")
            self.navigate(3)
            return
        index = self.exercise.currentIndex()
        item = self.options[index] if index < len(self.options) else self.imported
        drone = self.drone_choice.currentIndex() - 1
        self.navigate(1)
        self.start_session(item, self.tempo.value() if self.metro.isChecked() else 0,
                           self.settings.tuning[drone] if drone >= 0 else None)

    def start_session(self, item, bpm=0, drone=None):
        self.practice = Practice(item)
        self.session = Session(monotonic(), self.record_box.isChecked())
        self.bpm, self.drone = bpm, drone
        self.session_button.setText("Finish session")
        self.record_box.setEnabled(False)
        self.live_prompt.setText(item.guide(0) if item.notes else item.help)

    def toggle_session(self):
        if self.session:
            self.finish_session()
            self.navigate(5)
        else:
            self.start_session(self.options[0])

    def finish_session(self):
        self.summary = self.session.summary(monotonic(), self.practice)
        self.recording = self.session.samples
        self.session = None
        self.bpm, self.drone = 0, None
        self.session_button.setText("Start session")
        self.record_box.setEnabled(True)
        self.export.setEnabled(bool(self.recording))
        self.playback.setEnabled(bool(self.recording))
        if not self.demo:
            try:
                self.store.append(self.summary)
            except OSError as exc:
                self.status.setText(f"History not saved: {exc}")
        s = self.summary
        self.report.setText(f"{s['exercise']} · {s['duration_s']}s total · {s['active_s']}s bowed\n"
                            f"Note onsets: {s['note_onsets']}   |   Targets: {s['targets_hit']}/{s['targets_total']}\n"
                            f"Mean pitch offset: {self._metric(s['mean_abs_cents'], ' cents')}   |   "
                            f"Pitch offset RMS: {self._metric(s['pitch_rms_cents'], ' cents')}\n"
                            f"Bow-speed SD: {self._metric(s['bow_speed_sd'], ' shoulder widths/s')}   |   "
                            f"Detected vibrato: {s['vibrato_s']}s\n"
                            f"String time (low to high, seconds): {', '.join(map(str, s['string_seconds']))}\n"
                            "These measurements describe inferred controls, not physical bowing or microphone audio.")

    @staticmethod
    def _metric(value, unit):
        return "not available" if value is None else f"{value}{unit}"

    def refresh_history(self):
        history = self.store.history()[:5]
        rows = [f"{str(r.get('at', ''))[:10]} · {r.get('exercise', 'Session')} · {r.get('duration_s', 0)}s · {r.get('note_onsets', 0)} onsets"
                for r in history]
        text = "Recent saved sessions\n" + ("\n".join(rows) if rows else "No saved sessions yet.")
        self.recent.setText(text)
        improvement = ""
        if self.summary and self.summary['mean_abs_cents'] is not None:
            comparable = [r for r in history if r.get('exercise') == self.summary['exercise']
                          and r.get('at') != self.summary['at'] and isinstance(r.get('mean_abs_cents'), (int, float))]
            if comparable:
                delta = self.summary['mean_abs_cents'] - comparable[0]['mean_abs_cents']
                improvement = f"\nPitch-offset change vs previous comparable session: {delta:+.1f} cents."
        self.history_text.setText(text + improvement)

    def export_recording(self):
        if self.recording:
            path, _ = QFileDialog.getSaveFileName(self, "Export musical controls", "air-violin-session.json", "JSON (*.json)")
            if path:
                try:
                    write(Path(path), {"format": 1, "summary": self.summary, "controls": self.recording})
                except OSError as exc:
                    self.report.setText(f"Export failed: {exc}")

    def play_recording(self):
        self.replay = None if self.replay is not None else (monotonic(), 0)
        self.playback.setText("Stop replay" if self.replay else "Replay last capture")

    def tick(self):
        now = monotonic()
        s = self.settings
        frame = (demo_frame(now, now - self.started) if self.demo else
                 self.worker.latest if self.worker else FrameState(message="Camera off"))
        seen = 0 <= now - frame.time <= FRESH_SECONDS
        if self.mode == 3:
            if not seen or frame.observation is None:
                self.window.clear()
            elif frame.time > self.last_frame:
                self.window.append(frame.observation)
            self.cal_preview.present(frame, self.cal, s.mirror, len(self.captures))
        if self.mode == 1 and self.instrument:
            if not seen:
                self.perf = SILENCE
                self.instrument.reset()
            elif frame.time > self.last_frame:
                self.perf = self.instrument.update(frame.observation, frame.time)
                if self.session:
                    self.practice.update(self.perf, max(0, frame.time - self.last_frame))
                    self.session.update(self.perf, now)
                    if self.practice.exercise.notes:
                        self.live_prompt.setText(self.practice.exercise.guide(self.practice.index))
            self.stage.present(frame, self.perf, self.cal, s.mirror, s.reduced_motion, now)
            self.preview.setVisible(s.show_camera)
            if s.show_camera:
                self.preview.present(frame, self.cal, s.mirror)
            self.note.setText(" + ".join(note_name(v.pitch) for v in self.perf.voices) or "Rest")
            notes = " · ".join(f"{frequency(v.pitch, s.a4):.1f} Hz ({100*(v.pitch-round(v.pitch)):+.0f}¢)" for v in self.perf.voices)
            direction = {0: 'still', 1: 'toward bow end', -1: 'toward bow start'}[self.perf.direction]
            self.metrics.setText(f"{notes}\nBow: {direction} · {self.perf.speed:.2f} shoulder widths/s\n"
                                 f"Dynamics {self.perf.dynamic:.0%} · {self.perf.articulation}\n"
                                 f"Tracking {self.perf.confidence:.0%} · {'Vibrato' if self.perf.vibrato else ' '}\n"
                                 f"{frame.fps:.1f} FPS · {frame.processing_ms:.1f} ms landmark/control processing")
        if seen:
            self.last_frame = frame.time
        sound = self.perf if self.mode == 1 else SILENCE
        if self.replay is not None and self.recording:
            started, index = self.replay
            elapsed = now - started
            while index + 1 < len(self.recording) and self.recording[index + 1]['t'] <= elapsed:
                index += 1
            if elapsed > self.recording[-1]['t'] + 0.08:
                self.play_recording()
            else:
                self.replay = started, index
                if elapsed >= self.recording[index]['t'] and elapsed - self.recording[index]['t'] <= FRESH_SECONDS:
                    sound = Performance(tuple(Voice(*v) for v in self.recording[index]['voices']))
        source_time = now if self.replay or now < self.test_until or not sound.voices else frame.time
        self.box.control = AudioControl(source_time, sound, s.a4, s.volume, s.reverb, s.stereo,
                                        self.bpm, self.drone, self.test_until)
        if not self.silent and now >= self.retry_at and (self.output.stream is None or self.output.error):
            self.reopen_audio()
        if self.mode in (1, 3) and seen and frame.observation is None:
            vision = "Tracking paused · show both hands, elbows and shoulders"
        else:
            vision = frame.message or ("Low light · face a lamp" if frame.light is not None and frame.light < 44 else "Camera ready")
        audio = "Audio off" if self.silent else (self.output.error or self.output.warning or
                (f"Audio {self.output.rate} Hz · {self.output.underflows} underruns" if self.output.stream is not None else "Opening audio…"))
        self.status.setText(f"{vision}   |   {audio}")

    def closeEvent(self, event):
        self.timer.stop()
        self.box.control = AudioControl()
        self._stop_camera()
        self.output.close()
        if self.session:
            self.finish_session()
        super().closeEvent(event)
