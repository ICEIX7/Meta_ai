const fs = require('node:fs');
const path = require('node:path');
const {createHash,randomUUID} = require('node:crypto');

const GREETING = 'สวัสดีค่ะ นีว่าอยู่ตรงนี้แล้ว';

function bootIdentifier(value) {
  const match = /\bsec\s*=\s*(\d+)/.exec(String(value || ''));
  return match && Number.isSafeInteger(Number(match[1])) && Number(match[1]) > 0 ? match[1] : null;
}

function receiptPaths(directory,bootId) {
  const key=createHash('sha256').update(String(bootId)).digest('hex');
  return {done:path.join(directory,`${key}.json`),pending:path.join(directory,`${key}.pending`)};
}

function claimStartupGreeting(directory, bootId, allowed, now=Date.now()) {
  if (!/^\d{1,16}$/.test(String(bootId || ''))) return {ok:false,reason:'boot-unavailable'};
  try {
    fs.mkdirSync(directory, {recursive:true,mode:0o700});
  } catch {
    return {ok:false,reason:'receipt-unavailable'};
  }
  try {
    const files=receiptPaths(directory,bootId);
    if(fs.existsSync(files.done))return {ok:false,reason:'already-claimed'};
    if(!allowed){
      fs.writeFileSync(files.done,JSON.stringify({state:'quiet',at:now}),{flag:'wx',mode:0o600});
      return {ok:false,reason:'quiet-or-busy'};
    }
    if(fs.existsSync(files.pending)){
      const pending=JSON.parse(fs.readFileSync(files.pending,'utf8'));
      if(!Number.isFinite(pending.at)||now-pending.at<30000)return {ok:false,reason:'pending'};
      fs.unlinkSync(files.pending);
    }
    const lease=randomUUID();
    fs.writeFileSync(files.pending,JSON.stringify({lease,at:now}),{flag:'wx',mode:0o600});
    return {ok:true,text:GREETING,lease};
  } catch (error) {
    return {ok:false,reason:error.code === 'EEXIST' ? 'already-claimed' : 'receipt-unavailable'};
  }
}

function settleStartupGreeting(directory,bootId,lease,started) {
  if(!/^\d{1,16}$/.test(String(bootId||''))||typeof lease!=='string')return {ok:false};
  try{
    const files=receiptPaths(directory,bootId);
    if(fs.existsSync(files.done))return {ok:true,retry:false};
    const pending=JSON.parse(fs.readFileSync(files.pending,'utf8'));
    if(pending.lease!==lease)return {ok:false};
    if(started)fs.writeFileSync(files.done,JSON.stringify({state:'started',at:Date.now()}),{flag:'wx',mode:0o600});
    fs.unlinkSync(files.pending);
    return {ok:true,retry:!started};
  }catch{return {ok:false};}
}

module.exports = {GREETING,bootIdentifier,claimStartupGreeting,settleStartupGreeting};
