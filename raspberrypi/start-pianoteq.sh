#!/bin/bash --

sudo cpufreq-set -g performance
# --midi-channel 16: listen only to gopiano's filtered output ('gopiano-out' port, see
#   gopiano -pianoteq-channel), which mutes the keys used as light-control shortcuts;
#   the piano itself sends on a different channel, so its direct connection is ignored
/home/pi/bin/pianoteq --headless --multicore max --serve 0.0.0.0:8081 --midi-channel 16 $@
# note port 8081 is https proxed on https://local.pian.co/jsonrpc by caddy