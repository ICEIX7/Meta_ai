import asyncio
import pytest
from app.config.settings import settings
from app.voice.asr import ASRService
from app.voice.local_asr_pair import local_asr_pair
from app.voice.mlx_asr import mlx_asr


@pytest.fixture
def backup(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, 'voice_local_only', True)
    monkeypatch.setattr(settings, 'whisper_fallback_enabled', True)
    monkeypatch.setattr(service, '_is_quiet_pcm', lambda _: False)
    monkeypatch.setattr(service, '_whisper_available', lambda: True)
    monkeypatch.setattr(local_asr_pair, 'available', lambda _: True)
    monkeypatch.setattr(mlx_asr, 'available', lambda _: False)
    calls = []
    async def close_pair():calls.append('close_pair')
    async def close_mlx():calls.append('close_mlx')
    async def whisper(audio):
        assert audio == b'original'
        calls.append('whisper')
        return 'เปิด Lost Stars แล้วลดเสียง 30 เปอร์เซ็นต์'
    async def cloud(*args):pytest.fail('Backup audio must not leave the machine')
    monkeypatch.setattr(local_asr_pair, 'close', close_pair)
    monkeypatch.setattr(mlx_asr, 'close', close_mlx)
    monkeypatch.setattr(service, '_whisper', whisper)
    monkeypatch.setattr(service, '_typhoon', cloud)
    return service, calls


@pytest.mark.asyncio
@pytest.mark.parametrize('error', [RuntimeError('worker exited'), TimeoutError('deadline')])
async def test_primary_failure_runs_whisper_after_releasing_models(monkeypatch, backup, error):
    service, calls = backup
    async def failed(*args):raise error
    monkeypatch.setattr(local_asr_pair, 'transcribe', failed)
    result = await service._transcribe(b'original', 'audio/wav')
    assert calls == ['close_pair','close_mlx','whisper']
    assert result['provider'] == 'whisper'
    assert result['local_audio'] and result['fallback_used']
    assert result['raw_text'] == 'เปิด Lost Stars แล้วลดเสียง 30 เปอร์เซ็นต์'


@pytest.mark.asyncio
async def test_no_primary_installed_uses_whisper_directly(monkeypatch, backup):
    service, calls = backup
    monkeypatch.setattr(local_asr_pair, 'available', lambda _: False)
    assert (await service._transcribe(b'original','audio/wav'))['provider']=='whisper'
    assert calls[-1]=='whisper'


@pytest.mark.asyncio
async def test_pair_failure_tries_small_local_model_before_whisper(monkeypatch,backup):
    service,calls=backup
    monkeypatch.setattr(mlx_asr,'available',lambda _:True)
    async def failed(*args):raise RuntimeError('pair exited')
    async def small(*args):
        calls.append('small_qwen')
        return 'เปิด Lost Stars 30 เปอร์เซ็นต์'
    monkeypatch.setattr(local_asr_pair,'transcribe',failed)
    monkeypatch.setattr(mlx_asr,'transcribe',small)
    result=await service._transcribe(b'original','audio/wav')
    assert result['provider']=='mlx-qwen3-asr'
    assert result['fallback_used']
    assert calls==['close_pair','small_qwen']


@pytest.mark.asyncio
@pytest.mark.parametrize('text,disagreement,expected_calls', [
    ('',False,[]),
    ('คุยกันทั่วไป',False,[]),
    ('เปิดเพลง',True,['close_pair','whisper']),
    ('เปิดเพลง',False,['close_pair','whisper']),
])
async def test_primary_uses_whisper_only_for_critical_fields(monkeypatch,backup,text,disagreement,expected_calls):
    service,calls=backup
    async def primary(*args):
        return {'text':text,'provider':'qwen3-asr-1.7b-local','candidates':[{'provider':'qwen3-asr-1.7b-local','text':text}],
                'local_review_required':disagreement}
    monkeypatch.setattr(local_asr_pair,'transcribe',primary)
    result=await service._transcribe(b'original','audio/wav')
    assert calls==expected_calls
    if text and not expected_calls:assert result['local_review_required']==disagreement


@pytest.mark.asyncio
async def test_agreed_local_crosscheck_skips_redundant_third_decoder(monkeypatch, backup):
    service, calls = backup
    async def primary(*args):
        return {
            'text': 'เปิดเพลง', 'provider': 'qwen3-asr-1.7b-local',
            'candidates': [
                {'provider': 'qwen3-asr-1.7b-local', 'text': 'เปิดเพลง'},
                {'provider': 'typhoon-local-review', 'text': 'เปิดเพลง'},
            ],
            'crosscheck_completed': True,
            'critical_disagreement': [],
            'local_review_required': False,
        }
    monkeypatch.setattr(local_asr_pair, 'transcribe', primary)
    result = await service._transcribe(b'original', 'audio/wav')
    assert calls == []
    assert result['text'] == 'เปิดเพลง'
    assert result['crosscheck_completed'] is True


@pytest.mark.asyncio
async def test_cancelled_primary_does_not_start_backup(monkeypatch,backup):
    service,calls=backup
    async def primary(*args):raise asyncio.CancelledError()
    monkeypatch.setattr(local_asr_pair,'transcribe',primary)
    with pytest.raises(asyncio.CancelledError):await service._transcribe(b'original','audio/wav')
    assert calls==[]


@pytest.mark.asyncio
async def test_disabled_backup_fails_closed(monkeypatch,backup):
    service,calls=backup
    monkeypatch.setattr(settings,'whisper_fallback_enabled',False)
    monkeypatch.setattr(local_asr_pair,'available',lambda _:False)
    with pytest.raises(RuntimeError,match='remote voice fallback is disabled'):
        await service._transcribe(b'original','audio/wav')
    assert calls==[]
