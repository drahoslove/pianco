#!/bin/bash --

# put into /usr/local/bin/

# THIS file should be called after Roland piano is connected (turned on)
# defined by rules in /etc/udev/rules.d/20-midi.rules
# (started via systemd-run, so it is not limited by udev's sandbox/timeouts)

# connect roland piano with gopiano (waits for both ports to appear)
/usr/local/bin/connect-gopiano.sh

# connect tablet with roland piano (if tablet is connected)
# `aconnect -l` to check right values
ROLAND=$( aconnect -l  | grep Roland  | head -n 1 | awk '{ print $2 }' | sed 's/://' )
ANDROID=$( aconnect -l | grep Android | head -n 1 | awk '{ print $2 }' | sed 's/://' )
if [ -n "$ROLAND" ] && [ -n "$ANDROID" ]; then
	aconnect $ANDROID:0 $ROLAND:0
	aconnect $ROLAND:0 $ANDROID:0
fi

# the DAC is free for pianoteq only after tidal connect is stopped
/bin/systemctl stop tidal-connect
/bin/systemctl start pianoteq

# turn on the leds (retry until gopiano http api is up)
/usr/bin/curl -s -m 15 --retry 10 --retry-connrefused --retry-delay 1 http://127.0.0.1:1212/wled/on

echo "Roland ON  `date +'%Y-%m-%d %H:%M:%S'`" >> /home/pi/roland.event.log

true
