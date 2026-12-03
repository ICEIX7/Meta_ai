import test from 'node:test';
import assert from 'node:assert/strict';
import { encodeMicrophoneWav } from '../lib/microphone-audio.ts';

test('microphone keeps native sampling rate and does not boost noise before neural VAD', async () => {
  const samples = Float32Array.from({length:4800},(_,i)=>.001*Math.sin(i*.2));
  const blob = encodeMicrophoneWav([samples],48000);
  const wav = new DataView(await blob.arrayBuffer());
  assert.equal(wav.getUint32(24,true),48000);
  assert.equal(wav.getUint32(40,true),9600);
  for(let i=44;i<wav.byteLength;i+=2) assert.ok(Math.abs(wav.getInt16(i,true))<=33);
});

test('empty, excessive and invalid audio is bounded, non-finite samples become silence', async () => {
  assert.throws(()=>encodeMicrophoneWav([],16000));
  assert.throws(()=>encodeMicrophoneWav([new Float32Array(480001)],16000));
  assert.throws(()=>encodeMicrophoneWav([new Float32Array(1)],0));
  const wav=new DataView(await encodeMicrophoneWav([new Float32Array([NaN,Infinity])],16000).arrayBuffer());
  assert.equal(wav.getInt16(44,true),0); assert.equal(wav.getInt16(46,true),0);
});
