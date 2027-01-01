#!/usr/bin/env python3
"""RFMap plugin that sweeps a frequency range with rtl_power_fftw and detects active RF signals."""

import json
import math
import os
import shutil
import statistics
import subprocess
import sys

DEFAULT_FREQ_RANGE = "433000000:447000000"
DEFAULT_THRESHOLD_DB = 10.0
DEFAULT_STRONG_SNR_DB = 20.0
DEFAULT_BINS = 512
DEFAULT_TIME_SEC = 1.0


def find_rtl_power_fftw():
    """Locate the rtl_power_fftw binary on PATH or in ~/.local/bin."""
    binary = shutil.which("rtl_power_fftw")
    if binary:
        return binary
    fallback = os.path.expanduser("~/.local/bin/rtl_power_fftw")
    if os.path.isfile(fallback) and os.access(fallback, os.X_OK):
        return fallback
    return None


def parse_freq_hz(value):
    """Parse a frequency string like '433000000', '433.92M', '145k', or '1.2G' into Hz."""
    text = value.strip()
    if not text:
        raise ValueError("Empty frequency value")

    multipliers = {
        "g": 1_000_000_000.0,
        "m": 1_000_000.0,
        "k": 1_000.0,
    }
    suffix = text[-1].lower()
    if suffix in multipliers:
        number = float(text[:-1])
        hz = number * multipliers[suffix]
    else:
        hz = float(text)

    if not math.isfinite(hz) or hz <= 0:
        raise ValueError(f"Invalid frequency value: {value}")
    return hz


def parse_freq_range(spec):
    """Parse 'start:end' or a single center frequency (sweeps +/- 1 MHz) into 'start:end' Hz."""
    text = (spec or DEFAULT_FREQ_RANGE).strip()
    if ":" in text:
        parts = text.split(":", 1)
        start_hz = parse_freq_hz(parts[0])
        end_hz = parse_freq_hz(parts[1])
        if end_hz <= start_hz:
            raise ValueError(f"End frequency must be greater than start frequency: {spec}")
    else:
        center_hz = parse_freq_hz(text)
        span_half_hz = 1_000_000.0
        start_hz = max(1.0, center_hz - span_half_hz)
        end_hz = center_hz + span_half_hz
    return f"{int(round(start_hz))}:{int(round(end_hz))}"


def classify_band(freq_mhz):
    """Return a rough human-readable RF band label for a frequency in MHz."""
    bands = [
        (87.5, 108.0, "FM Broadcast"),
        (108.0, 137.0, "Airband"),
        (144.0, 148.0, "2m Amateur"),
        (156.0, 162.1, "Marine VHF"),
        (314.0, 316.0, "ISM 315 MHz"),
        (430.0, 440.0, "70cm / ISM 433 MHz"),
        (446.0, 446.2, "PMR446"),
        (440.0, 470.0, "UHF"),
        (863.0, 870.0, "ISM 868 MHz"),
        (902.0, 928.0, "ISM 915 MHz"),
    ]
    for low, high, label in bands:
        if low <= freq_mhz <= high:
            return label
    return "Other"


def parse_spectrum(output):
    """Parse rtl_power_fftw stdout lines into sorted (frequency_hz, power_db) tuples."""
    bins = {}
    for raw_line in (output or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        try:
            freq_hz = float(parts[0])
            power_db = float(parts[1])
        except ValueError:
            continue
        if not (math.isfinite(freq_hz) and math.isfinite(power_db)):
            continue
        # Keep the strongest reading if duplicate bins appear across sweeps/hops.
        if freq_hz not in bins or power_db > bins[freq_hz]:
            bins[freq_hz] = power_db
    return sorted(bins.items(), key=lambda item: item[0])


def detect_signals(spectrum, threshold_db=DEFAULT_THRESHOLD_DB, strong_snr_db=DEFAULT_STRONG_SNR_DB):
    """Detect and cluster active RF signals rising threshold_db above the median noise floor."""
    if not spectrum:
        return []

    powers = [power for _, power in spectrum]
    noise_floor_db = statistics.median(powers)
    cutoff_db = noise_floor_db + threshold_db

    diffs = [
        spectrum[i][0] - spectrum[i - 1][0]
        for i in range(1, len(spectrum))
        if spectrum[i][0] > spectrum[i - 1][0]
    ]
    bin_width_hz = statistics.median(diffs) if diffs else 0.0
    max_gap_hz = bin_width_hz * 1.5 if bin_width_hz > 0 else 0.0

    clusters = []
    current = []
    for freq_hz, power_db in spectrum:
        if power_db >= cutoff_db:
            if current and (max_gap_hz == 0.0 or (freq_hz - current[-1][0]) > max_gap_hz):
                clusters.append(current)
                current = [(freq_hz, power_db)]
            else:
                current.append((freq_hz, power_db))
        elif current:
            clusters.append(current)
            current = []
    if current:
        clusters.append(current)

    detections = []
    for cluster in clusters:
        peak_hz, peak_power = max(cluster, key=lambda item: item[1])
        start_hz = cluster[0][0]
        end_hz = cluster[-1][0]
        peak_mhz = peak_hz / 1_000_000.0
        bandwidth_mhz = max(bin_width_hz, end_hz - start_hz + bin_width_hz) / 1_000_000.0
        snr_db = peak_power - noise_floor_db
        is_strong = snr_db >= strong_snr_db
        freq_label = f"{peak_mhz:.3f}"

        detections.append({
            "entity_id": freq_label,
            "name": f"{'Strong Signal' if is_strong else 'Signal'} {freq_label} MHz",
            "frequency": round(peak_mhz, 6),
            "bandwidth": round(bandwidth_mhz, 6),
            "rssi": round(peak_power, 2),
            "extra": {
                "noise_floor_db": round(noise_floor_db, 2),
                "snr_db": round(snr_db, 2),
                "start_mhz": round(start_hz / 1_000_000.0, 6),
                "end_mhz": round(end_hz / 1_000_000.0, 6),
                "bins": len(cluster),
                "band": classify_band(peak_mhz),
                "status": "strong" if is_strong else "active",
            },
        })

    detections.sort(key=lambda item: item["extra"]["snr_db"], reverse=True)
    return detections


def build_command(binary, freq_range, bins, time_sec, gain=None, device=None):
    """Build the rtl_power_fftw command list."""
    cmd = [binary, "-f", freq_range, "-b", str(bins), "-t", str(time_sec)]
    if gain is not None and gain != "":
        cmd.extend(["-g", str(gain)])
    if device is not None and device != "":
        cmd.extend(["-d", str(device)])
    return cmd


def main():
    binary = find_rtl_power_fftw()
    if not binary:
        print("rtl_power_fftw binary not found on PATH or in ~/.local/bin", file=sys.stderr)
        return 1

    freq_arg = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("RFMAP_FREQ_RANGE", DEFAULT_FREQ_RANGE)
    try:
        freq_range = parse_freq_range(freq_arg)
        threshold_db = float(os.environ.get("RFMAP_THRESHOLD_DB", DEFAULT_THRESHOLD_DB))
        bins = int(os.environ.get("RFMAP_BINS", DEFAULT_BINS))
        time_sec = float(os.environ.get("RFMAP_TIME_SEC", DEFAULT_TIME_SEC))
        if bins < 2 or bins % 2 != 0:
            raise ValueError("RFMAP_BINS must be an even integer >= 2")
        if time_sec <= 0 or not math.isfinite(time_sec):
            raise ValueError("RFMAP_TIME_SEC must be a positive number")
        if threshold_db < 0 or not math.isfinite(threshold_db):
            raise ValueError("RFMAP_THRESHOLD_DB must be a non-negative number")
    except ValueError as exc:
        print(f"Invalid frequency scanner configuration: {exc}", file=sys.stderr)
        return 1

    cmd = build_command(
        binary,
        freq_range,
        bins,
        time_sec,
        gain=os.environ.get("RFMAP_GAIN"),
        device=os.environ.get("RFMAP_DEVICE"),
    )

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError as exc:
        print(f"Failed to run rtl_power_fftw: {exc}", file=sys.stderr)
        return 1

    if proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"rtl_power_fftw exited with code {proc.returncode}"
        print(err, file=sys.stderr)
        return proc.returncode

    spectrum = parse_spectrum(proc.stdout)
    detections = detect_signals(spectrum, threshold_db=threshold_db)
    print(json.dumps(detections))
    return 0


if __name__ == "__main__":
    sys.exit(main())
