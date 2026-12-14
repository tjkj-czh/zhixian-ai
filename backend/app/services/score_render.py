"""Export the same score to a General MIDI file and a stereo instrumental demo."""
import io
import logging
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np

from ..core.config import settings
from ..schemas import ScoreIR
from .audio_synth import midi_to_freq

PROGRAMS = {"piano": 0, "rhodes": 4, "vibes": 11, "organ": 18, "nylon": 24, "steel": 25,
            "clean_guitar": 27, "overdrive": 29, "bass": 33, "synth_bass": 39, "strings": 48,
            "trumpet": 56, "tuba": 58, "horn": 60, "sax": 65, "flute": 73, "synth": 81,
            "pad": 89, "zither": 107, "drums": 0}
MIX = ((104, 64, 20), (77, 79, 20), (88, 41, 14), (104, 64, 0), (92, 64, 5))
NATIVE_SAMPLE_RATE = 24000
FLUID_SAMPLE_RATE = 44100
logger = logging.getLogger(__name__)


def _vlq(number: int) -> bytes:
    out = [number & 127]
    while number > 127:
        number >>= 7
        out.insert(0, (number & 127) | 128)
    return bytes(out)


def _midi_track(events: list, end: int) -> bytes:
    previous = 0
    result = bytearray()
    for tick, _, data in sorted(events, key=lambda event: event[:2]):
        result += _vlq(tick - previous) + data
        previous = tick
    result += _vlq(end - previous) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(result)) + result


def midi_bytes(score: ScoreIR) -> bytes:
    tempo = score.tempo_map[0]["bpm"]
    numerator, denominator = (int(n) for n in score.meter_map[0]["meter"].split("/"))
    tempo_data = b"\xff\x51\x03" + round(60_000_000 / tempo).to_bytes(3, "big")
    meter = bytes((255, 88, 4, numerator, denominator.bit_length() - 1, 36 if denominator == 8 else 24, 8))
    end = _last_tick(score) + round(score.ppq * tempo / 60)
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(score.tracks) + 1, score.ppq)
    parts = [header, _midi_track([(0, 0, tempo_data), (0, 1, meter)], end)]
    for index, track in enumerate(score.tracks):
        channel = 9 if track.instrument == "drums" else index
        title = track.name.encode("utf8")
        events = [(0, -2, b"\xff\x03" + _vlq(len(title)) + title),
                  (0, -1, bytes((192 + channel, PROGRAMS[track.instrument])))]
        for control, value in zip((7, 10, 91), MIX[index]):
            events.append((0, -1, bytes((176 + channel, control, value))))
        for note in track.notes:
            events.extend(((note.start_tick, 1, bytes((144 + channel, note.pitch, note.velocity))),
                           (note.start_tick + note.duration_tick, 0, bytes((128 + channel, note.pitch, 0)))))
        parts.append(_midi_track(events, end))
    return b"".join(parts)


def _last_tick(score: ScoreIR) -> int:
    return max(note.start_tick + note.duration_tick for track in score.tracks for note in track.notes)


def _wav(samples: np.ndarray, sample_rate: int) -> bytes:
    samples[-sample_rate // 20:] *= np.linspace(1, 0, sample_rate // 20)[:, None]
    peak = np.max(np.abs(samples))
    if not np.isfinite(peak) or peak < 1e-6:
        raise ValueError("渲染结果没有可用的音频")
    samples *= .86 / peak
    stream = io.BytesIO()
    with wave.open(stream, "wb") as file:
        file.setparams((2, 2, sample_rate, 0, "NONE", "not compressed"))
        file.writeframes((samples * 32767).astype("<i2").tobytes())
    return stream.getvalue()


def _soundfont(midi: bytes, seconds: float) -> np.ndarray:
    bank = Path(settings.MUSIC_SOUNDFONT).expanduser().resolve(strict=True)
    with TemporaryDirectory(prefix="zx-score-") as folder:
        midi_path, output = Path(folder) / "score.mid", Path(folder) / "demo.wav"
        midi_path.write_bytes(midi)
        subprocess.run([
            settings.MUSIC_FLUIDSYNTH, "-ni", "-q", "-F", str(output), "-T", "wav", "-O", "s16",
            "-r", str(FLUID_SAMPLE_RATE), "-g", ".36", str(bank), str(midi_path),
        ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=True, timeout=9)
        with wave.open(str(output), "rb") as file:
            if (file.getnchannels(), file.getsampwidth(), file.getframerate()) != (2, 2, FLUID_SAMPLE_RATE):
                raise ValueError("Unsupported soundfont renderer format")
            return (np.frombuffer(file.readframes(round(seconds * FLUID_SAMPLE_RATE)), dtype="<i2")
                    .reshape(-1, 2).astype(np.float32) / 32768)


def _drum(pitch: int, rng: np.random.Generator) -> np.ndarray:
    rate = NATIVE_SAMPLE_RATE
    if pitch in (36, 41, 43, 45, 47):
        t = np.arange(round(rate * .30), dtype=np.float32) / rate
        fundamental = {36: 51, 41: 72, 43: 83, 45: 98, 47: 113}[pitch]
        phase = 2 * np.pi * (fundamental * t + 2.5 * (1 - np.exp(-41 * t)))
        return np.sin(phase) * np.exp(-15 * t)
    seconds = .34 if pitch in (46, 49) else .15
    t = np.arange(round(rate * seconds), dtype=np.float32) / rate
    noise = rng.uniform(-1, 1, len(t)).astype(np.float32)
    airy = noise - np.r_[0, noise[:-1]] * .86
    if pitch in (38, 39):
        return (.55 * airy + .45 * np.sin(2 * np.pi * 183 * t) * np.exp(-32 * t)) * np.exp(-26 * t)
    if pitch in (37, 76, 77):
        return (.20 * airy + .80 * np.sin(2 * np.pi * (1100 if pitch == 37 else 850) * t)) * np.exp(-59 * t)
    return .43 * airy * np.exp(-(13 if seconds > .2 else 33) * t)


def _tone(pitch: int, length: float, instrument: str) -> np.ndarray:
    rate = NATIVE_SAMPLE_RATE
    t = np.arange(round(rate * (length + .17)), dtype=np.float32) / rate
    f = midi_to_freq(pitch)
    phase = 2 * np.pi * f * t
    attack = .008
    if instrument in ("steel", "nylon", "clean_guitar", "zither", "piano", "rhodes", "vibes"):
        decay = 2.6 if instrument in ("nylon", "rhodes", "vibes") else 4.5
        partial = .22 if instrument in ("nylon", "rhodes", "vibes") else .36
        sound = np.sin(phase) * np.exp(-t * decay) + partial * np.sin(2.003 * phase) * np.exp(-t * 9)
        sound += .13 * np.sin(3.006 * phase) * np.exp(-t * 15)
        if instrument == "vibes":
            sound += .19 * np.sin(4.0 * phase) * np.exp(-t * 7)
    elif instrument in ("trumpet", "horn", "tuba"):
        attack = {"trumpet": .028, "horn": .056, "tuba": .08}[instrument]
        bright = {"trumpet": 1.0, "horn": .72, "tuba": .49}[instrument]
        phase += .10 * np.sin(2 * np.pi * 5.1 * t) * np.minimum(t * 4, 1)
        sound = np.sin(phase) + bright * (
            .53 * np.sin(2 * phase) + .31 * np.sin(3 * phase) + .17 * np.sin(4 * phase)
        )
        sound *= .83 + .17 * np.exp(-t * 5)
    elif instrument in ("strings", "pad", "flute", "sax"):
        attack = .05
        phase += .17 * np.sin(2 * np.pi * 5.3 * t) * np.minimum(t * 6, 1)
        partial = {"flute": .08, "sax": .34, "strings": .40, "pad": .29}[instrument]
        sound = np.sin(phase) + partial * np.sin(2 * phase) + partial * .5 * np.sin(3 * phase)
    elif instrument in ("synth", "overdrive", "organ"):
        sound = sum(np.sin(h * phase) / h for h in range(1, min(7, int(rate / (2 * f)) + 1)))
        sound = np.tanh(sound * (1.0 if instrument == "overdrive" else .62))
    else:
        sound = (.79 * np.sin(phase) + .18 * np.sin(2 * phase) + .10 * np.sin(3 * phase)) * (.77 + .23 * np.exp(-6 * t))
    envelope = np.minimum(t / attack, 1) * np.exp(-np.maximum(t - length, 0) / .041)
    return (sound * envelope).astype(np.float32)


def _native(score: ScoreIR, tick_seconds: float, seconds: float) -> np.ndarray:
    mix = np.zeros((round(seconds * NATIVE_SAMPLE_RATE), 2), dtype=np.float32)
    rng = np.random.default_rng(79)
    for index, track in enumerate(score.tracks):
        level = (.21, .073, .091, .19, .17)[index]
        pan = MIX[index][1] / 127
        stereo = np.sqrt([1 - pan, pan]).astype(np.float32)
        for note in track.notes:
            seconds_at = note.start_tick * tick_seconds
            start = round(seconds_at * NATIVE_SAMPLE_RATE)
            sound = (_drum(note.pitch, rng) if track.instrument == "drums" else
                     _tone(note.pitch, note.duration_tick * tick_seconds, track.instrument))
            sound *= level * (note.velocity / 100) ** 1.25
            audio = sound[:, None] * stereo
            mix[start:start + len(sound)] += audio[:len(mix) - start]
            if index in (0, 1, 2):
                delay = round(NATIVE_SAMPLE_RATE * (.087 + index * .021))
                start += delay
                mix[start:start + len(sound)] += .13 * audio[:max(0, len(mix) - start), ::-1]
    return np.tanh(1.35 * mix)


def render(score: ScoreIR, midi: bytes) -> tuple[bytes, dict]:
    tick_seconds = 60 / (score.tempo_map[0]["bpm"] * score.ppq)
    seconds = _last_tick(score) * tick_seconds + 1.0
    if settings.MUSIC_SOUNDFONT:
        try:
            samples = _soundfont(midi, seconds)
            data = _wav(samples, FLUID_SAMPLE_RATE)
            return data, {"renderer": "fluidsynth", "audio_kind": "instrumental_demo",
                          "duration": round(len(samples) / FLUID_SAMPLE_RATE, 2),
                          "sample_rate": FLUID_SAMPLE_RATE, "channels": 2, "size_bytes": len(data)}
        except (OSError, ValueError, subprocess.SubprocessError, wave.Error):
            logger.warning("SoundFont rendering failed, using the local instrumental synthesizer")
    samples = _native(score, tick_seconds, seconds)
    data = _wav(samples, NATIVE_SAMPLE_RATE)
    return data, {"renderer": "local-synth", "audio_kind": "instrumental_demo",
                  "duration": round(len(samples) / NATIVE_SAMPLE_RATE, 2),
                  "sample_rate": NATIVE_SAMPLE_RATE, "channels": 2, "size_bytes": len(data)}

