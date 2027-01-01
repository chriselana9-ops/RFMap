#!/usr/bin/php

<?php

    /* GSM scanner */

    $gsm_json = [];

    // Call to show 900MHz GSM BTS
    $gsm900 = shell_exec('kal -s GSM900');

    // Process 900MHz scan results
    foreach(preg_split("/((\r?\n)|(\r\n?))/", (string) $gsm900) as $line)
    {
	if(preg_match('/chan:\s*(\d+)\s*\(([\d.]+)MHz[^)]*\)\s*power:\s*([-\d.]+)/i', $line, $matches))
	{
	    $gsm_json[] = array(
		'entity_id' => $matches[1],
		'name' => 'Canal '.$matches[1],
		'frequency' => $matches[2],
		'bandwidth' => 0.2,
		'rssi' => $matches[3],
		'extra' => []
	    );
	}
    }

    // Call to show 1800MHz GSM BTS
    $dcs1800 = shell_exec('kal -s DCS');

    // Process 1800MHz scan results
    foreach(preg_split("/((\r?\n)|(\r\n?))/", (string) $dcs1800) as $line)
    {
	if(preg_match('/chan:\s*(\d+)\s*\(([\d.]+)MHz[^)]*\)\s*power:\s*([-\d.]+)/i', $line, $matches))
	{
	    $gsm_json[] = array(
		'entity_id' => $matches[1],
		'name' => 'Canal '.$matches[1],
		'frequency' => $matches[2],
		'bandwidth' => 0.2,
		'rssi' => $matches[3],
		'extra' => []
	    );
	}
    }

    echo json_encode($gsm_json);
?>