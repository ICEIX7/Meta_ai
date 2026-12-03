const fs = require('node:fs');
const path = require('node:path');

function expectedSpeechAssets(root) {
  const manifest = name => {
    try {
      const file=path.join(root,name);
      if(fs.statSync(file).size>4096)return {};
      const value=JSON.parse(fs.readFileSync(file,'utf8'));
      return value&&typeof value==='object'?value:{};
    } catch{return {};}
  };
  const exists = value => typeof value==='string'&&path.isAbsolute(value)&&fs.existsSync(value);
  const pair=manifest('local-dual-asr.json'), single=manifest('local-voice.json'), whisper=manifest('local-whisper.json');
  return {
    pair_assets_ready:pair.enabled===true&&[pair.primary_python,pair.primary_model,pair.review_python,pair.review_model].every(exists)&&fs.existsSync(path.join(pair.review_model,'config.json')),
    single_assets_ready:single.enabled===true&&exists(single.python)&&exists(single.model)&&fs.existsSync(path.join(single.model,'config.json')),
    whisper_assets_ready:whisper.enabled===true&&exists(whisper.command)&&exists(whisper.model),
  };
}

function speechAssetsMatch(expected, actual) {
  return Object.keys(expected).every(key=>!expected[key]||actual?.[key]===true);
}

module.exports={expectedSpeechAssets,speechAssetsMatch};
