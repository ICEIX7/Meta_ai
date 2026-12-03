"""Install an approved text credential outside application bundles."""
import argparse
from datetime import datetime, UTC
import json
import os
from pathlib import Path
import tempfile
import getpass
import sys
from dotenv import dotenv_values


def main():
    parser=argparse.ArgumentParser()
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--source-env',type=Path)
    source.add_argument('--prompt-key',action='store_true')
    parser.add_argument('--user-data',type=Path,required=True)
    parser.add_argument('--enable',action='store_true',required=True)
    parser.add_argument('--provider',choices=['openai','typhoon','gemini','groq'],default='openai')
    parser.add_argument('--free-tier-confirmed',action='store_true')
    args=parser.parse_args()
    if args.prompt_key and not sys.stdin.isatty():
        raise SystemExit('Open this setup in Terminal for hidden credential entry; no configuration written')
    confirmed=args.free_tier_confirmed
    if args.provider=='gemini' and not confirmed:
        if not args.prompt_key:
            raise SystemExit('Confirm an unbilled Free Tier project before configuration')
        print('Gemini sends text and selected context to Google. Free Tier data may improve Google products.')
        print('The app cannot verify your billing status. Use an AI Studio Free Tier project with NO billing account linked.')
        confirmed=input('Confirm this is an unbilled Free Tier project by typing FREE (anything else cancels): ').strip()=='FREE'
        if not confirmed:
            raise SystemExit('Cancelled; existing provider was not changed')
    if args.provider=='groq':
        print('Groq sends text and selected context to Groq. NIVA uses the account Free tier only and falls back to local Qwen on quota errors.')
        print('The app cannot verify account billing status. Do not upgrade this Groq project if you require zero paid usage.')
        if args.prompt_key and input('Type FREE to confirm use of a Groq Free-tier project (anything else cancels): ').strip()!='FREE':
            raise SystemExit('Cancelled; existing provider was not changed')
    field={'typhoon':'TYPHOON_API_KEY','gemini':'GEMINI_API_KEY','openai':'OPENAI_API_KEY','groq':'GROQ_API_KEY'}[args.provider]
    key=getpass.getpass('Paste API key (hidden; never sent to this chat): ').strip() if args.prompt_key else dotenv_values(args.source_env).get(field,'')
    if not key or len(key)<20 or '\n' in key or '\r' in key:
        raise SystemExit('Provider credential is missing or invalid; no configuration written')
    args.user_data.mkdir(mode=0o700,parents=True,exist_ok=True)
    destination=args.user_data/'cloud-text.json'
    model={'typhoon':'typhoon-v2.5-30b-a3b-instruct','gemini':'gemini-3.6-flash','openai':'gpt-6.1-sol',
           'groq':'qwen/qwen3.8-27b'}[args.provider]
    config={'version':1,'enabled':True,'provider':args.provider,'model':model,'api_key':key,
            'consent':{'scope':'text_and_selected_context_only','approved_at':datetime.now(UTC).isoformat()}}
    if args.provider=='gemini':
        config['free_tier_confirmed']=confirmed
    fd,temp=tempfile.mkstemp(prefix='.cloud-text-',dir=args.user_data)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(config,stream);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,destination)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    print(f'{args.provider} text profile enabled; credential stored owner-only outside the app bundle')
    print('Close NIVA and open the new NIVA build to use this profile. Live model access has not been tested.')


if __name__=='__main__':main()
