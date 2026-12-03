const {randomUUID} = require('node:crypto');
const {runYouTubeMedia, tabScript} = require('./youtube-media');

class VoiceMediaDuck {
  constructor(run) {
    this.run = run;
    this.active = null;
    this.queue = Promise.resolve();
    this.closing = false;
  }

  serialize(work) {
    const result = this.queue.then(work);
    this.queue = result.catch(() => {});
    return result;
  }

  begin() {
    return this.serialize(async () => {
      if (this.closing || this.active) return {ok:false,busy:true};
      const memory = {};
      const source = `(() => { const media = document.querySelector('video, audio'); if (!media || media.paused || media.muted) return JSON.stringify({ok:false}); const previousVolume = media.volume; const duckedVolume = Math.min(previousVolume, 0.15); media.volume = duckedVolume; return JSON.stringify({ok:media.volume === duckedVolume,previousVolume,duckedVolume}); })()`;
      const result = JSON.parse(await runYouTubeMedia(source, this.run, 'browser.media_duck', memory));
      if (!result.ok || !memory.target || !Number.isFinite(result.previousVolume) || result.previousVolume <= result.duckedVolume) return {ok:false};
      const lease = randomUUID();
      const timer = setTimeout(() => {void this.end(lease).catch(() => {});}, 30000);
      timer.unref?.();
      this.active = {lease,target:memory.target,previous:result.previousVolume,ducked:result.duckedVolume,timer};
      return {ok:true,lease};
    });
  }

  end(lease) {
    return this.serialize(async () => {
      const entry = this.active;
      if (!entry || entry.lease !== lease) return {ok:false};
      clearTimeout(entry.timer);
      this.active = null;
      // A manual volume/mute change wins over restoring our earlier level.
      const source = `(() => { const media = document.querySelector('video, audio'); if (!media || media.muted || Math.abs(media.volume - ${entry.ducked}) > 0.0001) return JSON.stringify({ok:true,restored:false}); media.volume = ${entry.previous}; return JSON.stringify({ok:Math.abs(media.volume - ${entry.previous}) < 0.0001,restored:true}); })()`;
      try { return JSON.parse(await this.run(tabScript(entry.target, source))); }
      catch { return {ok:false,restored:false}; }
    });
  }

  async close() {
    this.closing = true;
    await this.queue;
    return this.active ? this.end(this.active.lease) : {ok:true};
  }
}

module.exports = {VoiceMediaDuck};
