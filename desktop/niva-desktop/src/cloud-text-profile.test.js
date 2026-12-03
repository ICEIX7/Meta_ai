const test=require('node:test'),assert=require('node:assert/strict');
const {cloudTextEnvironment}=require('./cloud-text-profile');
const {compatibleBackendBuild}=require('./backend-connection');
test('cloud needs an explicit approved profile with a credential',()=>{
 for(const value of [{},{enabled:true},{enabled:false,api_key:'x'.repeat(30)},{enabled:true,api_key:'x\n'+'x'.repeat(30)}])assert.equal(cloudTextEnvironment(value).LOCAL_MODELS_ONLY,'true');
 const result=cloudTextEnvironment({enabled:true,api_key:'x'.repeat(30),model:'gpt-6.1-sol'});
 assert.equal(result.LOCAL_MODELS_ONLY,'false');assert.equal(result.DESKTOP_CLOUD_TEXT_ONLY,'true');
 assert.equal(result.VOICE_LOCAL_ONLY,'true');assert.equal(result.PRIMARY_PROVIDER,'openai');
 assert.equal(result.FAST_PROVIDER,'openai');assert.equal(result.SMART_PROVIDER,'openai');
});
test('free cloud pins official Typhoon and never enables paid API credentials or fallback',()=>{
 const env=cloudTextEnvironment({provider:'typhoon',enabled:true,api_key:'x'.repeat(30),model:'paid-model'});
 assert.equal(env.TYPHOON_MODEL,'typhoon-v2.5-30b-a3b-instruct');
 assert.equal(env.TYPHOON_BASE_URL,'https://api.opentyphoon.ai/v1');
 assert.equal(env.OPENAI_API_KEY,'');assert.equal(env.DESKTOP_CLOUD_PROVIDER,'typhoon');
 assert.equal(env.OFFLINE_FALLBACK_ENABLED,'false');assert.equal(env.LOCAL_MODELS_ONLY,'false');
 for(const key of ['PRIMARY_PROVIDER','FAST_PROVIDER','SMART_PROVIDER','PRO_PROVIDER','CODING_PROVIDER'])assert.equal(env[key],'typhoon');
 assert.equal(env.VOICE_LOCAL_ONLY,'true');
 const build={protocol:'v64',local_models_only:false,desktop_cloud_text_only:true,voice_local_only:true,cloud_text_provider:'openai'};
 assert.equal(compatibleBackendBuild(build,'v64',true,undefined,'typhoon'),false);
 assert.equal(compatibleBackendBuild({...build,cloud_text_provider:'typhoon'},'v64',true,undefined,'typhoon'),true);
});
test('Gemini requires unbilled-project confirmation and pins Flash in every profile',()=>{
 const input={provider:'gemini',enabled:true,api_key:'x'.repeat(30),model:'gemini-pro'};
 assert.equal(cloudTextEnvironment(input).LOCAL_MODELS_ONLY,'true');
 const env=cloudTextEnvironment({...input,free_tier_confirmed:true});
 assert.equal(env.LOCAL_MODELS_ONLY,'false');
 for(const key of ['GEMINI_MODEL','GEMINI_FLASH_MODEL','GEMINI_PRO_MODEL','CODING_MODEL'])assert.equal(env[key],'gemini-3.6-flash');
 for(const key of ['PRIMARY_PROVIDER','FAST_PROVIDER','SMART_PROVIDER','PRO_PROVIDER','CODING_PROVIDER'])assert.equal(env[key],'gemini');
 assert.equal(env.OPENAI_API_KEY,'');assert.equal(env.TYPHOON_API_KEY,'');
 assert.equal(env.OFFLINE_FALLBACK_ENABLED,'false');assert.equal(env.VOICE_LOCAL_ONLY,'true');
 assert.equal(env.GEMINI_FREE_TIER_CONFIRMED,'true');
});
test('Groq free profile keeps routine work local and reserves cloud models by role',()=>{
 const env=cloudTextEnvironment({provider:'groq',enabled:true,api_key:'g'.repeat(30),model:'paid-model'});
 assert.equal(env.LOCAL_MODELS_ONLY,'false');
 assert.equal(env.DESKTOP_CLOUD_PROVIDER,'compatible');
 assert.equal(env.COMPATIBLE_BASE_URL,'https://api.groq.com/openai/v1');
 assert.equal(env.COMPATIBLE_PROVIDER_NAME,'Groq Free');
 assert.equal(env.FAST_PROVIDER,'ollama');
 assert.equal(env.SMART_PROVIDER,'compatible');
 assert.equal(env.PRO_PROVIDER,'compatible');
 assert.equal(env.COMPATIBLE_SMART_MODEL,'qwen/qwen3.8-27b');
 assert.equal(env.CODING_MODEL,'openai/gpt-oss-120b');
 assert.equal(env.OFFLINE_FALLBACK_ENABLED,'true');
 for(const key of ['OPENAI_API_KEY','TYPHOON_API_KEY','GEMINI_API_KEY'])assert.equal(env[key],'');
});
test('cloud-compatible backend must enforce text-only and local speech, and needs explicit permission',()=>{
 const build={protocol:'v59',local_models_only:false,desktop_cloud_text_only:true,voice_local_only:true};
 assert.equal(compatibleBackendBuild(build,'v59'),false);
 assert.equal(compatibleBackendBuild(build,'v59',true),true);
 assert.equal(compatibleBackendBuild({...build,voice_local_only:false},'v59',true),false);
 assert.equal(compatibleBackendBuild({...build,desktop_cloud_text_only:false},'v59',true),false);
});
