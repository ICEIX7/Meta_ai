"""Explicit, persistent desktop text-only cloud consent. Never returns credentials."""
import json
import os
from pathlib import Path
import tempfile
import time
from app.config.settings import settings

_quota_until=0.0


class CloudQuotaUnavailable(PermissionError):
    pass


def block_quota():
    global _quota_until
    _quota_until=time.monotonic()+300


def reset_quota():
    global _quota_until
    _quota_until=0


def require_quota():
    if _quota_until>time.monotonic():
        if settings.desktop_cloud_provider == 'gemini':
            raise CloudQuotaUnavailable('Gemini Flash ถึงขีดจำกัดโควตาฟรีชั่วคราวค่ะ รอแล้วลองใหม่ ไม่มีการสลับไป Pro หรือ API เสียเงินค่ะ')
        if settings.desktop_cloud_provider == 'typhoon':
            raise CloudQuotaUnavailable('Typhoon ถึงขีดจำกัดโควตาฟรีชั่วคราวค่ะ รอแล้วลองใหม่ หรือเลือก Qwen ในเครื่อง ไม่มีการสลับไป API เสียเงินค่ะ')
        if settings.desktop_cloud_provider == 'compatible':
            raise CloudQuotaUnavailable('Groq ถึงขีดจำกัดโควตาฟรีชั่วคราวค่ะ กำลังใช้ Qwen ในเครื่องแทน โดยไม่สลับไป API เสียเงินค่ะ')
        raise CloudQuotaUnavailable('เครดิต OpenAI API หมดค่ะ กรุณาเติมเครดิต API แล้วเลือก GPT อีกครั้ง ยังไม่ได้รับคำตอบจาก GPT และไม่ได้สลับโมเดลแทนเงียบ ๆ ค่ะ')


def status():
    provider = settings.desktop_cloud_provider
    free = (provider == 'typhoon' or provider == 'gemini' and settings.gemini_free_tier_confirmed
            or provider == 'compatible' and settings.compatible_provider_name == 'Groq Free')
    key = {'typhoon':settings.typhoon_api_key, 'gemini':settings.gemini_api_key, 'openai':settings.openai_api_key,
           'compatible':settings.compatible_api_key}.get(provider, '')
    model = {'typhoon':settings.typhoon_model, 'gemini':settings.gemini_model, 'openai':settings.openai_model,
             'compatible':settings.compatible_model}.get(provider, '')
    return {'enabled':settings.desktop_cloud_text_only and not settings.local_models_only,
            'available':settings.desktop_cloud_text_only and bool(key) and bool(settings.niva_cloud_profile_path),
            'model':model,'provider':provider,
            'free_tier':free,'voice_local_only':settings.voice_local_only,
            'billing_verified_by_app':False,
            'quota_blocked':_quota_until>time.monotonic()}


def configure(enabled:bool):
    if enabled and settings.desktop_cloud_provider == 'gemini' and not settings.gemini_free_tier_confirmed:
        raise ValueError('ต้องยืนยันว่าใช้โปรเจกต์ Gemini Free Tier ที่ไม่ผูกการเรียกเก็บเงินก่อนค่ะ')
    if not status()['available']:
        raise ValueError('ยังไม่ได้ตั้งค่าสิทธิ์และคีย์ของผู้ให้บริการสำหรับแอปนี้ค่ะ')
    path=Path(settings.niva_cloud_profile_path)
    data=json.loads(path.read_text())
    data['enabled']=enabled
    fd,temp=tempfile.mkstemp(prefix='.cloud-text-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(data,stream);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    settings.local_models_only=not enabled
    settings.voice_local_only=True
    settings.llm_profile='fast'
    provider = settings.desktop_cloud_provider
    settings.llm_provider=provider if enabled else 'ollama'
    hybrid_groq = enabled and provider == 'compatible' and settings.compatible_provider_name == 'Groq Free'
    settings.llm_profile='smart' if hybrid_groq else 'fast'
    settings.primary_provider='' if hybrid_groq else provider if enabled else ''
    settings.fast_provider='ollama' if hybrid_groq else settings.llm_provider
    settings.smart_provider=settings.llm_provider
    settings.pro_provider=settings.llm_provider
    settings.coding_provider=settings.llm_provider
    settings.coding_model=({'typhoon':settings.typhoon_model,'gemini':settings.gemini_model,'openai':settings.openai_model}.get(provider,'')) if enabled else settings.ollama_smart_model
    if provider == 'gemini':
        settings.gemini_model = settings.gemini_flash_model = settings.gemini_pro_model = 'gemini-3.6-flash'
        if enabled:
            settings.coding_model = settings.gemini_model
    if hybrid_groq:
        settings.compatible_base_url='https://api.groq.com/openai/v1'
        settings.compatible_smart_model='qwen/qwen3.8-27b'
        settings.compatible_pro_model='openai/gpt-oss-120b'
        settings.compatible_model=settings.compatible_smart_model
        settings.coding_model=settings.compatible_pro_model
        settings.offline_fallback_enabled=True
    if provider in {'typhoon','gemini'}:
        settings.offline_fallback_enabled=False
    reset_quota()
    return status()
