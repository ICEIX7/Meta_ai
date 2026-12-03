async function verifyApplicationState(name, running, run, wait = ms => new Promise(resolve => setTimeout(resolve, ms))) {
  for (let attempt = 0; attempt < 12; attempt++) {
    const state = String(await run(`return application ${JSON.stringify(name)} is running`)).trim().toLowerCase();
    if (!['true', 'false'].includes(state)) throw new Error('Application state could not be verified');
    if ((state === 'true') === running) return { passed: true, action: running ? 'desktop.open_app' : 'desktop.close_app',
      evidence_level: 'action_postcondition', target: name, running };
    if (attempt < 11) await wait(250);
  }
  return { passed: false, action: running ? 'desktop.open_app' : 'desktop.close_app',
    evidence_level: 'action_postcondition', target: name };
}
function verifyVolumeState(target, observed) {
  return {passed: Number.isFinite(target) && Number.isFinite(observed) && target >= 0 && target <= 100 && Math.abs(target - observed) <= 1,
    action: 'system.volume', evidence_level: 'action_postcondition', target: 'system', requested: target, observed};
}
module.exports = { verifyApplicationState, verifyVolumeState };
