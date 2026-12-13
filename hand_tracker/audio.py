"""Procedural, bowed-string-inspired audio with an optional sounddevice output.

No copyrighted samples are bundled. The deterministic offline renderer is
also used by tests, and the PortAudio callback is isolated from camera/UI code.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class AudioControl:
    frequency: float = 440.0
    secondary_frequency: float = 0.0
    active: bool = False
    bow_speed: float = 0.0
    pressure_proxy: float = 0.45
    vibrato_cents: float = 0.0
    vibrato_rate: float = 5.0
    volume: float = 0.68
    reverb: float = 0.20


class BowedStringSynth:
    """A deterministic, polyphonic additive bowed-string timbre model.

    Harmonic roll-off, bow-dependent spectral brightness, continuous pitch
    glide, vibrato, a smooth envelope and a short feedback delay make this a
    genuine synthesized instrument voice rather than a sine-wave trigger.
    It is not a substitute for a licensed multi-sampled violin library.
    """

    def __init__(self, sample_rate: int = 48000, partials: int = 16):
        if sample_rate < 8000:
            raise ValueError("Sample rate must be at least 8 kHz")
        self.sample_rate = int(sample_rate)
        self.partials = max(8, int(partials))
        self.control = AudioControl()
        self._phase = np.zeros((2, self.partials), dtype=np.float64)
        self._frequency = np.array([440.0, 660.0], dtype=np.float64)
        self._secondary_mix = 0.0
        self._vibrato_phase = 0.0
        self._envelope = 0.0
        self._gain = 0.0
        self._rng = np.random.default_rng(0xA17A)
        delay_samples = max(128, int(self.sample_rate * 0.041))
        self._delay_left = np.zeros(delay_samples, dtype=np.float64)
        self._delay_right = np.zeros(delay_samples + int(self.sample_rate * 0.013), dtype=np.float64)
        self._delay_pos_left = 0
        self._delay_pos_right = 0

    @staticmethod
    def _clip(value, lower, upper):
        return max(lower, min(upper, float(value)))

    def set_control(self, control: AudioControl) -> None:
        self.control = control

    def render(self, frames: int, control: AudioControl | None = None) -> np.ndarray:
        """Render a stereo float32 block; callable without any audio device."""
        frames = int(frames)
        if frames <= 0:
            return np.zeros((0, 2), dtype=np.float32)
        control = control or self.control
        n = np.arange(1, frames + 1, dtype=np.float64)
        sr = float(self.sample_rate)

        primary = self._clip(control.frequency, 25.0, 5000.0)
        secondary = self._clip(control.secondary_frequency, 0.0, 5000.0)
        vibrato_depth = self._clip(control.vibrato_cents, 0.0, 45.0)
        vibrato_rate = self._clip(control.vibrato_rate, 3.0, 8.0)
        pressure = self._clip(control.pressure_proxy, 0.0, 1.0)
        speed = self._clip(control.bow_speed, 0.0, 1.0)
        volume = self._clip(control.volume, 0.0, 1.0)
        reverb = self._clip(control.reverb, 0.0, 0.8)

        vibrato = np.sin(2.0 * math.pi * vibrato_rate * n / sr + self._vibrato_phase)
        self._vibrato_phase = (self._vibrato_phase + 2.0 * math.pi * vibrato_rate * frames / sr) % (
            2.0 * math.pi
        )
        modulation = np.power(2.0, vibrato * vibrato_depth / 1200.0)

        secondary_target = 1.0 if secondary > 0.0 else 0.0
        secondary_tau = 0.012
        secondary_decay = np.exp(-n / (secondary_tau * sr))
        secondary_mix = secondary_target + (self._secondary_mix - secondary_target) * secondary_decay
        self._secondary_mix = float(secondary_mix[-1])

        mono = np.zeros(frames, dtype=np.float64)
        voice_count = 2 if secondary > 0.0 or self._secondary_mix > 1e-3 else 1
        if voice_count == 1:
            self._frequency[1] = primary
        for voice in range(voice_count):
            target = primary if voice == 0 or secondary <= 0.0 else secondary
            glide_tau = 0.035
            glide_decay = np.exp(-n / (glide_tau * sr))
            glide = target + (self._frequency[voice] - target) * glide_decay
            self._frequency[voice] = float(glide[-1])
            instantaneous = glide * modulation
            voice_mix = np.zeros(frames, dtype=np.float64)
            spectral_tilt = 5.5 + pressure * 13.0 + speed * 4.0
            for partial in range(self.partials):
                harmonic = partial + 1
                increments = (2.0 * math.pi * harmonic / sr) * instantaneous
                phase = self._phase[voice, partial] + np.cumsum(increments)
                weight = math.exp(-(harmonic - 1) / spectral_tilt) / (harmonic**0.72)
                voice_mix += np.sin(phase) * weight
                self._phase[voice, partial] = phase[-1] % (2.0 * math.pi)
            normalization = max(
                float(
                    np.sum([math.exp(-i / spectral_tilt) / ((i + 1) ** 0.72) for i in range(self.partials)])
                ),
                1e-6,
            )
            mix_weight = 1.0 - 0.34 * secondary_mix if voice == 0 else 0.34 * secondary_mix
            mono += voice_mix / normalization * mix_weight

        if control.active and speed > 0.0:
            bow_noise = self._rng.standard_normal(frames) * (0.0025 + 0.004 * pressure) * speed
            mono += bow_noise

        target_envelope = 1.0 if control.active and speed > 0.0 else 0.0
        tau = 0.020 if target_envelope else 0.115
        decay = np.exp(-n / (tau * sr))
        envelope = target_envelope + (self._envelope - target_envelope) * decay
        self._envelope = float(envelope[-1])

        target_gain = volume * (0.10 + 0.90 * (speed**0.72)) * (0.68 + 0.32 * pressure)
        if not control.active:
            target_gain = self._gain
        gain_tau = 0.012
        gain_decay = np.exp(-n / (gain_tau * sr))
        gain_curve = target_gain + (self._gain - target_gain) * gain_decay
        self._gain = float(gain_curve[-1])
        dry = mono * envelope * gain_curve * 0.29

        # Two short, low-feedback delay lines add a restrained room-like tail.
        idx_l = (self._delay_pos_left + np.arange(frames)) % len(self._delay_left)
        delayed_l = self._delay_left[idx_l].copy()
        self._delay_left[idx_l] = dry + delayed_l * 0.47
        self._delay_pos_left = int((self._delay_pos_left + frames) % len(self._delay_left))
        idx_r = (self._delay_pos_right + np.arange(frames)) % len(self._delay_right)
        delayed_r = self._delay_right[idx_r].copy()
        self._delay_right[idx_r] = dry + delayed_r * 0.43
        self._delay_pos_right = int((self._delay_pos_right + frames) % len(self._delay_right))

        left = dry + delayed_l * reverb * 0.36
        right = dry * 0.94 + delayed_r * reverb * 0.36
        stereo = np.column_stack((left, right))
        return np.clip(stereo, -0.98, 0.98).astype(np.float32, copy=False)


class AudioEngine:
    """Own the synth and optional sounddevice stream, away from the UI loop."""

    def __init__(self, sample_rate: int = 48000, blocksize: int = 256, device=None):
        self.synth = BowedStringSynth(sample_rate=sample_rate)
        self.sample_rate = int(sample_rate)
        self.blocksize = max(64, int(blocksize))
        self.device = device
        self.stream = None
        self.error: str | None = None
        self._control = AudioControl()
        self._tick_serial = 0
        self._seen_tick_serial = 0
        self._tick_frames = 0
        self._tick_accent = False

    @property
    def available(self) -> bool:
        return self.stream is not None

    def set_control(self, control: AudioControl) -> None:
        # Assignment of the immutable snapshot is atomic under CPython's GIL;
        # the callback never waits on the vision/UI thread.
        self._control = control

    def trigger_click(self, accented: bool = False) -> None:
        self._tick_accent = bool(accented)
        self._tick_serial += 1

    def _callback(self, outdata, frames, _time_info, _status):
        control = self._control
        block = self.synth.render(frames, control)
        if self._tick_serial != self._seen_tick_serial:
            self._seen_tick_serial = self._tick_serial
            self._tick_frames = max(1, int(self.sample_rate * 0.028))
        if self._tick_frames > 0:
            count = min(frames, self._tick_frames)
            t = np.arange(count, dtype=np.float64) / self.sample_rate
            frequency = 1760.0 if self._tick_accent else 1320.0
            click = np.sin(2.0 * math.pi * frequency * t) * np.exp(-t * 115.0) * 0.18
            block[:count, 0] += click.astype(np.float32)
            block[:count, 1] += click.astype(np.float32)
            self._tick_frames -= count
        outdata[:] = block

    def start(self) -> bool:
        """Start PortAudio if available; return False with a reason otherwise."""
        if self.available:
            return True
        try:
            import sounddevice as sd

            self.stream = sd.OutputStream(
                samplerate=self.sample_rate,
                channels=2,
                dtype="float32",
                blocksize=self.blocksize,
                device=self.device,
                callback=self._callback,
            )
            self.stream.start()
            self.error = None
            return True
        except Exception as exc:  # PortAudio and device errors vary by OS/backend.
            self.error = str(exc)
            if self.stream is not None:
                try:
                    self.stream.close()
                except Exception:
                    pass
            self.stream = None
            return False

    def stop(self) -> None:
        self.set_control(AudioControl())
        stream, self.stream = self.stream, None
        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass

    def render_offline(self, frames: int, control: AudioControl | None = None) -> np.ndarray:
        return self.synth.render(frames, control or self._control)

    @staticmethod
    def output_devices() -> list[dict]:
        try:
            import sounddevice as sd

            devices = sd.query_devices()
            return [
                {"index": index, "name": device["name"], "channels": int(device["max_output_channels"])}
                for index, device in enumerate(devices)
                if int(device["max_output_channels"]) > 0
            ]
        except Exception:
            return []
