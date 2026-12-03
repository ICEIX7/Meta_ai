import test from 'node:test';
import assert from 'node:assert/strict';
import { pollCanvaJob } from '../lib/canva-job.ts';

test('Canva job acceptance is not completion; require a real design identifier', async () => {
  const controller = new AbortController();
  let count = 0;
  const job = await pollCanvaJob(async () => ++count < 3 ? {status:'in_progress',design_created:false} :
    {status:'success',design_created:true,design:{id:'design-1'}}, controller.signal, async () => {});
  assert.equal(count, 3);
  assert.equal(job.design.id, 'design-1');
  await assert.rejects(pollCanvaJob(async () => ({status:'success',design_created:false}), controller.signal), /confirmed design/);
});

test('Canva polling is bounded, abortable, and reports failure rather than success', async () => {
  const controller = new AbortController(); let count = 0;
  assert.equal(await pollCanvaJob(async () => { count++; return {status:'in_progress',design_created:false}; }, controller.signal, async () => {}), null);
  assert.equal(count, 12);
  const failed = await pollCanvaJob(async () => ({status:'failed',design_created:false}), controller.signal);
  assert.equal(failed.status, 'failed');
  controller.abort(); count = 0;
  assert.equal(await pollCanvaJob(async () => {count++;}, controller.signal), null);
  assert.equal(count, 0);
});
