function browserActionPolicy(type) {
  const readOnly = ['browser.inspect_context','browser.tabs','browser.active_tab'].includes(type);
  const media = String(type).startsWith('browser.media_');
  const systemVolume = type === 'system.volume';
  const presentation = type === 'browser.presentation_step';
  return {readOnly,standalone:readOnly || media || systemVolume || presentation,
    needsTarget:!readOnly && !media && !systemVolume && !presentation && !['browser.navigate_to_url','browser.open_url'].includes(type)};
}
module.exports = {browserActionPolicy};
