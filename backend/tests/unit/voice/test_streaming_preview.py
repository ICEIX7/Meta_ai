from types import SimpleNamespace
from uuid import uuid4
import pytest
from app.voice.asr import ASRService
from app.voice.local_asr_pair import local_asr_pair
from app.voice.mlx_asr import mlx_asr


@pytest.mark.asyncio
async def test_preview_never_loads_a_cold_model_or_starts_whisper(monkeypatch):
    monkeypatch.setattr(local_asr_pair,'available',lambda _:False)
    monkeypatch.setattr(mlx_asr,'available',lambda _:True)
    monkeypatch.setattr(mlx_asr,'_process',None)
    result=await ASRService().preview(b'audio',str(uuid4()))
    assert result=={'text':'','draft_only':True,'voice_decision':'discard','available':False}


@pytest.mark.asyncio
async def test_warm_preview_is_always_untrusted_draft(monkeypatch):
    import app.voice.asr as module
    monkeypatch.setattr(local_asr_pair,'available',lambda _:False)
    monkeypatch.setattr(mlx_asr,'available',lambda _:True)
    monkeypatch.setattr(mlx_asr,'_process',SimpleNamespace(returncode=None))
    monkeypatch.setattr(module,'prepare_pcm',lambda audio:audio)
    monkeypatch.setattr(module.speech_detector,'analyze',lambda _: {'verified':True,'speech':True})
    async def preview(*args):return 'ลบไฟล์ทั้งหมด'
    monkeypatch.setattr(mlx_asr,'preview',preview)
    result=await ASRService().preview(b'audio',str(uuid4()))
    assert result['text']=='ลบไฟล์ทั้งหมด'
    assert result['draft_only'] is True
    assert result['voice_decision']=='discard'
    assert 'confidence' not in result


@pytest.mark.asyncio
async def test_preview_endpoint_validates_id_and_size_before_model(monkeypatch):
    import httpx
    from fastapi import FastAPI
    from app.api.runtime import router,asr_service
    calls=[]
    async def preview(audio,utterance_id):
        calls.append((audio,utterance_id))
        return {'text':'test','draft_only':True,'voice_decision':'discard','available':True}
    monkeypatch.setattr(asr_service,'preview',preview)
    app=FastAPI();app.include_router(router,prefix='/runtime')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
        assert (await client.post('/runtime/voice/preview?utterance_id=invalid',content=b'audio')).status_code==422
        uid=str(uuid4())
        assert (await client.post('/runtime/voice/preview?utterance_id='+uid,content=b'')).status_code==400
        result=await client.post('/runtime/voice/preview?utterance_id='+uid,content=b'audio')
        assert result.json()['voice_decision']=='discard'
    assert calls==[(b'audio',uid)]
