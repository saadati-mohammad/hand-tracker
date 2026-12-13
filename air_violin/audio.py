"""Real-time output and deterministic offline synthesis. No input audio streams."""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, log2, pi
from pathlib import Path
from time import monotonic
import wave

import numpy as np

from .instrument import FRESH_SECONDS, Performance, SILENCE, frequency
from .tracking import clamp


@dataclass(frozen=True)
class AudioControl:
    time: float = -10.0
    performance: Performance = SILENCE
    a4: float = 440.0
    volume: float = 0.7
    reverb: float = 0.12
    stereo: bool = True
    bpm: int = 0
    drone: float | None = None
    test_until: float = -10.0


class Mailbox:
    """Single immutable snapshot by reference; readers never wait for writers."""

    control = AudioControl()


class SoundFont:
    """Optional GM violin (bank 0, program 40) from a user-supplied SoundFont."""

    def __init__(self, path: str, rate: int):
        if not Path(path).is_file():
            raise ValueError("Select an existing GM SoundFont (.sf2).")
        import fluidsynth

        self.synth = fluidsynth.Synth(gain=0.8, samplerate=float(rate))
        self.keys = [None] * 4
        try:
            sf = self.synth.sfload(path, False)
            if sf < 0:
                raise ValueError("FluidSynth could not load that SoundFont.")
            for i in range(4):
                if self.synth.program_select(i, sf, 0, 40) == -1:
                    raise ValueError("SoundFont needs GM violin at bank 0, program 40.")
                self.synth.cc(i, 10, (46, 57, 70, 80)[i])
                self.synth.pitch_wheel_sens(i, 12)
        except BaseException:
            self.synth.delete()
            raise

    def mix(self, out, voices, a4, gain):
        s = self.synth
        for i, voice in enumerate(voices):
            key = self.keys[i]
            if voice is None:
                if key is not None:
                    s.noteoff(i, key)
                    self.keys[i] = None
                continue
            pitch = voice.pitch + 12 * log2(a4 / 440)
            if key is None or abs(pitch - key) > 11.6:
                if key is not None:
                    s.noteoff(i, key)
                key = round(pitch)
                self.keys[i] = key
                s.pitch_bend(i, round(clamp((pitch - key) / 12, -1, 0.9998) * 8192))
                s.noteon(i, key, round(54 + 72 * voice.level))
            else:
                s.pitch_bend(i, round(clamp((pitch - key) / 12, -1, 0.9998) * 8192))
            s.cc(i, 11, round(127 * clamp(voice.level)))
        out += s.get_samples(len(out)).reshape(-1, 2) * (gain / 32768.0)

    def close(self):
        self.synth.delete()


class Synth:
    """Bowed-wave harmonic tables with bridge/body coloration and stereo reflections.

    DSP is block-based and uses preallocated NumPy work buffers. Optional
    FluidSynth allocates one sample buffer per block; the default path does not.
    """

    SIZE = 2048
    BLOCK = 1024

    def __init__(self, rate=48000, font=None):
        self.rate = rate
        self.font = font
        self.tables = self._tables()
        self.phase = [0.] * 4
        self.amplitude = [0.] * 4
        self.hz = [196., 294., 440., 659.]
        self.pressure = [0.45] * 4
        self.previous_articulation = "Rest"
        self.grain = [0.] * 4
        self.frames = 0
        self.beat = 0
        self.bpm = 0
        self.drone_phase = 0.
        self.drone_amp = 0.
        self.drone_hz = 440.
        self.gain = 0.
        self.t = np.arange(self.BLOCK, dtype=np.float64)
        self.tmp = np.empty(self.BLOCK)
        self.aux = np.empty(self.BLOCK)
        self.envelope = np.empty(self.BLOCK)
        self.position = np.empty(self.BLOCK, dtype=np.intp)
        self.delay = np.zeros((round(rate * 0.071), 2), dtype=np.float32)
        self.delay_pos = 0

    def _tables(self):
        angle = (2 * pi / self.SIZE) * np.arange(self.SIZE + 1)
        tables = []
        for center, harmonics in zip((230, 410, 680, 1020, 1650, 2600, 4100), (28, 19, 12, 8, 5, 3, 2)):
            colors = []
            for bright in (False, True):
                signal = np.zeros_like(angle)
                for h in range(1, harmonics + 1):
                    hz = center * h
                    body = (0.48 + 0.54 * exp(-((hz - 530) / 260) ** 2)
                            + 0.46 * exp(-((hz - 2550) / 1050) ** 2))
                    strength = body * ((1.0 if h == 1 else abs(np.sin(pi * h * 0.14)) + 0.21)
                                       / (h ** (0.81 if bright else 1.38)))
                    signal += strength * np.sin(h * angle + (0.10 * (h - 1) % pi))
                colors.append(signal * (0.72 / np.max(np.abs(signal))))
            tables.append(tuple(colors))
        return tuple(tables)

    def render(self, out: np.ndarray, c: AudioControl, now: float):
        out.fill(0)
        live = 0 <= now - c.time <= FRESH_SECONDS
        perf = c.performance if live else SILENCE
        if live and now < c.test_until and not perf.voices:
            from .instrument import Voice
            perf = Performance((Voice(2, 69.0, 0.36),), articulation="Sustain")
        voices = [None] * 4
        for voice in perf.voices:
            voices[voice.string] = voice
        for i in range(0, len(out), self.BLOCK):
            self._block(out[i:i + self.BLOCK], c, perf, voices, live)

    def _block(self, out, c, perf, voices, live):
        n = len(out)
        t, tmp, aux, env, index = (x[:n] for x in (self.t, self.tmp, self.aux, self.envelope, self.position))
        gain = clamp(c.volume)
        if self.font:
            self.font.mix(out, voices, c.a4, 0.84)
        else:
            for i, voice in enumerate(voices):
                amp = self.amplitude[i]
                if voice is None and amp < 0.000025:
                    self.amplitude[i] = 0.
                    continue
                target = 0.30 * voice.level if voice else 0.
                hz = self.hz[i]
                if voice:
                    wanted = frequency(voice.pitch, c.a4)
                    # Pitch glide across blocks without resetting waveform phase.
                    new_hz = hz + (wanted - hz) * (1 - exp(-n / (self.rate * 0.012))) if amp > 0.001 else wanted
                    self.pressure[i] += 0.36 * (voice.pressure - self.pressure[i])
                    if (amp < 0.008 or (perf.articulation in ("Détaché", "Staccato")
                                        and self.previous_articulation != perf.articulation)):
                        self.grain[i] = 0.44 if perf.articulation == "Staccato" else 0.22
                else:
                    new_hz = hz
                self.hz[i] = new_hz
                avg_hz = (hz + new_hz) * 0.5 if amp > 0.001 else new_hz
                step = self.SIZE * avg_hz / self.rate
                np.multiply(t, step, out=tmp)
                tmp += self.phase[i]
                self.phase[i] = (self.phase[i] + n * step) % self.SIZE
                np.remainder(tmp, self.SIZE, out=tmp)
                index[:] = tmp
                tmp -= index  # linear interpolation between adjacent samples
                band = min(6, max(0, int(1.15 + log2(max(hz, new_hz) / 255) * 1.55)))
                dark, bright = self.tables[band]
                mix = clamp(self.pressure[i] * 0.7 + (voice.level if voice else 0.) * 0.3)
                np.take(dark, index, out=aux, mode="clip")
                np.take(bright, index, out=env, mode="clip")
                aux *= 1 - mix
                env *= mix
                aux += env
                index += 1
                np.take(dark, index, out=env, mode="clip")
                np.multiply(env, 1 - mix, out=env)
                np.subtract(env, aux, out=env)
                env *= tmp
                aux += env
                # Complete interpolation for the bright adjacent sample too.
                np.take(bright, index, out=env, mode="clip")
                env *= mix
                env *= tmp
                aux += env
                tau = (0.010 if perf.articulation == "Staccato" else 0.020) if target > amp else 0.046
                np.multiply(t, -1 / (self.rate * tau), out=env)
                np.exp(env, out=env)
                env *= amp - target
                env += target
                self.amplitude[i] = target + (amp - target) * exp(-n / (self.rate * tau))
                if self.grain[i] > 0.005:
                    np.multiply(t, (2 * pi * 1310 / self.rate), out=tmp)
                    tmp += (self.frames % self.rate) * (2 * pi * 1310 / self.rate)
                    np.sin(tmp, out=tmp)
                    tmp *= self.grain[i] * 0.31
                    aux += tmp
                    self.grain[i] *= exp(-n / (self.rate * 0.019))
                aux *= env
                np.multiply(aux, (0.94, 0.85, 0.73, 0.65)[i], out=tmp)
                out[:, 0] += tmp
                np.multiply(aux, (0.65, 0.73, 0.85, 0.94)[i], out=tmp)
                out[:, 1] += tmp
        self.previous_articulation = perf.articulation
        bpm = min(240, max(0, c.bpm)) if live else 0
        if bpm != self.bpm:
            self.beat = self.frames
            self.bpm = bpm
        if bpm:
            period = round(self.rate * 60 / bpm)
            np.add(t, self.frames - self.beat, out=tmp)
            np.remainder(tmp, period, out=tmp)
            np.multiply(tmp, 2 * pi * 970 / self.rate, out=aux)
            np.sin(aux, out=aux)
            tmp *= -130 / self.rate
            np.exp(tmp, out=tmp)
            aux *= tmp
            aux *= 0.105
            out[:, 0] += aux
            out[:, 1] += aux
        drone = c.drone if live else None
        target = 0.085 if drone is not None else 0.
        if drone is not None:
            self.drone_hz = frequency(drone, c.a4)
        if self.drone_amp > 0.000025 or target:
            step = self.drone_hz * 2 * pi / self.rate
            np.multiply(t, step, out=tmp)
            tmp += self.drone_phase
            self.drone_phase = (self.drone_phase + n * step) % (2 * pi)
            np.sin(tmp, out=aux)
            tmp *= 2
            np.sin(tmp, out=tmp)
            tmp *= .28
            aux += tmp
            np.multiply(t, -1 / (self.rate * 0.04), out=env)
            np.exp(env, out=env)
            env *= self.drone_amp - target
            env += target
            self.drone_amp = target + (self.drone_amp - target) * exp(-n / (self.rate * .04))
            aux *= env
            out[:, 0] += aux
            out[:, 1] += aux
        wet = clamp(c.reverb, 0., 0.45)
        pos = self.delay_pos
        remaining = len(self.delay) - pos
        for a, b, p in ((0, min(n, remaining), pos), (min(n, remaining), n, 0)):
            if b <= a:
                continue
            ring = self.delay[p:p + b - a]
            signal = out[a:b]
            for ch in (0, 1):
                work = tmp[:b - a]
                dry = aux[:b - a]
                dry[:] = signal[:, ch]
                np.multiply(ring[:, ch], wet, out=work)
                signal[:, ch] += work
                ring[:, ch] *= 0.28
                ring[:, ch] += dry
        self.delay_pos = (pos + n) % len(self.delay)
        if not c.stereo:
            np.add(out[:, 0], out[:, 1], out=tmp)
            tmp *= 0.5
            out[:, 0] = out[:, 1] = tmp
        np.multiply(t, -1 / (self.rate * 0.020), out=env)
        np.exp(env, out=env)
        env *= self.gain - gain
        env += gain
        np.multiply(out, env[:, None], out=out, casting="unsafe")
        self.gain = gain + (self.gain - gain) * exp(-n / (self.rate * 0.020))
        np.clip(out, -0.95, 0.95, out=out)
        self.frames += n


class Output:
    def __init__(self, mailbox, host=None):
        self.box = mailbox
        self.host = host
        self.stream = None
        self.font = None
        self.error = ""
        self.warning = ""
        self.underflows = 0
        self.rate = 0

    def open(self, settings):
        self.close()
        self.error = self.warning = ""
        self.underflows = 0
        try:
            if self.host is None:
                import sounddevice
                self.host = sounddevice
            host = self.host
            device = None if settings.device < 0 else settings.device
            info = host.query_devices(device, "output")
            self.rate = settings.sample_rate or int(info["default_samplerate"])
            channels = min(2, int(info["max_output_channels"]))
            host.check_output_settings(device=device, channels=channels, dtype="float32", samplerate=self.rate)
            if settings.backend == "SoundFont":
                try:
                    self.font = SoundFont(settings.soundfont, self.rate)
                except (ImportError, OSError, RuntimeError, ValueError, AttributeError) as exc:
                    self.warning = f"SoundFont unavailable; using built-in timbre: {exc}"
            synth = Synth(self.rate, self.font)
            mono = np.zeros((Synth.BLOCK, 2), dtype=np.float32)

            def callback(outdata, count, _time, status):
                if status.output_underflow:
                    self.underflows += 1
                snapshot, now = self.box.control, monotonic()
                try:
                    if channels == 2:
                        synth.render(outdata, snapshot, now)
                    else:
                        for i in range(0, count, Synth.BLOCK):
                            scratch = mono[:min(Synth.BLOCK, count - i)]
                            synth.render(scratch, snapshot, now)
                            np.add(scratch[:, 0], scratch[:, 1], out=outdata[i:i + len(scratch), 0])
                            outdata[i:i + len(scratch), 0] *= 0.5
                except Exception as exc:
                    self.error = f"Audio processing stopped: {exc}"
                    outdata.fill(0)
                    raise host.CallbackAbort from exc

            self.stream = host.OutputStream(device=device, channels=channels, samplerate=self.rate,
                                            blocksize=settings.block_size, dtype="float32", callback=callback,
                                            latency="low" if settings.low_latency else "high")
            self.stream.start()
            return True
        except Exception as exc:
            self.close()
            self.error = f"Audio unavailable: {exc}"
            return False

    def close(self):
        if self.stream is not None:
            stream, self.stream = self.stream, None
            try:
                stream.close()
            except (RuntimeError, OSError):
                pass
        if self.font is not None:
            font, self.font = self.font, None
            font.close()


def offline_wav(path, duration=2.0, rate=48000):
    from .instrument import Voice

    synth = Synth(rate)
    block = np.empty((256, 2), dtype=np.float32)
    with wave.open(str(path), "wb") as file:
        file.setparams((2, 2, rate, 0, "NONE", "not compressed"))
        for offset in range(0, int(duration * rate), len(block)):
            t = offset / rate
            p = (Performance((Voice(1, 62 + min(t * 2, 2), 0.62, 0.52),))
                 if t < duration * 0.72 else SILENCE)
            chunk = block[:min(len(block), int(duration * rate) - offset)]
            synth.render(chunk, AudioControl(t, p), t)
            file.writeframes((chunk * 32767).astype("<i2").tobytes())
