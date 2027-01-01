#!/bin/bash
# Plugin Karma Detector

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
probe="$(shuf -n 1 "$DIR/frutas.lst")$(shuf -n 1 "$DIR/frutas.lst")" # Generate random probe from file

/usr/sbin/mdk3 wlan0mon p -e "$probe" &

/usr/sbin/tcpdump -l -i wlan0mon -e -s 256 type mgt subtype probe-resp 2>/dev/null | grep -F -- "$probe" | while read -r b; do
    datos=( $b )
    php -r 'echo json_encode([["entity_id" => $argv[1] ?? "", "name" => $argv[2] ?? "", "frequency" => 0, "bandwidth" => 20.0, "rssi" => 0, "extra" => ["Karma" => "1"]]]) . "\n";' -- "${datos[10]}" "${datos[21]}"
    break
done
killall -9 mdk3 2>/dev/null || true
