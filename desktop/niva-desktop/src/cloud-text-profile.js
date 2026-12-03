const fs=require('node:fs');

function readCloudTextProfile(file) {
  try {const value=JSON.parse(fs.readFileSync(file,'utf8'));return value&&value.version===1?value:{};}catch{return {};}
}

function cloudTextEnvironment(profile) {
  const key=typeof profile.api_key==='string'&&!/[\r\n]/.test(profile.api_key)?profile.api_key:'';
  const enabled=profile.enabled===true&&key.length>=20;
  if(profile.provider==='groq') {
    const smart='qwen/qwen3.8-27b',pro='openai/gpt-oss-120b';
    return {LOCAL_MODELS_ONLY:String(!enabled),DESKTOP_CLOUD_TEXT_ONLY:'true',VOICE_LOCAL_ONLY:'true',
      DESKTOP_CLOUD_PROVIDER:'compatible',COMPATIBLE_API_KEY:key,COMPATIBLE_BASE_URL:'https://api.groq.com/openai/v1',
      COMPATIBLE_PROVIDER_NAME:'Groq Free',COMPATIBLE_MODEL:smart,COMPATIBLE_FAST_MODEL:'openai/gpt-oss-20b',
      COMPATIBLE_SMART_MODEL:smart,COMPATIBLE_PRO_MODEL:pro,OPENAI_API_KEY:'',TYPHOON_API_KEY:'',GEMINI_API_KEY:'',
      PRIMARY_PROVIDER:'',FAST_PROVIDER:'ollama',SMART_PROVIDER:enabled?'compatible':'ollama',
      PRO_PROVIDER:enabled?'compatible':'ollama',CODING_PROVIDER:enabled?'compatible':'ollama',
      CODING_MODEL:enabled?pro:'qwen3:8b',OFFLINE_FALLBACK_ENABLED:'true',OFFLINE_FALLBACK_PROVIDER:'ollama',
      LLM_PROVIDER:enabled?'compatible':'ollama',LLM_PROFILE:enabled?'smart':'fast'};
  }
  if(profile.provider==='gemini') {
    const active=enabled&&profile.free_tier_confirmed===true;
    const model='gemini-3.6-flash';
    return {LOCAL_MODELS_ONLY:String(!active),DESKTOP_CLOUD_TEXT_ONLY:'true',VOICE_LOCAL_ONLY:'true',
      DESKTOP_CLOUD_PROVIDER:'gemini',GEMINI_API_KEY:key,GEMINI_MODEL:model,GEMINI_FLASH_MODEL:model,GEMINI_PRO_MODEL:model,
      GEMINI_FREE_TIER_CONFIRMED:String(profile.free_tier_confirmed===true),OPENAI_API_KEY:'',TYPHOON_API_KEY:'',
      PRIMARY_PROVIDER:active?'gemini':'',FAST_PROVIDER:active?'gemini':'ollama',SMART_PROVIDER:active?'gemini':'ollama',
      PRO_PROVIDER:active?'gemini':'ollama',CODING_PROVIDER:active?'gemini':'ollama',CODING_MODEL:active?model:'qwen3:8b',
      OFFLINE_FALLBACK_ENABLED:'false',LLM_PROVIDER:active?'gemini':'ollama',LLM_PROFILE:'fast'};
  }
  if(profile.provider==='typhoon') {
    return {LOCAL_MODELS_ONLY:String(!enabled),DESKTOP_CLOUD_TEXT_ONLY:'true',VOICE_LOCAL_ONLY:'true',
      DESKTOP_CLOUD_PROVIDER:'typhoon',TYPHOON_API_KEY:key,TYPHOON_BASE_URL:'https://api.opentyphoon.ai/v1',
      TYPHOON_MODEL:'typhoon-v2.5-30b-a3b-instruct',OPENAI_API_KEY:'',
      PRIMARY_PROVIDER:enabled?'typhoon':'',FAST_PROVIDER:enabled?'typhoon':'ollama',
      SMART_PROVIDER:enabled?'typhoon':'ollama',PRO_PROVIDER:enabled?'typhoon':'ollama',
      CODING_PROVIDER:enabled?'typhoon':'ollama',CODING_MODEL:enabled?'typhoon-v2.5-30b-a3b-instruct':'qwen3:8b',
      OFFLINE_FALLBACK_ENABLED:'false',LLM_PROVIDER:enabled?'typhoon':'ollama',LLM_PROFILE:'fast'};
  }
  const model=/^gpt-[a-z0-9.-]{1,64}$/.test(profile.model||'')?profile.model:'gpt-6.1-sol';
  return {LOCAL_MODELS_ONLY:String(!enabled),DESKTOP_CLOUD_TEXT_ONLY:'true',VOICE_LOCAL_ONLY:'true',DESKTOP_CLOUD_PROVIDER:'openai',
    OPENAI_API_KEY:key,OPENAI_MODEL:model,OPENAI_REASONING_MODEL:model,
    PRIMARY_PROVIDER:enabled?'openai':'',FAST_PROVIDER:enabled?'openai':'ollama',
    SMART_PROVIDER:enabled?'openai':'ollama',PRO_PROVIDER:enabled?'openai':'ollama',
    CODING_PROVIDER:enabled?'openai':'ollama',CODING_MODEL:enabled?model:'qwen3:8b',
    LLM_PROVIDER:enabled?'openai':'ollama',LLM_PROFILE:'fast'};
}
module.exports={readCloudTextProfile,cloudTextEnvironment};
