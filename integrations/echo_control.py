"""Scoped Echo controller: keeps Home Assistant OAuth credentials out of output."""
import argparse
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT=Path(os.environ.get('HA_CREDENTIAL_DIR', str(Path.home()/'.config/hermes-home-assistant')))
FILE=ROOT/'oauth.json'
BASE=os.environ.get('HA_BASE_URL', 'https://home-assistant.example.invalid:8444').rstrip('/')
if not BASE.startswith('https://'):
    raise RuntimeError('HA_BASE_URL must use HTTPS')
PREFIX=os.environ.get('ECHO_ENTITY_PREFIX', 'your_echo_dot')

def store(data):
    tmp=FILE.with_suffix('.new')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f)
    os.replace(tmp,FILE)

def token():
    if FILE.stat().st_mode & 0o077:raise RuntimeError('Credential file permissions must be owner-only.')
    data=json.loads(FILE.read_text())
    if data.get('expires_at',0)<time.time()+60:
        form=urllib.parse.urlencode({'grant_type':'refresh_token','refresh_token':data['refresh_token'],'client_id':data['client_id']}).encode()
        req=urllib.request.Request(BASE+'/auth/token',data=form,headers={'Content-Type':'application/x-www-form-urlencoded'})
        with urllib.request.urlopen(req,timeout=20) as r:refreshed=json.load(r)
        data.update(refreshed)
        data['expires_at']=time.time()+refreshed.get('expires_in',1800)
        store(data)
    return data['access_token']

def request(path,access,payload=None):
    req=urllib.request.Request(BASE+path,data=json.dumps(payload).encode() if payload is not None else None,headers={'Authorization':'Bearer '+access,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)

def status(access):
    result={}
    for label,entity in [('connectivity','binary_sensor.'+PREFIX+'_connectivity'),('speaker','media_player.'+PREFIX),('speak','notify.'+PREFIX+'_speak'),('announce','notify.'+PREFIX+'_announce'),('do_not_disturb','switch.'+PREFIX+'_do_not_disturb')]:
        obj=request('/api/states/'+entity,access)
        item={'entity_id':entity,'state':obj['state']}
        if label=='speaker':item['volume_level']=obj.get('attributes',{}).get('volume_level')
        result[label]=item
    services=request('/api/services',access)
    result['notify_send_message_available']=any(s['domain']=='notify' and 'send_message' in s['services'] for s in services)
    return result

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('command',choices=['status','speak','announce'])
parser.add_argument('message',nargs='?')
args=parser.parse_args()
try:
    access=token()
    if args.command=='status':print(json.dumps(status(access),indent=2))
    else:
        if not args.message:raise RuntimeError('An explicit message is required.')
        target='notify.'+PREFIX+'_'+args.command
        entity=request('/api/states/'+target,access)
        if entity['state']=='unavailable':raise RuntimeError('Echo notification entity is unavailable.')
        result=request('/api/services/notify/send_message',access,{'entity_id':target,'message':args.message})
        print(json.dumps({'request_accepted':True,'target':target,'audible_delivery_verified':False,'note':'API acceptance does not confirm anyone heard the message.'}))
except Exception as exc:
    print(json.dumps({'error_type':type(exc).__name__,'message':'Home Assistant request failed; credentials and raw errors withheld.'}))
    raise SystemExit(1)
