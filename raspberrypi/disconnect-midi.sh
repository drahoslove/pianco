#!/bin/bash --

# put into /usr/local/bin/

# THIS file should be called after Roland piano is disconnected (turned off)
# defined by rules in /etc/udev/rules.d/20-midi.rules
# (started via systemd-run, so it is not limited by udev's sandbox/timeouts)

/usr/bin/curl -s -m 15 http://127.0.0.1:1212/wled/off

/bin/systemctl stop pianoteq
# DAC is free now: let it play music from the Tidal app
/bin/systemctl start --no-block tidal-connect

echo "Roland OFF `date +'%Y-%m-%d %H:%M:%S'`" >> /home/pi/roland.event.log

true
