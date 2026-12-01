# Tidal Connect on the Pi (while the piano is off)

Uses https://github.com/GioF71/tidal-connect (reviewed at commit 05ea5d7),
which runs Tidal's closed-source receiver (image `edgecrush3r/tidal-connect`).

Setup:

    sudo apt-get install docker.io docker-compose
    git clone https://github.com/GioF71/tidal-connect ~/tidal-connect
    cp env ~/tidal-connect/.env
    cp docker-compose.override.yaml ~/tidal-connect/
    cp pi4.asound.conf ~/tidal-connect/userconfig/
    sudo cp ../tidal-volume.sh /usr/local/bin/
    sudo cp ../tidal-connect.service ../tidal-volume.service /etc/systemd/system/
    sudo systemctl daemon-reload && sudo systemctl enable --now tidal-connect tidal-volume

Sound reactive WLED effects (optional; WLED 16 Ethernet build, which includes
AudioReactive: Usermods -> AudioReactive -> enabled, Sync -> Receive):

    sudo apt-get install python3-numpy
    sudo cp ../snd-aloop.conf /etc/modprobe.d/
    echo snd-aloop | sudo tee /etc/modules-load.d/snd-aloop.conf
    sudo modprobe snd-aloop
    sudo cp ../wled-audio-sync.py /usr/local/bin/
    sudo cp ../wled-audio-sync.service /etc/systemd/system/
    sudo systemctl daemon-reload && sudo systemctl enable --now wled-audio-sync

Notes:
- Port 2019 is needed by Tidal Connect (host network); Caddy's admin API
  defaults to it, so the Caddyfile has a global `{ admin localhost:2999 }`.
- Volume: the Tidal app's slider changes the ALSA control `Master`; the
  container's softvol is not used (`pi4.asound.conf` plays straight to the
  DAC) because its old alsa-lib (1.1.3) pops at volume 0 and attenuating in
  16 bit loses resolution. tidal-volume.service (../tidal-volume.sh) mirrors
  `Master` to the DAC's hardware volume `Digital` (range set in
  tidal-volume.service, now -66..0 dB) and resets it to 0 dB for pianoteq.
  Volume 0 is the bottom of the range rather than the DAC's mute, which pops.
- Pause pops slightly: Tidal stops its stream, which stops the DAC's clock.
  Keeping the DAC running through dmix + a silent stream avoided it, but
  dmix in the container's old alsa-lib caused audible artefacts, so it was
  reverted.
- Pianoteq and Tidal take turns on the DAC: see pianoteq.service /
  tidal-connect.service (ExecCondition) and connect-midi.sh / disconnect-midi.sh.
- Sound reactive lights: `pi4.asound.conf` plays to the DAC and, the same
  samples, to the Loopback card; wled-audio-sync.py reads the loopback and
  sends WLED audio sync packets (volume, 16 bands, peaks). The loopback runs
  on the system clock so the lights get the audio in 10 ms steps (on the
  DAC's clock it came in Tidal's 125 ms periods and lagged). Fixing the DAC's
  period with dshare instead breaks the output: Tidal (PortAudio) probes it
  at other rates, fails and falls back to the plain DAC.
