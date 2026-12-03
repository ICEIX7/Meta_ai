const {spawn} = require('node:child_process');

function createLocalSpeech({start = spawn, platform = process.platform} = {}) {
  let active = null;
  function stop() {
    const job = active;
    if (job) {
      job.cancelled = true;
      job.child.kill();
      job.finish({ok:false,cancelled:true});
    }
  }
  async function speak(text) {
    if (platform !== 'darwin') return {ok:false,error:'local_speech_unsupported'};
    if (typeof text !== 'string' || !text.trim() || text.length > 3000 || text.includes('\0'))
      return {ok:false,error:'invalid_speech_text'};
    stop();
    return new Promise(resolve => {
      let child;
      try { child = start('/usr/bin/say', ['-v', /[ก-๙]/.test(text) ? 'Kanya' : 'Samantha', '-r', '165', '--', text], {stdio:'ignore',shell:false}); }
      catch { resolve({ok:false,error:'local_speech_failed'}); return; }
      const job = {child,cancelled:false,finish:null};
      let done = false;
      const timer = setTimeout(() => {job.cancelled=true;child.kill();job.finish({ok:false,error:'local_speech_timeout'});}, 300000);
      job.finish = result => {
        if (done) return;
        done=true;clearTimeout(timer);
        if(active===job) active=null;
        resolve(result);
      };
      active=job;
      child.once('error',()=>job.finish({ok:false,error:'local_speech_failed'}));
      child.once('close',code=>job.finish(job.cancelled ? {ok:false,cancelled:true} : {ok:code===0,...(code===0?{}:{error:'local_speech_failed'})}));
    });
  }
  return {speak,stop};
}
module.exports = {createLocalSpeech};
