# Tidal Connect on the Pi (while the piano is off)

Uses https://github.com/GioF71/tidal-connect (reviewed at commit 05ea5d7),
which runs Tidal's closed-source receiver (image `edgecrush3r/tidal-connect`).

Setup:

    sudo apt-get install docker.io docker-compose
    git clone https://github.com/GioF71/tidal-connect ~/tidal-connect
    cp env ~/tidal-connect/.env
    cp docker-compose.override.yaml ~/tidal-connect/
    cp pi4.asound.conf ~/tidal-connect/userconfig/
    sudo cp ../tidal-volume-guard.sh /usr/local/bin/
    sudo cp ../tidal-connect.service ../tidal-volume-guard.service /etc/systemd/system/
    sudo systemctl daemon-reload && sudo systemctl enable --now tidal-connect tidal-volume-guard

Notes:
- Port 2019 is needed by Tidal Connect (host network); Caddy's admin API
  defaults to it, so the Caddyfile has a global `{ admin localhost:2999 }`.
- `pi4.asound.conf` limits the volume to -24 dB at 100 % (-90 dB at the bottom) (the AG03 input
  clipped at full scale) and uses the `Master` softvol control, which is the
  one the Tidal app's volume slider changes.
- Volume 0 bug: at softvol value 0 the container's old alsa-lib (1.1.3)
  passes ~40 unattenuated samples per second (harsh "chainsaw" popping).
  tidal-volume-guard.service (../tidal-volume-guard.sh) watches the control
  and turns 0 into 1, which is -90 dB with this asound.conf, i.e. silent.
- Pianoteq and Tidal take turns on the DAC: see pianoteq.service /
  tidal-connect.service (ExecCondition) and connect-midi.sh / disconnect-midi.sh.
