const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
test('packaged primary overrides legacy per-profile .env without enabling cloud',()=>{
 const source=fs.readFileSync(path.join(__dirname,'main.js'),'utf8');
 assert.match(source,/NIVA_PRIMARY_LOCAL_MODEL \|\| 'qwen3:8b'/);
 for(const key of ['OLLAMA_MODEL','OLLAMA_FAST_MODEL','OLLAMA_SMART_MODEL'])assert(source.includes(`backendEnv.${key} = primaryLocalModel;`));
 assert(source.includes('backendEnv.LOCAL_MODELS_ONLY = "true"'));
 assert.match(source,/OLLAMA_KEEP_ALIVE_SECONDS \|\| '45'/);
 assert.match(source,/MLX_ASR_IDLE_SECONDS \|\| '45'/);
});

test('playback polling targets the owned tab without repeatedly stealing focus',()=>{
 const source=fs.readFileSync(path.join(__dirname,'main.js'),'utf8');
 const polling=source.slice(source.indexOf('async function runMusicTabJavaScript('),source.indexOf('async function focusMusicTab('));
 assert.match(polling,/first window whose id is/);
 assert.match(polling,/first tab of musicWindow whose id is/);
 assert.match(polling,/execute musicTab javascript/);
 assert.doesNotMatch(polling,/activateChromeTabScript|\\nactivate\\n/);
});
