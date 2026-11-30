#!/bin/bash --

# put into /usr/local/bin/

# Connects MIDI output of the Roland piano to the virtual MIDI input of gopiano.
# Safe to call repeatedly (already existing connection is fine).
#
# Called from two places, so it does not matter which one comes up first:
#  - connect-midi.sh       (Roland piano was turned on)
#  - gopiano.service       (gopiano was (re)started - its port is new, so it has no connections)
#
# usage: connect-gopiano.sh [seconds to wait for gopiano port, default 30]

GOPIANO_WAIT=${1:-30}
ROLAND_WAIT=5

# print "client:port" of the first MIDI port whose name contains $1
find_port() {
	aconnect -l | awk -v name="$1" '
		/^client [0-9]+:/ { client = $2; sub(":", "", client) }
		/^ +[0-9]+ '\''/ && index($0, name) { print client ":" $1; exit }
	'
}

# wait up to $2 seconds for the port named $1, print its address
wait_port() {
	local port
	for ((i = 0; i <= $2; i++)); do
		port=$(find_port "$1")
		[ -n "$port" ] && { echo "$port"; return 0; }
		sleep 1
	done
	return 1
}

ROLAND=$(wait_port "Roland" $ROLAND_WAIT) || {
	echo "Roland piano not present, nothing to connect"
	exit 0
}
# (trailing space: aconnect pads port names, so this won't match 'gopiano-out')
GOPIANO=$(wait_port "'gopiano " $GOPIANO_WAIT) || {
	echo "gopiano MIDI port not found after ${GOPIANO_WAIT}s, is gopiano.service running?"
	exit 1
}

out=$(aconnect "$ROLAND" "$GOPIANO" 2>&1)
if [ $? -eq 0 ] || [[ $out == *"already subscribed"* ]]; then
	echo "connected Roland ($ROLAND) -> gopiano ($GOPIANO)"
else
	echo "failed to connect Roland ($ROLAND) -> gopiano ($GOPIANO): $out"
	exit 1
fi
