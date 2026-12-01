#!/usr/bin/env python3
# put into /usr/local/bin/
#
# Feeds WLED's sound reactive effects (the ♪/♫ ones, AudioReactive usermod)
# with what the Pi plays, instead of a microphone.
#
# Reads the audio from the Loopback card (pi4.asound.conf sends Tidal's stream
# there too), analyses it like WLED does (volume, 16 frequency bands, peaks,
# dominant frequency) and sends WLED "audio sync" packets (v2, port 11988).
# In WLED: Usermods -> AudioReactive -> enabled, Sync -> Receive.
# Run by wled-audio-sync.service while tidal-connect.service runs.

import os
import queue
import socket
import struct
import subprocess
import threading
import time

import numpy as np

WLED = os.environ.get("WLED_HOST", "192.168.1.3")
PORT = int(os.environ.get("WLED_AUDIO_PORT", "11988"))
DEVICE = os.environ.get("CAPTURE_DEVICE", "hw:Loopback,1,0")

RATE = 44100
HOP = RATE // 50  # 20 ms: one packet per hop
WINDOW = 1024  # fft size (23 ms, ~43 Hz per bin, like WLED's own)
SQUELCH_DB = -60.0  # below this (dBFS rms) it's silence
IDLE_AFTER = 5.0  # s of silence/no audio after which packets slow down to:
IDLE_PERIOD = 0.5  # (wled forgets the sync source after 2.5 s without packets)

# WLED's 16 GEQ channels (Hz), as in audio_reactive.cpp for 22050 Hz sampling
BANDS = [43, 86, 129, 216, 301, 430, 560, 818, 1120, 1421, 1895, 2412, 3015, 3704, 4479, 7106, 9259]
DAMP = [1.0] * 14 + [0.88, 0.70]
# WLED's "pink noise" correction: music has less energy in high bands
PINK = [1.70, 1.71, 1.73, 1.78, 1.68, 1.56, 1.55, 1.63, 1.79, 1.62, 1.80, 2.06, 2.47, 3.35, 6.83, 9.55]
BAND_RANGE_DB = 40.0  # dynamic range shown by the bands (below the loudest band)


def capture(out):
    """Raw stereo s16 hops from arecord into the out queue, restarting it if it dies."""
    while True:
        # small periods: get the audio as soon as the loopback has it (10 ms steps)
        cmd = ["arecord", "-q", "-D", DEVICE, "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "2",
               "--period-size", str(RATE // 100), "--buffer-size", str(RATE // 5)]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)  # "overrun!!!" while nothing plays
        nbytes = HOP * 4
        while True:
            data = p.stdout.read(nbytes)
            if len(data) < nbytes:
                break
            out.put(data)
        p.kill()
        p.wait()
        time.sleep(1)  # the loopback ends with an i/o error when playback stops: just reopen


class Analyser:
    def __init__(self):
        self.buf = np.zeros(WINDOW, dtype=np.float32)
        self.win = np.hanning(WINDOW).astype(np.float32)
        freqs = np.fft.rfftfreq(WINDOW, 1 / RATE)
        self.bins = [(int(np.searchsorted(freqs, lo)), max(int(np.searchsorted(freqs, hi)), int(np.searchsorted(freqs, lo)) + 1))
                     for lo, hi in zip(BANDS, BANDS[1:])]
        self.freqs = freqs
        self.vol_ref = 1e-3  # agc: slowly decaying recent maximum of rms
        self.band_ref = -40.0  # agc: slowly decaying recent maximum of band levels (dB)
        self.smooth = 0.0
        self.bass_avg = 0.0
        self.hops = 0
        self.last_peak = -100  # hop number

    def packet(self, hop):
        s = np.frombuffer(hop, dtype="<i2").astype(np.float32) / 32768.0
        mono = (s[0::2] + s[1::2]) * 0.5
        self.buf = np.concatenate((self.buf[len(mono):], mono))

        rms = float(np.sqrt(np.mean(mono * mono)) + 1e-9)
        silent = 20 * np.log10(rms) < SQUELCH_DB

        # volume, 0..255, normalised to the recent loudness (like WLED's AGC)
        self.vol_ref = max(rms, self.vol_ref * 0.999, 1e-3)  # ~1 s/dB decay
        raw = 0.0 if silent else min(255.0, 220.0 * rms / self.vol_ref)
        self.smooth += (raw - self.smooth) * (0.5 if raw > self.smooth else 0.15)

        # spectrum
        mag = np.abs(np.fft.rfft(self.buf * self.win)) / (WINDOW / 4)
        levels = np.array([mag[a:b].mean() * d * p for (a, b), d, p in zip(self.bins, DAMP, PINK)])
        db = 20 * np.log10(levels + 1e-9)
        self.band_ref = max(float(db.max()), self.band_ref - 0.02)  # ~1 dB/s decay
        bands = np.zeros(16) if silent else np.clip((db - (self.band_ref - BAND_RANGE_DB)) / BAND_RANGE_DB * 254, 0, 254)

        # dominant frequency and its magnitude
        lo = self.bins[0][0]
        top = lo + int(np.argmax(mag[lo:self.bins[-1][1]]))
        major = float(self.freqs[top])
        magnitude = 0.0 if silent else float(mag[top] / self.vol_ref * 64)

        # peak: bass hit well above the recent bass level
        bass = float(levels[:3].mean())
        self.hops += 1
        peak = (not silent and bass > 1.8 * self.bass_avg and bass > 1e-3 and self.hops - self.last_peak >= 8)  # 160 ms apart
        if peak:
            self.last_peak = self.hops
        self.bass_avg += (bass - self.bass_avg) * 0.1

        pkt = struct.pack("<6s2xffBB16sHff", b"00002\0", raw, self.smooth, 1 if peak else 0, 0,
                          bytes(int(b) for b in bands), 0, magnitude, max(major, 1.0))
        return pkt, silent


SILENCE = struct.pack("<6s2xffBB16sHff", b"00002\0", 0.0, 0.0, 0, 0, bytes(16), 0, 0.0, 1.0)


def main():
    print(f"wled-audio-sync: {DEVICE} -> {WLED}:{PORT}", flush=True)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    hops = queue.Queue(maxsize=50)
    threading.Thread(target=capture, args=(hops,), daemon=True).start()
    analyser = Analyser()
    quiet_since = time.monotonic()
    last_sent = 0.0
    pending_peak = False
    while True:
        try:
            pkt, silent = analyser.packet(hops.get(timeout=0.1))
        except queue.Empty:  # nothing playing
            pkt, silent = SILENCE, True
        # if hops queued up (a hiccup), analyse all of them but send only the
        # newest - wled takes one packet at a time, a burst would only delay
        # the fresh one. Keep a skipped peak.
        if pkt[16]:
            pending_peak = True
        if not hops.empty():
            continue
        if pending_peak:
            pkt = pkt[:16] + b"\x01" + pkt[17:]
            pending_peak = False
        now = time.monotonic()
        if not silent:
            quiet_since = now
        if now - quiet_since < IDLE_AFTER or now - last_sent >= IDLE_PERIOD:
            try:
                sock.sendto(pkt, (WLED, PORT))
                last_sent = now
            except OSError as e:
                print("send failed:", e, flush=True)
                time.sleep(1)


if __name__ == "__main__":
    main()
