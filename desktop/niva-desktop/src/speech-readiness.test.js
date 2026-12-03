const test=require('node:test'),assert=require('node:assert/strict');
const {speechAssetsMatch}=require('./speech-readiness');
test('a backend missing installed speech paths is not silently reused',()=>{
 const expected={pair_assets_ready:true,single_assets_ready:true,whisper_assets_ready:true};
 assert.equal(speechAssetsMatch(expected,expected),true);
 for(const actual of [undefined,{}, {...expected,pair_assets_ready:false},{...expected,whisper_assets_ready:false}])assert.equal(speechAssetsMatch(expected,actual),false);
 assert.equal(speechAssetsMatch({pair_assets_ready:false},{pair_assets_ready:false}),true);
});
