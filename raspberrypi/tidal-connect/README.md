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

Notes:
- Port 2019 is needed by Tidal Connect (host network); Caddy's admin API
  defaults to it, so the Caddyfile has a global `{ admin localhost:2999 }`.
- Volume: the Tidal app's slider changes the ALSA control `Master`; the
  container's softvol is not used (`pi4.asound.conf` is a plain plug to the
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
