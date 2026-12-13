"""Air Violin Studio application: webcam, musical control, audio and desktop UI."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import cv2

from .audio import AudioControl, AudioEngine
from .calibration import CalibrationProfile
from .capture import CameraError, configure, list_cameras, open_camera
from .instrument import (
    BowMotionTracker,
    FingerboardInterpreter,
    hand_for_side,
    violin_hand_side,
    bow_hand_side,
    TUNING_PRESETS,
)
from .models import Tracker
from .music import MusicController
from .practice import PracticeSession
from .recorder import Recorder
from .settings import StudioSettings
from .storage import read_json, user_data_dir, write_json
from .studio_render import StudioRenderer
from .tracking import TrackingWorker

WINDOW = "Air Violin Studio"


class StudioApp:
    """Run the OpenCV desktop studio while vision and audio remain independent."""

    def __init__(
        self,
        settings: StudioSettings | None = None,
        outdir: str | Path = "recordings",
        settings_path: str | Path | None = None,
        calibration_path: str | Path | None = None,
        session_path: str | Path | None = None,
        renderer: StudioRenderer | None = None,
    ):
        self.settings_path = Path(settings_path) if settings_path else user_data_dir() / "settings.json"
        self.calibration_path = (
            Path(calibration_path) if calibration_path else user_data_dir() / "calibration.json"
        )
        self.session_path = Path(session_path) if session_path else user_data_dir() / "sessions.json"
        self.settings = settings or StudioSettings.load(self.settings_path)
        raw_calibration = read_json(self.calibration_path, {})
        self.calibration = CalibrationProfile.from_dict(raw_calibration)
        if self.calibration.handedness != self.settings.handedness:
            self.calibration.clear()
            self.calibration.handedness = self.settings.handedness
        self.renderer = renderer or StudioRenderer()
        self.recorder = Recorder(outdir)
        self.audio = AudioEngine(
            sample_rate=self.settings.audio_sample_rate,
            blocksize=self.settings.audio_blocksize,
            device=self.settings.audio_device,
        )
        self.fingerboard = FingerboardInterpreter(self.settings.tuning)
        self.bow_tracker = BowMotionTracker()
        self.music = MusicController(self.settings.tracking_sensitivity)
        self.practice = PracticeSession()
        self.practice.set_open_strings(self.settings.tuning)
        self.page = "home"
        self.cap = None
        self.tracker = None
        self.worker: TrackingWorker | None = None
        self._last_sequence = 0
        self._last_tracking_time = 0.0
        self._latest_result = None
        self._instrument_hand = None
        self._bow_hand = None
        self._body_visible = False
        self._hands_count = 0
        self._camera_error: str | None = None
        self._audio_ready = False
        self._audio_muted = False
        self._audio_test_until = 0.0
        self._recording = False
        self._exporting = False
        self._saved_session = False
        self._session_started = time.monotonic()
        self._calibration_message = ""
        self._session_history = self._load_sessions()

    def _load_sessions(self) -> list[dict]:
        value = read_json(self.session_path, [])
        return [row for row in value if isinstance(row, dict)][-20:] if isinstance(value, list) else []

    def open(self):
        """Open camera/models, start the background vision worker and audio output."""
        try:
            self.cap = open_camera(self.settings.camera_index)
            configure(self.cap, self.settings.width, self.settings.height)
            self.tracker = Tracker(use_face=False, num_hands=2)
            self.worker = TrackingWorker(self.cap, self.tracker, mirror=self.settings.mirror)
            self.worker.start()
            self._audio_ready = self.audio.start()
            if not self._audio_ready:
                print(f"Audio output unavailable: {self.audio.error}")
            return True
        except BaseException:
            if self.worker is not None:
                self.worker.stop()
                self.worker = None
            elif self.cap is not None:
                try:
                    self.cap.release()
                except Exception:
                    pass
            if self.tracker is not None:
                self.tracker.close()
                self.tracker = None
            self.audio.stop()
            raise

    def _save_preferences(self):
        self.settings.save(self.settings_path)
        self.calibration.handedness = self.settings.handedness
        write_json(self.calibration_path, self.calibration.to_dict())

    def _session_summary(self) -> dict:
        summary = self.music.summary()
        summary["exercise"] = self.practice.exercise.title
        summary["practice_hits"] = self.practice.hits
        summary["practice_attempts"] = self.practice.attempts
        summary["practice_accuracy"] = self.practice.accuracy
        return summary

    def _persist_session(self):
        if self._saved_session or self.music.notes_played == 0:
            self._saved_session = True
            return
        summary = self._session_summary()
        summary["saved_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        history = self._load_sessions()
        history.append(summary)
        write_json(self.session_path, history[-50:])
        self._session_history = history[-20:]
        self._saved_session = True

    def _safe_shutdown(self) -> list[Path]:
        """Attempt every cleanup action even if local persistence or a driver fails."""
        failures = []
        exported = []

        def attempt(label, operation):
            try:
                return operation()
            except Exception as exc:  # Cleanup must continue across independent resources.
                failures.append((label, exc))
                return None

        attempt("release audio control", lambda: self._release_audio(time.monotonic()))
        attempt("save session summary", self._persist_session)
        attempt("save preferences", self._save_preferences)

        if self.worker is not None:
            worker, self.worker = self.worker, None
            attempt("stop camera worker", worker.stop)
        if self.tracker is not None:
            tracker, self.tracker = self.tracker, None
            attempt("close vision tracker", tracker.close)
        if self.cap is not None:
            capture, self.cap = self.cap, None
            attempt("release camera", capture.release)

        saved_files = attempt("finalize recordings", self.recorder.close)
        if saved_files:
            exported = saved_files
        self._recording = False
        attempt("stop audio engine", self.audio.stop)
        attempt("close desktop windows", cv2.destroyAllWindows)
        for label, error in failures:
            print(f"Warning: could not {label}: {error}")
        return exported

    def _update_tracking(self, snapshot, now: float):
        self._latest_result = snapshot.frame
        if snapshot.frame is None:
            self._instrument_hand = None
            self._bow_hand = None
            self._body_visible = False
            self._hands_count = 0
            if now - self._last_tracking_time > 0.25:
                self._release_audio(now, "Waiting for tracking")
            self._camera_error = snapshot.error
            return

        result = snapshot.frame
        self._camera_error = snapshot.error if now - snapshot.frame_time > 0.8 else None
        self._body_visible = bool(result.pose and len(result.pose) >= 25)
        self._hands_count = len(result.hands)
        labels = result.handedness or []
        instrument_side = violin_hand_side(self.settings.handedness)
        bow_side = bow_hand_side(self.settings.handedness)
        self._instrument_hand = hand_for_side(result.hands, labels, instrument_side, self.settings.mirror)
        self._bow_hand = hand_for_side(result.hands, labels, bow_side, self.settings.mirror)
        self._last_tracking_time = now

        finger = self.fingerboard.update(self._instrument_hand, self.calibration, snapshot.frame_time)
        bow = self.bow_tracker.update(
            self._bow_hand,
            self.calibration,
            snapshot.frame_time,
            pose=result.pose,
            side=bow_side,
        )
        if self.page not in ("live", "practice") or self._audio_muted:
            bow_for_audio = replace(bow, active=False, speed=0.0, direction=0)
        else:
            bow_for_audio = bow

        state, audio_control = self.music.update(finger, bow_for_audio, now, self.settings)
        if not self._audio_ready and state.playing:
            state = replace(state, status="Bowing - output device unavailable")
            self.music.state = state
        self.audio.set_control(audio_control)
        if self.page == "practice":
            result_hit = self.practice.observe(state.midi, state.playing, now)
            if result_hit is True and self._audio_ready:
                self.audio.trigger_click(accented=True)

        if self._exporting:
            self.recorder.export_frame(result, max(0.0, snapshot.frame_time - self._session_started))
        if self._recording and result.image is not None:
            self.recorder.write_video(result.image)

    def _release_audio(self, now: float, status: str = "Tracking lost"):
        if self.music.state.playing:
            state, control = self.music.update(
                None, self.bow_tracker.update(None, self.calibration, now), now, self.settings
            )
            self.audio.set_control(control)
        else:
            state = replace(
                self.music.state,
                playing=False,
                note_label="--",
                string_name="--",
                finger="--",
                midi=None,
                frequency=0.0,
                bow_direction=0,
                bow_speed=0.0,
                pressure_proxy=0.0,
                vibrato_cents=0.0,
                tracking_quality=0.0,
                secondary_note=None,
            )
            self.audio.set_control(
                AudioControl(volume=self.settings.master_volume, reverb=self.settings.reverb)
            )
        state = replace(state, status=status)
        self.music.state = state

    def _capture_anchor(self, anchor: str):
        hand = self._instrument_hand if anchor in ("nut", "bridge") else self._bow_hand
        if hand is None:
            self._calibration_message = "Required hand not tracked -- move it into the camera view."
            return
        landmark_index = 8 if anchor in ("nut", "bridge") else 0
        point = (float(hand[landmark_index].x), float(hand[landmark_index].y))
        try:
            self.calibration.capture(anchor, point)
            self._calibration_message = f"{anchor.replace('-', ' ').title()} point captured."
        except ValueError as exc:
            self._calibration_message = str(exc)

    def _save_calibration(self):
        self.calibration.handedness = self.settings.handedness
        self.calibration.updated_at = time.time()
        self._save_preferences()
        if self.calibration.complete:
            self._calibration_message = "Calibration saved locally -- both movement axes are ready."
        else:
            missing = []
            if not self.calibration.fingerboard_ready:
                missing.append("nut + bridge")
            if not self.calibration.bow_ready:
                missing.append("bow start + end")
            self._calibration_message = "Saved partial calibration. Still needed: " + ", ".join(missing)

    def _toggle_recording(self):
        if not self._recording:
            result = self._latest_result
            if result is None or result.image is None:
                self._calibration_message = "Wait for a camera frame before recording."
                return
            height, width = result.image.shape[:2]
            try:
                path = self.recorder.start_video((width, height), fps=20.0)
                self._recording = True
                self._calibration_message = f"Recording started: {path.name}"
            except RuntimeError as exc:
                self._calibration_message = str(exc)
        else:
            path = self.recorder.video_path
            self.recorder.stop_video()
            self._recording = False
            self._calibration_message = f"Camera video saved: {path}" if path else "Recording stopped."

    def _toggle_export(self):
        if not self._exporting:
            self.recorder.start_export()
            self._exporting = True
            self._calibration_message = "Landmark export started explicitly. Press E again to stop."
        else:
            paths = self.recorder.stop_export()
            self._exporting = False
            self._calibration_message = "Export saved: " + ", ".join(path.name for path in paths)

    def _restart_worker(self):
        if self.worker is None:
            return
        try:
            self.worker.stop()
            self.cap = open_camera(self.settings.camera_index)
            configure(self.cap, self.settings.width, self.settings.height)
            self.worker = TrackingWorker(self.cap, self.tracker, mirror=self.settings.mirror)
            self.worker.start()
            self._last_sequence = 0
            self._last_tracking_time = 0.0
            self._latest_result = None
            self._instrument_hand = None
            self._bow_hand = None
            self._body_visible = False
            self._hands_count = 0
            self._camera_error = None
        except (CameraError, ValueError, OSError) as exc:
            self._camera_error = str(exc)

    def _cycle_camera(self):
        cameras = list_cameras()
        if not cameras:
            self._camera_error = "No camera devices are currently delivering frames."
            return
        if self.settings.camera_index in cameras:
            index = (cameras.index(self.settings.camera_index) + 1) % len(cameras)
            self.settings.camera_index = cameras[index]
        else:
            self.settings.camera_index = cameras[0]
        self._restart_worker()
        self._save_preferences()

    def _reconfigure_audio(self):
        self.audio.stop()
        self.audio = AudioEngine(
            sample_rate=self.settings.audio_sample_rate,
            blocksize=self.settings.audio_blocksize,
            device=self.settings.audio_device,
        )
        self._audio_ready = self.audio.start()
        self._save_preferences()
        if not self._audio_ready:
            self._calibration_message = f"Audio unavailable: {self.audio.error}"

    def _cycle_tuning(self):
        presets = [notes for _name, notes in TUNING_PRESETS]
        try:
            current = presets.index(tuple(self.settings.tuning))
        except ValueError:
            current = -1
        next_index = (current + 1) % len(TUNING_PRESETS)
        self.settings.tuning = tuple(TUNING_PRESETS[next_index][1])
        self.fingerboard.set_tuning(self.settings.tuning)
        self.practice.set_open_strings(self.settings.tuning)
        self._save_preferences()
        self._calibration_message = f"Tuning changed: {TUNING_PRESETS[next_index][0]}"

    def _test_audio(self):
        if not self._audio_ready:
            self.audio.stop()
            self.audio.device = self.settings.audio_device
            self._audio_ready = self.audio.start()
        if self._audio_ready:
            self._audio_test_until = time.monotonic() + 0.75
            self._calibration_message = "A4 audio test started."
        else:
            self._calibration_message = f"Audio unavailable: {self.audio.error}"

    def _cycle_audio_device(self):
        devices = AudioEngine.output_devices()
        if not devices:
            self.audio.stop()
            self._audio_ready = False
            self.audio.error = self.audio.error or "No PortAudio output devices were found."
            return
        indexes = [device["index"] for device in devices]
        if self.settings.audio_device not in indexes:
            self.settings.audio_device = indexes[0]
        else:
            pos = indexes.index(self.settings.audio_device)
            self.settings.audio_device = indexes[(pos + 1) % len(indexes)]
        self._reconfigure_audio()

    def _handle_key(self, key: int) -> bool:
        if key in (ord("q"), 27):
            if key == 27 and self.page != "home":
                self._leave_page()
                return True
            return False

        if key in (13, 10, ord(" ")):
            if self.page == "home":
                self._enter_page("live")
            elif self.page == "summary":
                self._enter_page("live")
            elif self.page == "settings":
                self._leave_page()
            elif self.page == "calibration":
                self._save_calibration()
            elif key == ord(" ") and self.page in ("live", "practice"):
                self._audio_muted = not self._audio_muted
                self._calibration_message = "Audio muted." if self._audio_muted else "Audio unmuted."
            return True

        if self.page == "home":
            if key in (ord("p"), ord("P")):
                self._enter_page("practice")
            elif key in (ord("c"), ord("C")):
                self._enter_page("calibration")
            elif key in (ord("s"), ord("S")):
                self._enter_page("settings")
            return True

        if self.page == "live":
            if key in (ord("p"), ord("P")):
                self._enter_page("practice")
            elif key in (ord("c"), ord("C")):
                self._enter_page("calibration")
            elif key in (ord("s"), ord("S")):
                self._enter_page("settings")
            elif key in (ord("v"), ord("V")):
                self._persist_session()
                self._enter_page("summary")
            elif key in (ord("r"), ord("R")):
                self._toggle_recording()
            elif key in (ord("e"), ord("E")):
                self._toggle_export()
            elif key in (ord("+"), ord("=")):
                self.settings.master_volume = min(1.0, self.settings.master_volume + 0.05)
                self._save_preferences()
            elif key in (ord("-"), ord("_")):
                self.settings.master_volume = max(0.0, self.settings.master_volume - 0.05)
                self._save_preferences()
            return True

        if self.page == "practice":
            if ord("0") <= key <= ord("5"):
                self.practice.select(key - ord("0"))
            elif key in (ord("+"), ord("=")):
                self.practice.adjust_tempo(4)
            elif key in (ord("-"), ord("_")):
                self.practice.adjust_tempo(-4)
            elif key in (ord("m"), ord("M")):
                self.practice.metronome = not self.practice.metronome
            elif key in (ord("l"), ord("L")):
                self._enter_page("live")
            elif key in (ord("c"), ord("C")):
                self._enter_page("calibration")
            elif key in (ord("s"), ord("S")):
                self._enter_page("settings")
            return True

        if self.page == "calibration":
            if key in (ord("n"), ord("N")):
                self._capture_anchor("nut")
            elif key in (ord("b"), ord("B")):
                self._capture_anchor("bridge")
            elif key == ord("1"):
                self._capture_anchor("bow-start")
            elif key == ord("2"):
                self._capture_anchor("bow-end")
            elif key in (ord("s"), ord("S")):
                self._save_calibration()
            elif key in (ord("a"), ord("A")):
                self._test_audio()
            elif key in (ord("r"), ord("R")):
                self.calibration.clear()
                self._calibration_message = "Calibration anchors cleared."
            return True

        if self.page == "settings":
            if key in (ord("h"), ord("H")):
                self.settings.handedness = "left" if self.settings.handedness == "right" else "right"
                self.calibration.clear()
                self.calibration.handedness = self.settings.handedness
                self._save_preferences()
                self._calibration_message = "Handedness changed; recalibrate the axes."
            elif key in (ord("m"), ord("M")):
                self.settings.mirror = not self.settings.mirror
                self.calibration.clear()
                self._save_preferences()
                self._restart_worker()
            elif key in (ord("+"), ord("=")):
                self.settings.master_volume = min(1.0, self.settings.master_volume + 0.05)
                self._save_preferences()
            elif key in (ord("-"), ord("_")):
                self.settings.master_volume = max(0.0, self.settings.master_volume - 0.05)
                self._save_preferences()
            elif key == ord("["):
                self.settings.reverb = max(0.0, self.settings.reverb - 0.05)
                self._save_preferences()
            elif key == ord("]"):
                self.settings.reverb = min(0.8, self.settings.reverb + 0.05)
                self._save_preferences()
            elif key == ord(","):
                self.settings.tracking_sensitivity = max(0.0, self.settings.tracking_sensitivity - 0.05)
                self.music.sensitivity = self.settings.tracking_sensitivity
                self._save_preferences()
            elif key == ord("."):
                self.settings.tracking_sensitivity = min(1.0, self.settings.tracking_sensitivity + 0.05)
                self.music.sensitivity = self.settings.tracking_sensitivity
                self._save_preferences()
            elif key in (ord("b"), ord("B")):
                sizes = (128, 256, 512, 1024)
                self.settings.audio_blocksize = sizes[
                    (sizes.index(self.settings.audio_blocksize) + 1) % len(sizes)
                ]
                self._reconfigure_audio()
            elif key in (ord("f"), ord("F")):
                rates = (44100, 48000, 96000)
                self.settings.audio_sample_rate = rates[
                    (rates.index(self.settings.audio_sample_rate) + 1) % len(rates)
                ]
                self._reconfigure_audio()
            elif key in (ord("t"), ord("T")):
                self.settings.master_tuning_cents = min(100.0, self.settings.master_tuning_cents + 5.0)
                self._save_preferences()
            elif key in (ord("y"), ord("Y")):
                self.settings.master_tuning_cents = max(-100.0, self.settings.master_tuning_cents - 5.0)
                self._save_preferences()
            elif key in (ord("l"), ord("L")):
                self.settings.show_landmarks = not self.settings.show_landmarks
                self._save_preferences()
            elif key in (ord("c"), ord("C")):
                self._cycle_camera()
            elif key in (ord("d"), ord("D")):
                self._cycle_audio_device()
            elif key in (ord("u"), ord("U")):
                self._cycle_tuning()
            elif key in (ord("a"), ord("A")):
                self._test_audio()
            return True

        if self.page == "summary" and key in (ord("n"), ord("N")):
            self.practice.select("free")
            self._enter_page("live")
        return True

    def _enter_page(self, page: str):
        if page in ("live", "practice") and self.page not in ("live", "practice"):
            self.music = MusicController(self.settings.tracking_sensitivity)
            self._session_started = time.monotonic()
            self._saved_session = False
        if self.page == "practice" and page != "practice":
            self.practice.metronome = False
        self.page = page
        if page not in ("live", "practice"):
            self.audio.set_control(
                AudioControl(volume=self.settings.master_volume, reverb=self.settings.reverb)
            )

    def _leave_page(self):
        if self.page in ("live", "practice"):
            self._persist_session()
        if self.page == "practice":
            self.practice.metronome = False
        self._enter_page("home")

    @staticmethod
    def _window_visible() -> bool:
        """Return false when the native close button has destroyed the window."""
        try:
            visibility = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE)
            # Some backends report -1 for an unsupported property; only an
            # explicit zero means the close button hid the window.
            return visibility != 0
        except Exception:
            return False

    def run(self) -> dict:
        self.open()
        print("Air Violin Studio -- Enter play - P practice - C calibrate - S settings - Esc back - Q quit")
        self._session_started = time.monotonic()
        window_created = False
        try:
            while True:
                if window_created and not self._window_visible():
                    break
                now = time.monotonic()
                snapshot = self.worker.latest() if self.worker is not None else None
                if snapshot is not None and snapshot.sequence != self._last_sequence:
                    self._last_sequence = snapshot.sequence
                    self._update_tracking(snapshot, now)
                elif self._last_tracking_time and now - self._last_tracking_time > 0.45:
                    self._release_audio(now)
                    self._instrument_hand = None
                    self._bow_hand = None
                    self._body_visible = False
                    self._hands_count = 0

                if self.page == "practice" and self.practice.poll_metronome(now) and self._audio_ready:
                    self.audio.trigger_click()

                if self._audio_test_until > now and self._audio_ready:
                    self.audio.set_control(
                        AudioControl(
                            frequency=440.0,
                            active=True,
                            bow_speed=0.58,
                            pressure_proxy=0.45,
                            volume=self.settings.master_volume,
                            reverb=self.settings.reverb,
                        )
                    )
                elif self._audio_test_until:
                    self._audio_test_until = 0.0
                    self.audio.set_control(
                        AudioControl(
                            volume=self.settings.master_volume,
                            reverb=self.settings.reverb,
                        )
                    )

                result = self._latest_result
                camera_frame = result.image if result is not None else None
                camera_error = self._camera_error
                if (
                    snapshot is not None
                    and snapshot.error
                    and (camera_frame is None or now - snapshot.frame_time > 0.8)
                ):
                    camera_error = snapshot.error
                fps = snapshot.fps if snapshot is not None else 0.0
                canvas = self.renderer.render(
                    page=self.page,
                    camera_frame=camera_frame,
                    state=self.music.state,
                    profile=self.calibration,
                    settings=self.settings,
                    fps=fps,
                    audio_ready=self._audio_ready,
                    audio_error=self.audio.error,
                    camera_error=camera_error,
                    practice=self.practice,
                    instrument_hand=self._instrument_hand,
                    calibration_message=self._calibration_message,
                    recording=self._recording,
                    session_summary=self._session_summary(),
                    recent_sessions=self._session_history,
                    body_visible=self._body_visible,
                    hands_count=self._hands_count,
                )
                cv2.imshow(WINDOW, canvas)
                window_created = True
                key = cv2.waitKey(1) & 0xFF
                if not self._handle_key(key) or not self._window_visible():
                    break
        except KeyboardInterrupt:
            pass
        finally:
            exported = self._safe_shutdown()

        summary = self.music.summary()
        if exported:
            print("Saved session files:")
            for path in exported:
                print(f"  {path}")
        print("Session summary:")
        print(json.dumps(summary, indent=2))
        return summary
