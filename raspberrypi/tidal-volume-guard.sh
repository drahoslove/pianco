#!/bin/bash --

# put into /usr/local/bin/
#
# Keeps the Tidal Connect volume ("Master" softvol control on the DAC) off
# exact 0: at volume 0 the softvol in the tidal-connect container (old
# alsa-lib 1.1.3) lets ~40 unattenuated samples per second through, which
# sounds like a chainsaw. Level 1 is -90 dB (silent, see pi4.asound.conf)
# and has no such bug.
# Run by tidal-volume-guard.service while tidal-connect.service runs.

CARD=0
CONTROL=Master

fix() {
	local v
	v=$(amixer -c $CARD cget name=$CONTROL 2>/dev/null | sed -n 's/.*: values=//p')
	case "$v" in
	0,* | *,0 | 0) amixer -q -c $CARD cset name=$CONTROL 1,1 ;;
	esac
}

fix
# react to every change of the control (our own cset sets 1, so no loop)
stdbuf -oL amixer -c $CARD events | while read -r line; do
	case "$line" in
	*"name='$CONTROL'"*) fix ;;
	esac
done
