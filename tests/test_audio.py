"""Offline DSP tests; these do not require PortAudio or speakers."""

from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

from hand_tracker.audio import AudioControl, AudioEngine, BowedStringSynth


class AudioSynthesisTests(unittest.TestCase):
    def test_render_produces_finite_stereo_audio_for_bowed_note(self):
        synth = BowedStringSynth(sample_rate=24000)
        block = synth.render(
            4096,
            AudioControl(
                frequency=440.0,
                active=True,
                bow_speed=0.72,
                pressure_proxy=0.65,
                volume=0.8,
                reverb=0.15,
            ),
        )
        self.assertEqual(block.shape, (4096, 2))
        self.assertEqual(block.dtype, np.float32)
        self.assertTrue(np.isfinite(block).all())
        self.assertGreater(float(np.sqrt(np.mean(block**2))), 0.01)

    def test_fundamental_tracks_pitch_and_continuous_glide(self):
        synth = BowedStringSynth(sample_rate=24000)
        active = AudioControl(
            frequency=440.0, active=True, bow_speed=0.8, pressure_proxy=0.5, volume=1.0, reverb=0.0
        )
        synth.render(4096, active)
        block = synth.render(8192, active)
        mono = block[:, 0]
        spectrum = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
        frequencies = np.fft.rfftfreq(len(mono), 1 / synth.sample_rate)
        peak = frequencies[int(np.argmax(spectrum[15:])) + 15]
        self.assertAlmostEqual(peak, 440.0, delta=6.0)

        glide = AudioControl(
            frequency=494.0, active=True, bow_speed=0.8, pressure_proxy=0.5, volume=1.0, reverb=0.0
        )
        glided = synth.render(2048, glide)
        self.assertTrue(np.isfinite(glided).all())
        self.assertGreater(float(np.sqrt(np.mean(glided**2))), 0.01)

    def test_faster_bow_increases_energy(self):
        low = BowedStringSynth(sample_rate=24000)
        high = BowedStringSynth(sample_rate=24000)
        low_control = AudioControl(
            frequency=196.0, active=True, bow_speed=0.18, pressure_proxy=0.45, volume=0.8, reverb=0.0
        )
        high_control = AudioControl(
            frequency=196.0, active=True, bow_speed=0.90, pressure_proxy=0.45, volume=0.8, reverb=0.0
        )
        a = low.render(8192, low_control)
        b = high.render(8192, high_control)
        self.assertGreater(float(np.sqrt(np.mean(b**2))), float(np.sqrt(np.mean(a**2))))

    def test_note_release_fades_without_stuck_audio(self):
        synth = BowedStringSynth(sample_rate=24000)
        active = AudioControl(
            frequency=330.0, active=True, bow_speed=0.8, pressure_proxy=0.5, volume=1.0, reverb=0.0
        )
        synth.render(6000, active)
        synth.render(6000, active)
        release = AudioControl(
            frequency=330.0, active=False, bow_speed=0.0, pressure_proxy=0.5, volume=1.0, reverb=0.0
        )
        early = synth.render(1200, release)
        tail = synth.render(12000, release)
        self.assertGreater(float(np.sqrt(np.mean(early**2))), 0.001)
        self.assertLess(float(np.sqrt(np.mean(tail[-2048:] ** 2))), 0.002)

    def test_secondary_string_is_polyphonic(self):
        synth = BowedStringSynth(sample_rate=24000)
        control = AudioControl(
            frequency=196.0,
            secondary_frequency=293.66,
            active=True,
            bow_speed=0.8,
            pressure_proxy=0.6,
            volume=0.8,
            reverb=0.0,
        )
        synth.render(4096, control)
        block = synth.render(8192, control)
        spectrum = np.abs(np.fft.rfft(block[:, 0] * np.hanning(len(block))))
        frequencies = np.fft.rfftfreq(len(block), 1 / synth.sample_rate)
        low_peak = frequencies[(frequencies > 185) & (frequencies < 207)][
            np.argmax(spectrum[(frequencies > 185) & (frequencies < 207)])
        ]
        high_peak = frequencies[(frequencies > 280) & (frequencies < 310)][
            np.argmax(spectrum[(frequencies > 280) & (frequencies < 310)])
        ]
        self.assertAlmostEqual(low_peak, 196.0, delta=5.0)
        self.assertAlmostEqual(high_peak, 293.66, delta=6.0)

    def test_audio_engine_offline_api_is_available_without_device(self):
        engine = AudioEngine(sample_rate=24000)
        output = engine.render_offline(256, AudioControl(active=True, bow_speed=0.5))
        self.assertEqual(output.shape, (256, 2))
        self.assertTrue(np.isfinite(output).all())
        engine.stop()

    def test_double_stop_voice_fades_out_smoothly(self):
        synth = BowedStringSynth(sample_rate=24000)
        double_stop = AudioControl(
            frequency=196.0,
            secondary_frequency=293.66,
            active=True,
            bow_speed=0.8,
            pressure_proxy=0.6,
            volume=0.8,
            reverb=0.0,
        )
        for _ in range(20):
            last = synth.render(256, double_stop)
        self.assertGreater(synth._secondary_mix, 0.99)

        single_note = AudioControl(
            frequency=196.0,
            active=True,
            bow_speed=0.8,
            pressure_proxy=0.6,
            volume=0.8,
            reverb=0.0,
        )
        fade = synth.render(256, single_note)
        self.assertLess(synth._secondary_mix, 0.99)
        self.assertGreater(synth._secondary_mix, 0.0)
        self.assertLess(float(np.max(np.abs(fade[0] - last[-1]))), 0.01)
        for _ in range(100):
            synth.render(256, single_note)
        self.assertLess(synth._secondary_mix, 1e-3)

    def test_audio_device_failure_is_reported_without_raising(self):
        def unavailable(**_kwargs):
            raise RuntimeError("no output device")

        engine = AudioEngine()
        with mock.patch.dict(sys.modules, {"sounddevice": SimpleNamespace(OutputStream=unavailable)}):
            self.assertFalse(engine.start())
        self.assertIn("no output device", engine.error)
        self.assertFalse(engine.available)
        engine.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
