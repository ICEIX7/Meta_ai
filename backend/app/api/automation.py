import asyncio
import base64
import binascii
import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel, Field, ConfigDict, ValidationError

from app.automation.tables import read_table
from app.automation.store import AutomationStore
from app.config.settings import settings

router = APIRouter()


class Upload(BaseModel):
    model_config = ConfigDict(extra='forbid')
    filename: str = Field(min_length=1, max_length=120)
    content_base64: str = Field(min_length=1, max_length=2_700_000)
    sheet: str = Field(default='', max_length=120)


class Preparation(Upload):
    chat_id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    target: str = Field(min_length=1, max_length=500)
    key_column: str = Field(min_length=1, max_length=120)
    mapping: dict[str, str] = Field(min_length=1, max_length=20)


def store():
    return AutomationStore(Path(settings.niva_state_directory) / 'automation.sqlite3')


async def upload(request, model):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 2_800_000:
            raise HTTPException(413, 'ไฟล์ใหญ่เกินขอบเขตค่ะ')
    try:
        data = model.model_validate(json.loads(body))
        raw = base64.b64decode(data.content_base64, validate=True)
        table = await asyncio.to_thread(read_table, data.filename, raw, data.sheet)
        return data, raw, table
    except (ValueError, TypeError, ValidationError, binascii.Error) as exc:
        message = str(exc) if not isinstance(exc, ValidationError) else 'ข้อมูลคำขอไม่ถูกต้องค่ะ'
        raise HTTPException(422, message[:500]) from exc


@router.post('/inspect')
async def inspect_table(request: Request):
    _, raw, table = await upload(request, Upload)
    return {'headers': table['headers'], 'sheets': table['sheets'], 'sheet': table['sheet'],
            'row_count': len(table['rows']), 'sample': table['rows'][:10],
            'source_hash': hashlib.sha256(raw).hexdigest(), 'executed': False}


@router.post('/prepare')
async def prepare_batch(request: Request):
    data, raw, table = await upload(request, Preparation)
    try:
        return await asyncio.to_thread(store().prepare, chat_id=data.chat_id, name=data.name.strip(),
            target=data.target.strip(), source_hash=hashlib.sha256(raw).hexdigest(), table=table,
            mapping=data.mapping, key_column=data.key_column)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get('/batches')
async def batches(chat_id: str = Query(min_length=1, max_length=120)):
    return {'batches': await asyncio.to_thread(store().list, chat_id)}


@router.delete('/batches/{batch_id}')
async def delete_batch(batch_id: str, chat_id: str = Query(min_length=1, max_length=120)):
    if not await asyncio.to_thread(store().delete, chat_id, batch_id):
        raise HTTPException(404, 'ไม่พบแผนในแชตนี้ค่ะ')
    return {'deleted': True}


@router.delete('/batches')
async def delete_chat_batches(chat_id: str = Query(min_length=1, max_length=120)):
    return {'deleted': await asyncio.to_thread(store().delete_chat, chat_id)}
