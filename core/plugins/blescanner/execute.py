#!/usr/bin/env python3
import subprocess
import time
import re
import json

def main():

    with open("/tmp/blescan", "w+") as f:
        btmon_devices=subprocess.Popen(['btmon'], stdout=f) #, shell=True, stdout=subprocess.PIPE,preexec_fn=os.setsid)
        macs=subprocess.Popen(['/usr/bin/hcitool', 'lescan'], shell=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(7)
        macs.kill()
        btmon_devices.kill()
        macs.wait()
        btmon_devices.wait()

    with open("/tmp/blescan", "r") as f:
        devices=f.read()
        
    partes1 = re.split("HCI Event",devices)
    partesValidas = [parte for parte in partes1 if isValid(parte)]
    devices = [parseDevice(parte) for parte in partesValidas]
    
    # Filtramos duplicados
    devices_by_id = {}
    for device in devices:
        devices_by_id[device['entity_id']] = device
        
    # Sacamos resultados por stdout
    print(json.dumps(list(devices_by_id.values())))
        

def isValid(data):
    fields = set()
    for line in data.splitlines():
        if "Address:" in line:
            fields.add("address")
        if "Name (complete):" in line:
            fields.add("name")
        if "RSSI:" in line:
            fields.add("rssi")
    return len(fields) == 3

def parseDevice(data):
    device = {}
    device['frequency'] = 2400
    device['bandwidth'] = 1
    device['extra'] = []
    for line in data.splitlines():
        if "Address:" in line:
            device['entity_id'] = line.strip().split()[1]
        if "Name (complete):" in line:
            device['name'] = line.strip().split(":", 1)[1].strip()
        if "RSSI:" in line:
            device['rssi'] = float(line.strip().split()[1])
            
    return device
    
    
if __name__ == '__main__':
    main()


#HCI Event:([\s\S]*)[\s\S]*>
#[\s\S]*Address: ([0-9A-F]{2}(?::[0-9A-F]{2}){5})[\s\S]*Name \(complete\): (.*)[\s\S]*RSSI: (-\d*) dBm

#    f.close()
