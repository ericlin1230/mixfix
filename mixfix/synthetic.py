"""Synthetic musical 4-stem generator & 'Bad Mix' degrader for testing without real FLAC files."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import soundfile as sf
from scipy import signal


def generate_synthetic_stems(duration_sec: float = 8.0, sr: int = 44100) -> Dict[str, np.ndarray]:
    """Generate a clean, musical 4-stem arrangement (vocals, drums, bass, other) at 120 BPM."""
    n = int(duration_sec * sr)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(42)

    beat_sec = 0.5  # 120 BPM

    # 1. BASS: warm saw/sine sub-bass playing C2 -> G1 -> A1 -> F1
    bass_freqs = [65.41, 49.00, 55.00, 43.65]
    bass_mono = np.zeros(n, dtype=np.float32)
    bar_sec = beat_sec * 4
    for i in range(int(np.ceil(duration_sec / bar_sec))):
        start = int(i * bar_sec * sr)
        end = min(n, int((i + 1) * bar_sec * sr))
        if start >= n:
            break
        seg_t = t[start:end] - t[start]
        f0 = bass_freqs[i % len(bass_freqs)]
        env = np.minimum(1.0, seg_t / 0.02) * np.exp(-seg_t * 0.4)
        wave = (
            0.7 * np.sin(2 * np.pi * f0 * seg_t)
            + 0.25 * np.sin(2 * np.pi * 2 * f0 * seg_t)
            + 0.1 * np.sin(2 * np.pi * 3 * f0 * seg_t)
        )
        bass_mono[start:end] = (wave * env * 0.38).astype(np.float32)
    bass = np.stack([bass_mono, bass_mono], axis=-1)

    # 2. DRUMS: Kick on 1 & 3, Snare on 2 & 4, Hi-hat on 8ths
    drums_l = np.zeros(n, dtype=np.float32)
    drums_r = np.zeros(n, dtype=np.float32)
    num_eighths = int(duration_sec / (beat_sec / 2))
    for step in range(num_eighths):
        idx = int(step * (beat_sec / 2) * sr)
        if idx >= n:
            break

        # Kick on steps 0, 4, 8, ...
        if step % 4 == 0:
            k_len = min(int(0.22 * sr), n - idx)
            kt = np.arange(k_len, dtype=np.float32) / sr
            pitch = 52.0 + 95.0 * np.exp(-kt * 32.0)
            phase = 2 * np.pi * np.cumsum(pitch) / sr
            kick = np.sin(phase) * np.exp(-kt * 14.0) * 0.65
            drums_l[idx : idx + k_len] += kick
            drums_r[idx : idx + k_len] += kick

        # Snare on steps 2, 6, 10, ...
        if step % 4 == 2:
            s_len = min(int(0.18 * sr), n - idx)
            st = np.arange(s_len, dtype=np.float32) / sr
            body = np.sin(2 * np.pi * 190.0 * st) * np.exp(-st * 22.0)
            noise = rng.standard_normal(s_len).astype(np.float32) * np.exp(-st * 18.0)
            snare = (0.35 * body + 0.45 * noise) * 0.55
            drums_l[idx : idx + s_len] += snare * 0.98
            drums_r[idx : idx + s_len] += snare * 1.02

        # Hi-hat on every 8th
        h_len = min(int(0.05 * sr), n - idx)
        ht = np.arange(h_len, dtype=np.float32) / sr
        hat_noise = rng.standard_normal(h_len).astype(np.float32) * np.exp(-ht * 65.0)
        sos_hp = signal.butter(2, 7000.0 / (sr * 0.5), btype="highpass", output="sos")
        hat = signal.sosfilt(sos_hp, hat_noise).astype(np.float32) * 0.22
        drums_l[idx : idx + h_len] += hat * 1.15
        drums_r[idx : idx + h_len] += hat * 0.85

    drums = np.stack([drums_l, drums_r], axis=-1)

    # 3. OTHER: Lush stereo synth pad + muddy mid-range chords
    chords = [
        [261.63, 329.63, 392.00],  # C major
        [196.00, 246.94, 293.66],  # G major
        [220.00, 261.63, 329.63],  # A minor
        [174.61, 220.00, 261.63],  # F major
    ]
    other_l = np.zeros(n, dtype=np.float32)
    other_r = np.zeros(n, dtype=np.float32)
    for i in range(int(np.ceil(duration_sec / bar_sec))):
        start = int(i * bar_sec * sr)
        end = min(n, int((i + 1) * bar_sec * sr))
        if start >= n:
            break
        seg_t = t[start:end] - t[start]
        env = np.minimum(1.0, seg_t / 0.08) * np.minimum(1.0, (seg_t[-1] - seg_t + 0.05) / 0.08)
        for note in chords[i % len(chords)]:
            # Slight detune L vs R for natural synth texture
            other_l[start:end] += (
                0.14 * np.sin(2 * np.pi * (note * 0.998) * seg_t)
                + 0.06 * np.sin(2 * np.pi * (note * 2.001) * seg_t)
                + 0.03 * np.sin(2 * np.pi * (note * 4.0) * seg_t)
            ) * env
            other_r[start:end] += (
                0.14 * np.sin(2 * np.pi * (note * 1.002) * seg_t)
                + 0.06 * np.sin(2 * np.pi * (note * 1.999) * seg_t)
                + 0.03 * np.sin(2 * np.pi * (note * 4.0) * seg_t)
            ) * env
    other = np.stack([other_l, other_r], axis=-1)

    # 4. VOCALS: Expressive formant-shaped vocal melody in the center (phrases with pauses)
    melody = [523.25, 587.33, 659.25, 587.33, 523.25, 440.0, 392.0, 523.25]
    vox_mono = np.zeros(n, dtype=np.float32)
    note_sec = beat_sec * 1.5
    for i in range(int(duration_sec / (beat_sec * 2))):
        start = int(i * beat_sec * 2 * sr)
        end = min(n, int(start + note_sec * sr))
        if start >= n:
            break
        seg_t = t[start:end] - t[start]
        f0 = melody[i % len(melody)]
        vibrato = 1.0 + 0.008 * np.sin(2 * np.pi * 5.5 * seg_t)
        phase = 2 * np.pi * np.cumsum(f0 * vibrato) / sr
        env = np.minimum(1.0, seg_t / 0.05) * np.minimum(1.0, (seg_t[-1] - seg_t + 0.02) / 0.08)
        # Harmonic stack approximating vocal formants (fundamental + 2nd..6th harmonics)
        voice = (
            0.45 * np.sin(phase)
            + 0.30 * np.sin(2 * phase)
            + 0.22 * np.sin(3 * phase)
            + 0.16 * np.sin(4 * phase)
            + 0.12 * np.sin(5 * phase)
        )
        vox_mono[start:end] = (voice * env * 0.28).astype(np.float32)
    vocals = np.stack([vox_mono, vox_mono], axis=-1)

    return {
        "vocals": vocals,
        "drums": drums,
        "bass": bass,
        "other": other,
    }


def create_bad_mix(
    stems: Dict[str, np.ndarray], sr: int = 44100
) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """Deliberately ruin a clean 4-stem arrangement with the 4 classic bad-mix flaws:
    1. Buried vocals (-9 dB)
    2. Weak, lifeless drums (-6 dB & muffled)
    3. Heavy 200-500 Hz mud (+9 dB resonant buildup on instruments/bass)
    4. Collapsed narrow mono stereo image
    """
    nyq = sr * 0.5
    sos_mud = signal.butter(
        2, [200.0 / nyq, 500.0 / nyq], btype="bandpass", output="sos"
    )

    bad_vocals = stems["vocals"] * 0.35  # ~ -9 dB buried
    bad_drums = stems["drums"] * 0.45  # weak drums

    # Pile up 200-500 Hz mud on `other` and `bass`
    mud_other = signal.sosfiltfilt(sos_mud, stems["other"], axis=0).astype(np.float32)
    bad_other = stems["other"] + mud_other * 2.2

    mud_bass = signal.sosfiltfilt(sos_mud, stems["bass"], axis=0).astype(np.float32)
    bad_bass = stems["bass"] + mud_bass * 1.8

    # Collapse everything to nearly mono (95% mono, 5% stereo)
    def _collapse_mono(arr: np.ndarray) -> np.ndarray:
        mid = 0.5 * (arr[:, 0] + arr[:, 1])
        side = 0.5 * (arr[:, 0] - arr[:, 1]) * 0.05
        return np.stack([mid + side, mid - side], axis=-1).astype(np.float32)

    bad_stems = {
        "vocals": _collapse_mono(bad_vocals),
        "drums": _collapse_mono(bad_drums),
        "bass": _collapse_mono(bad_bass),
        "other": _collapse_mono(bad_other),
    }

    bad_mix = bad_stems["vocals"] + bad_stems["drums"] + bad_stems["bass"] + bad_stems["other"]
    # Normalize softly so it's quiet & muddy (like an unmastered amateur bounce)
    peak = float(np.max(np.abs(bad_mix)) + 1e-8)
    scale = 0.45 / peak
    bad_mix = (bad_mix * scale).astype(np.float32)
    for k in bad_stems:
        bad_stems[k] = (bad_stems[k] * scale).astype(np.float32)

    return bad_mix, bad_stems


def write_demo_bad_mix_flac(path: Path, duration_sec: float = 8.0, sr: int = 44100) -> Path:
    """Write a synthetic bad-mix 24-bit FLAC file to disk."""
    stems = generate_synthetic_stems(duration_sec=duration_sec, sr=sr)
    bad_mix, _ = create_bad_mix(stems, sr=sr)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), bad_mix, sr, format="FLAC", subtype="PCM_24")
    return path
