"""Behavioral tests for calibrated fingerboard, bow and tracking-role logic."""

from __future__ import annotations

import math
import unittest

from hand_tracker.calibration import CalibrationProfile
from hand_tracker.instrument import (
    BowMotionTracker,
    FingerboardInterpreter,
    corrected_handedness,
    hand_for_side,
    hz_to_midi,
    midi_to_hz,
)


class LM:
    def __init__(self, x, y, z=0.0):
        self.x, self.y, self.z = x, y, z


def hand_at(index_tip=(0.5, 0.5), bend_index=False, center_y=0.5):
    hand = [LM(0.5, 0.55) for _ in range(21)]
    # Palm/MCP row; index-to-pinky span supplies the scale used for grip proxy.
    for idx, x in ((5, 0.45), (9, 0.48), (13, 0.52), (17, 0.55)):
        hand[idx] = LM(x, center_y)
    # Straight reference fingers are approximately collinear at their PIP joints.
    for mcp, pip, tip, x in ((5, 6, 8, 0.45), (9, 10, 12, 0.48), (13, 14, 16, 0.52), (17, 18, 20, 0.55)):
        hand[mcp] = LM(x, center_y)
        hand[pip] = LM(x, center_y - 0.035)
        hand[tip] = LM(x, center_y - 0.07)
    if bend_index:
        hand[5] = LM(index_tip[0] - 0.05, index_tip[1])
        hand[6] = LM(index_tip[0], index_tip[1])
        hand[8] = LM(index_tip[0], index_tip[1] + 0.04)
    # A conventional wrist/thumb base and an extended thumb tip.
    hand[0] = LM(0.5, center_y + 0.08)
    hand[2] = LM(0.43, center_y + 0.015)
    hand[4] = LM(0.40, center_y - 0.015)
    return hand


class CalibrationTests(unittest.TestCase):
    def test_anchor_capture_requires_separation(self):
        profile = CalibrationProfile()
        profile.capture("nut", (0.2, 0.5))
        with self.assertRaises(ValueError):
            profile.capture("bridge", (0.23, 0.5))
        profile.capture("bridge", (0.7, 0.5))
        self.assertTrue(profile.fingerboard_ready)

    def test_profile_round_trip(self):
        profile = CalibrationProfile(
            instrument_nut=(0.18, 0.57),
            instrument_bridge=(0.7, 0.55),
            bow_start=(0.2, 0.4),
            bow_end=(0.8, 0.4),
            handedness="left",
            updated_at=123.0,
        )
        restored = CalibrationProfile.from_dict(profile.to_dict())
        self.assertTrue(restored.complete)
        self.assertEqual(restored.handedness, "left")
        self.assertEqual(restored.instrument_nut, profile.instrument_nut)

    def test_invalid_calibration_coordinate_is_rejected(self):
        profile = CalibrationProfile()
        with self.assertRaises(ValueError):
            profile.capture("nut", (float("nan"), 0.5))


class FingerboardTests(unittest.TestCase):
    def setUp(self):
        self.profile = CalibrationProfile(
            instrument_nut=(0.2, 0.5),
            instrument_bridge=(0.8, 0.5),
            bow_start=(0.2, 0.4),
            bow_end=(0.8, 0.4),
        )
        self.board = FingerboardInterpreter()

    def test_open_string_frequencies_are_standard_violin_tuning(self):
        self.assertAlmostEqual(midi_to_hz(55), 196.0, places=2)
        self.assertAlmostEqual(midi_to_hz(62), 293.66, places=1)
        self.assertAlmostEqual(midi_to_hz(69), 440.0, places=4)
        self.assertAlmostEqual(midi_to_hz(76), 659.26, places=1)
        self.assertAlmostEqual(hz_to_midi(440), 69.0, places=5)

    def test_physical_string_length_map_produces_octave_at_half_length(self):
        midi = self.board.pitch_at((0.5, 0.5), 2, self.profile)
        self.assertAlmostEqual(midi, 81.0, places=5)

    def test_string_lane_selection_uses_calibrated_perpendicular_axis(self):
        length = 0.6
        spacing = length * 0.036
        self.assertEqual(self.board._coordinates((0.45, 0.5 - 1.5 * spacing), self.profile)[1], 0)
        self.assertEqual(self.board._coordinates((0.45, 0.5 - 0.5 * spacing), self.profile)[1], 1)
        self.assertEqual(self.board._coordinates((0.45, 0.5 + 0.5 * spacing), self.profile)[1], 2)
        self.assertEqual(self.board._coordinates((0.45, 0.5 + 1.5 * spacing), self.profile)[1], 3)

    def test_all_finger_landmarks_are_handled_and_open_hand_uses_open_string(self):
        note = self.board.update(hand_at(center_y=0.5), self.profile, now=1.0)
        self.assertIsNotNone(note)
        self.assertEqual(note.finger, "open")
        self.assertIn(note.string_name, {"G", "D", "A", "E"})
        self.assertGreater(note.confidence, 0.5)

    def test_bent_fingertip_selects_continuous_stopped_pitch(self):
        target = (0.47, 0.5 + 0.5 * 0.6 * 0.036)
        note = self.board.update(hand_at(target, bend_index=True, center_y=target[1]), self.profile, now=1.0)
        self.assertIsNotNone(note)
        self.assertEqual(note.finger, "index")
        self.assertGreater(note.midi, 69.0)
        self.assertTrue(math.isfinite(note.frequency))

    def test_tracking_loss_returns_no_note(self):
        self.assertIsNone(self.board.update([], self.profile, now=1.0))

    def test_tuning_is_configurable(self):
        self.board.set_tuning((57, 64, 71, 78))
        note = self.board.pitch_at((0.2, 0.5), 0, self.profile)
        self.assertEqual(note, 57.0)

    def test_vibrato_estimator_requires_repeated_pitch_reversals(self):
        self.board.vibrato.reset()
        depth = 0.0
        for frame in range(36):
            now = frame / 30.0
            midi = 69.0 + 0.20 * math.sin(2 * math.pi * 5 * now)
            depth, rate = self.board.vibrato.update(midi, now, "index")
        self.assertGreater(depth, 8.0)
        self.assertLessEqual(depth, 45.0)
        self.assertGreaterEqual(rate, 3.0)


class BowTests(unittest.TestCase):
    def setUp(self):
        self.profile = CalibrationProfile(bow_start=(0.2, 0.4), bow_end=(0.8, 0.4))
        self.tracker = BowMotionTracker(smoothing=0.0)

    def test_bow_motion_direction_and_speed(self):
        first = self.tracker.update(hand_at(center_y=0.5), self.profile, now=1.0)
        self.assertFalse(first.active)
        moved = hand_at(center_y=0.5)
        moved[0] = LM(0.6, 0.5)
        stroke = self.tracker.update(moved, self.profile, now=1.1)
        self.assertTrue(stroke.active)
        self.assertEqual(stroke.direction, 1)
        self.assertGreater(stroke.speed, 0.5)

    def test_stationary_bow_releases_and_tracking_loss_resets(self):
        self.tracker.update(hand_at(), self.profile, now=1.0)
        moved = hand_at()
        moved[0] = LM(0.6, 0.5)
        self.tracker.update(moved, self.profile, now=1.1)
        stopped = self.tracker.update(moved, self.profile, now=1.3)
        self.assertFalse(stopped.active)
        lost = self.tracker.update(None, self.profile, now=1.4)
        self.assertFalse(lost.active)
        self.assertEqual(lost.speed, 0.0)

    def test_direction_reverses_without_dropping_tracker_state(self):
        self.tracker.update(hand_at(), self.profile, now=1.0)
        hand = hand_at()
        hand[0] = LM(0.6, 0.5)
        self.assertEqual(self.tracker.update(hand, self.profile, now=1.1).direction, 1)
        hand[0] = LM(0.5, 0.5)
        result = self.tracker.update(hand, self.profile, now=1.2)
        self.assertEqual(result.direction, -1)

    def test_body_pose_wrist_provides_arm_motion_when_hand_is_occluded(self):
        pose = [LM(0.5, 0.5) for _ in range(33)]
        for landmark in pose:
            landmark.visibility = 1.0
        pose[16] = LM(0.3, 0.5)
        self.tracker.update(None, self.profile, now=1.0, pose=pose, side="Right")
        pose[16] = LM(0.4, 0.5)
        stroke = self.tracker.update(None, self.profile, now=1.1, pose=pose, side="Right")
        self.assertTrue(stroke.active)
        self.assertEqual(stroke.direction, 1)
        self.assertLess(stroke.confidence, 1.0)


class HandednessTests(unittest.TestCase):
    def test_unmirrored_mediapipe_labels_are_swapped(self):
        self.assertEqual(corrected_handedness("Left", mirrored_input=False), "Right")
        self.assertEqual(corrected_handedness("Left", mirrored_input=True), "Left")

    def test_hand_selection_uses_label_not_detector_order(self):
        left, right = hand_at(), hand_at()
        self.assertIs(hand_for_side([right, left], ["Right", "Left"], "Left", True), left)


if __name__ == "__main__":
    unittest.main(verbosity=2)
