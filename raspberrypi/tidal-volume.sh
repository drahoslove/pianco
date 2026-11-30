#!/bin/bash --

# put into /usr/local/bin/
#
# Tidal Connect volume through the DAC's hardware volume ("Digital") instead of
# the softvol inside the tidal-connect container. That softvol (old alsa-lib
# 1.1.3) pops at volume 0, and attenuating in 16 bit leaves only ~7 bits at
# usual listening levels; the DAC's own volume has neither problem.
#
# The Tidal app's volume slider changes the ALSA control "Master" (through the
# container's speaker controller); this script mirrors it to "Digital":
#   Master 0..255 -> MIN_DB..MAX_DB  =>  Digital (0.5 dB steps, 207 = 0 dB)
# Master 0 is MIN_DB, not the DAC's mute: engaging the mute pops slightly.
#
# usage:
#   tidal-volume.sh create   make sure "Master" exists (ExecStartPre of tidal-connect.service)
#   tidal-volume.sh reset    Digital back to 0 dB for pianoteq (after tidal, before pianoteq)
#   tidal-volume.sh          mirror Master -> Digital until killed (tidal-volume.service)

CARD=0
MASTER=Master
HW=Digital
HW_0DB=207 # Digital value of 0 dB
# volume range of the Tidal slider, whole dB; set in tidal-volume.service
MIN_DB=${MIN_DB:--66} # at Master 0
MAX_DB=${MAX_DB:-0}   # at Master 255

# "Master" is a user control which only exists after some softvol created it;
# create it by briefly opening a softvol on the null device
create() {
	amixer -c $CARD cget name=$MASTER >/dev/null 2>&1 && return
	local conf
	conf=$(mktemp)
	cat >"$conf" <<CONF
pcm.tidalmaster {
	type softvol
	slave.pcm "null"
	control { name "$MASTER"; card $CARD }
}
CONF
	head -c 4410 /dev/zero |
		ALSA_CONFIG_PATH=/usr/share/alsa/alsa.conf:$conf aplay -q -D tidalmaster -t raw -f S16_LE -c 2 -r 44100
	rm -f "$conf"
	amixer -q -c $CARD cset name=$MASTER 64,64 # start quiet-ish (-73 dB)
}

reset() {
	amixer -q -c $CARD sset $HW $HW_0DB
}

last=""
mirror() {
	local v d
	v=$(amixer -c $CARD cget name=$MASTER 2>/dev/null | sed -n 's/.*: values=\([0-9]*\).*/\1/p')
	[ -z "$v" ] && return
	d=$((HW_0DB + 2 * MIN_DB + (v * 2 * (MAX_DB - MIN_DB) + 127) / 255))
	if [ "$d" != "$last" ]; then
		amixer -q -c $CARD sset $HW $d && last=$d
	fi
}

case "$1" in
create) create ;;
reset) reset ;;
"")
	create
	mirror
	stdbuf -oL amixer -c $CARD events | while read -r line; do
		case "$line" in
		*"name='$MASTER'"*) mirror ;;
		esac
	done
	;;
*)
	echo "usage: $0 [create|reset]" >&2
	exit 1
	;;
esac
