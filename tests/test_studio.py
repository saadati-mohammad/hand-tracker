"""Practice, state, persistence, UI rendering and worker integration tests."""

from __future__ import annotations

import contextlib
import io
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
from types import SimpleNamespace

import numpy as np

from hand_tracker.calibration import CalibrationProfile
from hand_tracker import __main__ as cli_mod
from hand_tracker.instrument import BowMovement, FingerNote
from hand_tracker.music import MusicController, PerformanceState
from hand_tracker.practice import PracticeSession, midi_name
from hand_tracker.settings import StudioSettings
from hand_tracker.storage import read_json, write_json
from hand_tracker import studio as studio_mod
from hand_tracker.studio import StudioApp
from hand_tracker.studio_render import HEIGHT, WIDTH, StudioRenderer
from hand_tracker.tracking import TrackingWorker


class LM:
    def __init__(self, x, y):
        self.x, self.y = x, y


class PracticeTests(unittest.TestCase):
    def test_open_strings_advance_only_when_pitch_is_close(self):
        session = PracticeSession()
        session.select("open")
        self.assertEqual(session.target_label, "G3")
        self.assertFalse(session.observe(58.0, True, 1.0))
        self.assertEqual(session.attempts, 1)
        self.assertEqual(session.target_index, 0)
        self.assertTrue(session.observe(55.2, True, 1.2))
        self.assertEqual(session.target_label, "D4")
        self.assertEqual(session.hits, 1)

    def test_practice_release_allows_same_note_to_be_scored_again(self):
        session = PracticeSession()
        session.select("open")
        session.observe(55.0, True, 1.0)
        session.observe(None, False, 1.1)
        self.assertTrue(session.observe(62.0, True, 1.2))
        self.assertEqual(session.hits, 2)

    def test_metronome_ticks_at_configured_interval(self):
        session = PracticeSession(bpm=60)
        session.metronome = True
        self.assertTrue(session.poll_metronome(10.0))
        self.assertFalse(session.poll_metronome(10.2))
        self.assertTrue(session.poll_metronome(11.01))

    def test_note_names_cover_standard_open_strings(self):
        self.assertEqual([midi_name(n) for n in (55, 62, 69, 76)], ["G3", "D4", "A4", "E5"])


class SettingsPersistenceTests(unittest.TestCase):
    def test_packaged_recordings_default_to_the_user_data_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                mock.patch.object(cli_mod.sys, "frozen", True, create=True),
                mock.patch("hand_tracker.storage.user_data_dir", return_value=root),
            ):
                self.assertEqual(Path(cli_mod._default_outdir(None)), root / "recordings")
            self.assertEqual(cli_mod._default_outdir("custom-output"), "custom-output")

    def test_studio_settings_round_trip_and_clamp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prefs.json"
            settings = StudioSettings(
                camera_index=2,
                mirror=False,
                handedness="left",
                master_volume=1.5,
                reverb=-0.1,
                master_tuning_cents=25,
                audio_sample_rate=44100,
                audio_blocksize=512,
                tuning=[53, 60, 67, 74],
            )
            settings.save(path)
            restored = StudioSettings.load(path)
            self.assertEqual(restored.camera_index, 2)
            self.assertFalse(restored.mirror)
            self.assertEqual(restored.handedness, "left")
            self.assertEqual(restored.master_volume, 1.0)
            self.assertEqual(restored.reverb, 0.0)
            self.assertEqual(restored.master_tuning_cents, 25)
            self.assertEqual(restored.audio_sample_rate, 44100)
            self.assertEqual(restored.audio_blocksize, 512)
            self.assertEqual(restored.tuning, (53, 60, 67, 74))
            invalid = StudioSettings(audio_sample_rate=12345, audio_blocksize=73)
            self.assertEqual(invalid.audio_sample_rate, 48000)
            self.assertEqual(invalid.audio_blocksize, 256)

    def test_atomic_json_helper_and_corrupt_file_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.json"
            write_json(path, {"ok": True})
            self.assertEqual(read_json(path, {}), {"ok": True})
            path.write_text("{bad", encoding="utf-8")
            self.assertEqual(read_json(path, {"fallback": True}), {"fallback": True})


class MusicControllerTests(unittest.TestCase):
    def test_bow_and_finger_state_produce_audio_control(self):
        controller = MusicController(sensitivity=0.5)
        settings = StudioSettings()
        finger = FingerNote(69.0, 440.0, "A4", 2, "A", "index", 0.95)
        bow = BowMovement(active=True, direction=1, speed=0.7, pressure_proxy=0.6, confidence=0.96)
        state, audio = controller.update(finger, bow, 1.0, settings)
        self.assertTrue(state.playing)
        self.assertEqual(state.note_label, "A4")
        self.assertTrue(audio.active)
        self.assertAlmostEqual(audio.frequency, 440.0, places=3)
        self.assertGreater(controller.notes_played, 0)

    def test_missing_bow_releases_audio_control(self):
        controller = MusicController()
        settings = StudioSettings()
        finger = FingerNote(69.0, 440.0, "A4", 2, "A", "open", 0.9)
        bow = BowMovement(active=True, speed=0.7, confidence=0.95)
        controller.update(finger, bow, 1.0, settings)
        state, audio = controller.update(finger, BowMovement(), 1.1, settings)
        self.assertFalse(state.playing)
        self.assertFalse(audio.active)

    def test_higher_tracking_sensitivity_accepts_lower_confidence_landmarks(self):
        settings = StudioSettings()
        finger = FingerNote(69.0, 440.0, "A4", 2, "A", "index", 0.42)
        bow = BowMovement(active=True, speed=0.7, confidence=0.9)
        conservative, _ = MusicController(sensitivity=0.0).update(finger, bow, 1.0, settings)
        sensitive, _ = MusicController(sensitivity=1.0).update(finger, bow, 1.0, settings)
        self.assertFalse(conservative.playing)
        self.assertTrue(sensitive.playing)

    def test_master_tuning_updates_primary_and_secondary_display_pitch(self):
        settings = StudioSettings(master_tuning_cents=100.0)
        finger = FingerNote(69.0, 440.0, "A4", 2, "A", "index", 0.95, secondary_midi=76.0)
        bow = BowMovement(active=True, direction=1, speed=0.7, confidence=0.95)
        state, control = MusicController().update(finger, bow, 1.0, settings)
        self.assertEqual(state.note_label, "A#4")
        self.assertEqual(state.secondary_note, "F5")
        self.assertAlmostEqual(control.frequency, 466.16, delta=0.1)
        self.assertAlmostEqual(control.secondary_frequency, 698.46, delta=0.1)


class SettingsInputTests(unittest.TestCase):
    def test_audio_and_tracking_settings_hotkeys_update_runtime_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            app.page = "settings"
            with mock.patch.object(app, "_reconfigure_audio") as reconfigure:
                app._handle_key(ord("b"))
                app._handle_key(ord("f"))
            self.assertEqual(app.settings.audio_blocksize, 512)
            self.assertEqual(app.settings.audio_sample_rate, 96000)
            self.assertEqual(reconfigure.call_count, 2)
            app._handle_key(ord(","))
            self.assertAlmostEqual(app.settings.tracking_sensitivity, 0.53)
            self.assertAlmostEqual(app.music.sensitivity, 0.53)
            app._handle_key(ord("."))
            self.assertAlmostEqual(app.settings.tracking_sensitivity, 0.58)
            app.settings.master_tuning_cents = 95.0
            app._handle_key(ord("t"))
            self.assertEqual(app.settings.master_tuning_cents, 100.0)
            app._handle_key(ord("t"))
            self.assertEqual(app.settings.master_tuning_cents, 100.0)
            app._handle_key(ord("y"))
            self.assertEqual(app.settings.master_tuning_cents, 95.0)

    def test_reconfigure_restarts_audio_with_saved_format_and_device(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = StudioSettings(audio_sample_rate=44100, audio_blocksize=512, audio_device=3)
            app = StudioApp(
                settings=settings,
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            created = []

            class FakeAudioEngine:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs
                    self.error = None
                    created.append(self)

                def start(self):
                    return True

                def stop(self):
                    pass

            with mock.patch.object(studio_mod, "AudioEngine", FakeAudioEngine):
                app._reconfigure_audio()

            self.assertTrue(app._audio_ready)
            self.assertEqual(
                created[-1].kwargs,
                {"sample_rate": 44100, "blocksize": 512, "device": 3},
            )
            saved = StudioSettings.load(root / "settings.json")
            self.assertEqual(saved.audio_sample_rate, 44100)
            self.assertEqual(saved.audio_blocksize, 512)


class RendererTests(unittest.TestCase):
    def test_home_and_live_screens_render_at_desktop_resolution(self):
        renderer = StudioRenderer()
        profile = CalibrationProfile()
        home = renderer.render("home", profile=profile, settings=StudioSettings())
        live = renderer.render(
            "live",
            camera_frame=np.zeros((120, 160, 3), dtype=np.uint8),
            profile=profile,
            settings=StudioSettings(),
        )
        self.assertEqual(home.shape, (HEIGHT, WIDTH, 3))
        self.assertEqual(live.shape, (HEIGHT, WIDTH, 3))
        self.assertGreater(int(home.sum()), 0)
        self.assertGreater(int(live.sum()), 0)

    def test_calibration_screen_renders_in_headless_opencv(self):
        renderer = StudioRenderer()
        output = renderer.render(
            "calibration",
            camera_frame=np.zeros((240, 320, 3), dtype=np.uint8),
            profile=CalibrationProfile(),
            settings=StudioSettings(),
            calibration_message="Move your hand into view",
        )
        self.assertEqual(output.dtype, np.uint8)
        self.assertEqual(output.shape[0], HEIGHT)


class StudioIntegrationTests(unittest.TestCase):
    @staticmethod
    def _hand(wrist_x):
        hand = [LM(wrist_x, 0.5) for _ in range(21)]
        for mcp, pip, tip, offset in (
            (5, 6, 8, -0.045),
            (9, 10, 12, -0.015),
            (13, 14, 16, 0.015),
            (17, 18, 20, 0.045),
        ):
            x = wrist_x + offset
            hand[mcp] = LM(x, 0.50)
            hand[pip] = LM(x, 0.46)
            hand[tip] = LM(x, 0.42)
        hand[0] = LM(wrist_x, 0.58)
        hand[2] = LM(wrist_x - 0.06, 0.54)
        hand[4] = LM(wrist_x - 0.09, 0.49)
        return hand

    def test_two_hand_tracking_state_drives_bowed_audio_control(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            app.calibration = CalibrationProfile(
                instrument_nut=(0.2, 0.5),
                instrument_bridge=(0.8, 0.5),
                bow_start=(0.2, 0.4),
                bow_end=(0.8, 0.4),
            )
            app.page = "live"
            app._audio_ready = True
            for sequence, (timestamp, bow_x) in enumerate(((1.0, 0.3), (1.1, 0.4)), start=1):
                result = SimpleNamespace(
                    hands=[self._hand(0.45), self._hand(bow_x)],
                    handedness=["Left", "Right"],
                    pose=None,
                    image=np.zeros((32, 48, 3), dtype=np.uint8),
                )
                snapshot = SimpleNamespace(
                    sequence=sequence, frame=result, frame_time=timestamp, fps=25.0, error=None
                )
                app._update_tracking(snapshot, timestamp)
            self.assertTrue(app.music.state.playing)
            self.assertTrue(app.audio._control.active)
            self.assertGreater(app.audio._control.frequency, 100.0)
            app.audio.stop()
            app.recorder.close()


class _FakeCapture:
    def __init__(self):
        self.released = False
        self.count = 0

    def read(self):
        self.count += 1
        if self.count > 4:
            time.sleep(0.005)
        return True, np.zeros((16, 24, 3), dtype=np.uint8)

    def get(self, property_id):
        return 320.0 if property_id == 3 else 240.0

    def set(self, _property_id, _value):
        return True

    def release(self):
        self.released = True


class _FakeTracker:
    def process(self, image, _timestamp):
        return SimpleNamespace(image=image, hands=[], handedness=[], pose=None)

    def close(self):
        self.closed = True


class StudioRunIntegrationTests(unittest.TestCase):
    def test_entering_a_performance_starts_a_fresh_timed_session(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            previous = app.music
            previous.notes_played = 3
            app._enter_page("live")
            self.assertIsNot(app.music, previous)
            self.assertEqual(app.music.notes_played, 0)
            self.assertEqual(app.page, "live")
            self.assertFalse(app._saved_session)

    def test_desktop_loop_starts_and_shuts_down_with_fake_devices(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cap = _FakeCapture()
            tracker = _FakeTracker()
            key_iter = iter([13, ord("q")])
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            with (
                mock.patch.object(studio_mod, "open_camera", return_value=cap),
                mock.patch.object(studio_mod, "Tracker", return_value=tracker),
                mock.patch.object(studio_mod.cv2, "imshow"),
                mock.patch.object(studio_mod.cv2, "destroyAllWindows"),
                mock.patch.object(studio_mod.cv2, "getWindowProperty", return_value=1),
                mock.patch.object(studio_mod.cv2, "waitKey", side_effect=lambda _delay: next(key_iter)),
                mock.patch.object(app.audio, "start", return_value=False),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                summary = app.run()
            self.assertEqual(summary["played_notes"], 0)
            self.assertTrue(cap.released)
            self.assertTrue(tracker.closed)
            self.assertTrue((root / "settings.json").exists())

    def test_closing_the_window_stops_the_application_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cap = _FakeCapture()
            tracker = _FakeTracker()
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            with (
                mock.patch.object(studio_mod, "open_camera", return_value=cap),
                mock.patch.object(studio_mod, "Tracker", return_value=tracker),
                mock.patch.object(studio_mod.cv2, "imshow"),
                mock.patch.object(studio_mod.cv2, "destroyAllWindows"),
                mock.patch.object(studio_mod.cv2, "waitKey", side_effect=[13]),
                mock.patch.object(studio_mod.cv2, "getWindowProperty", side_effect=[1, 0]),
                mock.patch.object(app.audio, "start", return_value=False),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                app.run()
            self.assertTrue(cap.released)
            self.assertTrue(tracker.closed)
            self.assertEqual(app.page, "live")

    def test_tracking_loss_clears_stale_note_and_reports_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            app.music.state = PerformanceState(
                playing=False, note_label="A4", string_name="A", finger="index", midi=69.0, frequency=440.0
            )
            app._release_audio(1.0, "Waiting for tracking")
            self.assertEqual(app.music.state.note_label, "--")
            self.assertIsNone(app.music.state.midi)
            self.assertEqual(app.music.state.status, "Waiting for tracking")
            self.assertFalse(app.audio._control.active)

    def test_shutdown_closes_devices_when_local_saves_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = StudioApp(
                settings=StudioSettings(),
                outdir=root / "recordings",
                settings_path=root / "settings.json",
                calibration_path=root / "calibration.json",
                session_path=root / "sessions.json",
            )
            resources = SimpleNamespace(worker_stopped=False, tracker_closed=False, camera_released=False)

            class FakeWorker:
                def stop(_self):
                    resources.worker_stopped = True

            class FakeTracker:
                def close(_self):
                    resources.tracker_closed = True

            class FakeCamera:
                def release(_self):
                    resources.camera_released = True

            app.worker = FakeWorker()
            app.tracker = FakeTracker()
            app.cap = FakeCamera()
            with (
                mock.patch.object(app, "_persist_session", side_effect=OSError("read-only config")),
                mock.patch.object(app, "_save_preferences", side_effect=OSError("read-only config")),
                mock.patch.object(app.audio, "stop"),
                mock.patch.object(studio_mod.cv2, "destroyAllWindows"),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                app._safe_shutdown()
            self.assertTrue(resources.worker_stopped)
            self.assertTrue(resources.tracker_closed)
            self.assertTrue(resources.camera_released)
            self.assertIsNone(app.worker)
            self.assertIsNone(app.tracker)
            self.assertIsNone(app.cap)


class TrackingWorkerTests(unittest.TestCase):
    def test_worker_publishes_newest_frame_and_stops_capture(self):
        cap = _FakeCapture()
        worker = TrackingWorker(cap, _FakeTracker(), mirror=False)
        worker.start()
        deadline = time.monotonic() + 1.0
        snapshot = worker.latest()
        while snapshot.sequence < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
            snapshot = worker.latest()
        worker.stop()
        self.assertGreaterEqual(snapshot.sequence, 2)
        self.assertIsNotNone(snapshot.frame)
        self.assertTrue(cap.released)


if __name__ == "__main__":
    unittest.main(verbosity=2)
