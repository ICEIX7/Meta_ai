"""Configure Fish locally; credentials never appear in command arguments."""
import getpass
import json
import os
from pathlib import Path

print('Fish Audio receives the text NIVA speaks. API usage may cost credits.')
print('Use a voice you are authorized to use. No microphone audio is uploaded.')
if input('Enable Fish cloud voice? Type YES: ').strip() != 'YES':
    raise SystemExit('Cancelled')
key=getpass.getpass('Fish API key (hidden): ').strip()
voice=input('Voice reference_id: ').strip()
if not key or not voice or len(voice)>200:
    raise SystemExit('Missing or invalid API key / reference_id')
folder=Path.home()/'Library/Application Support/niva-desktop'
folder.mkdir(parents=True,exist_ok=True)
target=folder/'fish-voice.json'
fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
os.fchmod(fd,0o600)
with os.fdopen(fd,'w') as stream:
    json.dump({'enabled':True,'api_key':key,'reference_id':voice},stream)
print('Saved locally. Restart NIVA. Live API access has not been tested.')
