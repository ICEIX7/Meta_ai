import base64
from io import BytesIO

import httpx
import pytest
from fastapi import FastAPI
from openpyxl import Workbook

from app.api.automation import router
from app.automation.tables import read_table
from app.automation.store import AutomationStore


def excel(values, zero=False):
    workbook = Workbook()
    for row in values:
        workbook.active.append(row)
    if zero:
        workbook.active['A2'].number_format = '00000'
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def test_csv_preserves_identifiers_english_and_numbers():
    table = read_table('data.csv', b'id,name,amount\n001,Alice,123.50\n002,Bob,0\n')
    assert table['rows'][0] == {'id':'001', 'name':'Alice', 'amount':'123.50'}


def test_excel_preserves_leading_zeros_and_does_not_run_formulas():
    table = read_table('data.xlsx', excel([['id','name'],[12,'Alice']], zero=True))
    assert table['rows'][0]['id'] == '00012'
    with pytest.raises(ValueError, match='สูตร'):
        read_table('data.xlsx', excel([['id','amount'],['001','=1+1']]))


@pytest.mark.parametrize('filename,data',[
    ('data.xls',b'old'),('data.xlsm',b'macro'),('data.xlsx',b'broken'),
    ('data.csv',b'id,id\n1,2'),('data.csv',b'id\n'),
    ('data.csv',b'id\n'+b'a\n'*501),('data.csv',b'a,'*40+b'z\n'+b'x,'*40+b'y'),
    ('data.csv',b'id\n'+b'x'*2001),('data.csv',b'x'*2_000_001),
])
def test_invalid_tables_are_rejected(filename,data):
    with pytest.raises(ValueError):
        read_table(filename,data)


def test_xlsx_dimensions_bounded_before_iteration():
    workbook=Workbook()
    workbook.active['A1']='id'
    workbook.active['A2']='a'
    workbook.active['XFD20000']='overflow'
    output=BytesIO();workbook.save(output)
    with pytest.raises(ValueError,match='ขอบเขต'):
        read_table('wide.xlsx',output.getvalue())


def test_plan_is_data_only_deduplicated_scoped_and_flags_all_duplicates(tmp_path):
    store=AutomationStore(tmp_path/'plans.db')
    table=read_table('data.csv',b'id,name,unused\n001,Alice,private\n001,Bob,other\n002,,last')
    data=dict(chat_id='a',name='Import',target='User chosen app',source_hash='hash',table=table,mapping={'name':'Customer'},key_column='id')
    batch=store.prepare(**data)
    assert batch['counts']==dict(total=3,prepared=0,needs_attention=3,completed=0)
    assert batch['execution_available'] is False
    assert batch['status']=='prepared_not_executed'
    assert 'private' not in str(batch)
    assert store.prepare(**data)['id']==batch['id']
    assert store.list('b')==[]
    assert not store.delete('b',batch['id'])
    assert len(store.list('a'))==1
    assert store.delete('a',batch['id'])
    assert store.list('a')==[]


@pytest.mark.parametrize('mapping,target,name',[
    ({'name':'password'},'app','plan'),({'name':'   '},'app','plan'),
    ({'wrong':'Customer'},'app','plan'),({'name':'Customer'},' ','plan'),
    ({'name':'Customer'},'app',' '),({'name':'Same','id':'Same'},'app','plan'),
])
def test_invalid_mapping_or_secrets_rejected(tmp_path,mapping,target,name):
    with pytest.raises(ValueError):
        AutomationStore(tmp_path/'plans.db').prepare(chat_id='a',name=name,target=target,source_hash='hash',
            table=read_table('data.csv',b'id,name\n001,Alice'),mapping=mapping,key_column='id')


@pytest.mark.asyncio
async def test_http_inspect_prepare_reload_and_no_execute_endpoint():
    app=FastAPI();app.include_router(router,prefix='/automation')
    upload={'filename':'data.csv','content_base64':base64.b64encode(b'id,name\n001,Alice').decode()}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
        inspection=await client.post('/automation/inspect',json=upload)
        assert inspection.status_code==200
        assert inspection.json()['executed'] is False
        payload={**upload,'chat_id':'a','name':'Customers','target':'Chosen website','key_column':'id','mapping':{'name':'Customer'}}
        prepared=await client.post('/automation/prepare',json=payload)
        assert prepared.status_code==200
        batch=prepared.json()
        assert batch['counts']['completed']==0
        assert (await client.get('/automation/batches?chat_id=a')).json()['batches'][0]['id']==batch['id']
        assert (await client.delete(f"/automation/batches/{batch['id']}?chat_id=b")).status_code==404
        assert (await client.post('/automation/execute',json=payload)).status_code==404
        assert (await client.post('/automation/prepare',json={**payload,'approved':True})).status_code==422
        assert (await client.post('/automation/inspect',json={**upload,'content_base64':'not base64'})).status_code==422
        assert (await client.delete('/automation/batches?chat_id=b')).json()['deleted']==0
        assert (await client.delete('/automation/batches?chat_id=a')).json()['deleted']==1
        assert (await client.get('/automation/batches?chat_id=a')).json()['batches']==[]


@pytest.mark.asyncio
async def test_preparation_uses_existing_local_api_security(monkeypatch):
    from app.api import security
    monkeypatch.setattr(security,'api_token',lambda:'test-only-token')
    app=FastAPI();app.add_middleware(security.LocalAPISecurity)
    app.include_router(router,prefix='/automation')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
        assert (await client.get('/automation/batches?chat_id=a')).status_code==401
        assert (await client.get('/automation/batches?chat_id=a',headers={'X-NIVA-API-Token':'test-only-token'})).status_code==200
