from datetime import datetime, UTC, timedelta
import pytest
from app.runtime.workspaces import WorkspaceService
from app.runtime.automatic_association import synchronize, presence


def at(age):
    return (datetime.now(UTC)-timedelta(seconds=age)).isoformat()


def desktop(age=20, **extra):
    return {"available":True,"appName":"Code","windowTitle":"main.py - farm","windowId":7,
            "observedAt":at(age),"isCurrent":True,"source":"foreground-window",**extra}


def inventory(age=19, apps=None, **extra):
    return {"available":True,"applicationsComplete":True,"observedAt":at(age),
            "applications":apps if apps is not None else [{"appName":"Code","windowsComplete":True,"windows":[{"title":"main.py - farm","windowId":7}]}],**extra}


def resolved(path):
    return {"status":"resolved","path":str(path),"source":"editor_bridge","candidates":[],"limitations":[]}


def sync(service, chat, discovery, owner=None, inv=None, **extra):
    with service.lock:
        return synchronize(service,chat,discovery,{"desktop_context":owner,"context_inventory":inv,**extra})


def test_association_is_ephemeral_chat_scoped_and_does_not_rebind_tools(tmp_path, monkeypatch):
    a,b=tmp_path/'farm',tmp_path/'other';a.mkdir();b.mkdir()
    service=WorkspaceService(tmp_path/'state.json')
    monkeypatch.setattr(service,'_rebind',lambda _:pytest.fail('Automatic association cannot retarget live tools'))
    sync(service,'a',resolved(a),desktop(),inventory())
    assert service.state('a')['current']==str(a)
    assert service.state('b')['current'] is None
    sync(service,'b',resolved(b),desktop(10),inventory(9))
    assert service.state('a')['current']==str(a)
    assert service.state('b')['current']==str(b)
    assert not service.state_path.exists()
    assert WorkspaceService(service.state_path).state('a')['current'] is None


def test_focus_on_niva_keeps_live_work_without_reusing_stale_closed_window(tmp_path):
    root=tmp_path/'farm';root.mkdir();s=WorkspaceService(tmp_path/'state.json')
    owner=desktop();sync(s,'a',resolved(root),owner,inventory())
    cached={**owner,'source':'last-owner-window','isCurrent':False}
    result=sync(s,'a',resolved(root),cached,inventory(10))
    assert result['source']=='verified_open_work_context'
    closed=inventory(8,apps=[])
    sync(s,'a',resolved(root),cached,closed)
    sync(s,'a',resolved(root),cached,closed)
    assert s.state('a')['current']==str(root) # Repeated copy of one snapshot is not two observations.
    result=sync(s,'a',resolved(root),cached,inventory(6,apps=[]))
    assert result['path'] is None
    assert s.state('a')['current'] is None
    assert s.state('a')['association']['reason']=='work_closed'
    sync(s,'a',resolved(root),cached,inventory(4,apps=[]))
    assert s.state('a')['current'] is None


def test_window_close_with_app_still_running_detaches_only_the_observed_window(tmp_path):
    root=tmp_path/'farm';root.mkdir();s=WorkspaceService(tmp_path/'state.json')
    owner=desktop();sync(s,'a',resolved(root),owner,inventory())
    apps=[{'appName':'Code','windowsComplete':True,'windows':[{'title':'different project','windowId':99}]}]
    for age in [10,5]:
        sync(s,'a',resolved(root),{**owner,'isCurrent':False},inventory(age,apps))
    assert s.state('a')['current'] is None


def test_permission_gaps_never_mean_closed_and_expiry_does_not_restore_old_binding(tmp_path):
    root=tmp_path/'farm';root.mkdir();s=WorkspaceService(tmp_path/'state.json')
    s.bind_chat('a',str(root),approved=True)
    owner=desktop();sync(s,'a',resolved(root),owner,inventory())
    for age in [10,5]:
        inv=inventory(age,apps=[],applicationsComplete=False)
        sync(s,'a',resolved(root),{**owner,'isCurrent':False},inv)
    assert s.state('a')['current']==str(root)
    s.automatic['a']['seen']-=91
    assert s.state('a')['current'] is None
    assert s.state('a')['association']['reason']=='observation_expired'


def test_browser_tab_identity_checks_complete_coverage_not_titles():
    record={'app':'Google Chrome','target':{'windowId':3,'tabId':44}}
    inv=inventory(apps=[{'appName':'Google Chrome'}],tabsComplete=['Google Chrome'],tabs=[{'browser':'Google Chrome','windowId':3,'tabId':44}])
    assert presence(record,inv)=='open'
    assert presence(record,{**inv,'tabs':[]})=='closed'
    assert presence(record,{**inv,'tabs':[],'tabsComplete':[]})=='unknown'


def test_stale_observations_cannot_overwrite_new_project_and_revocation_clears(tmp_path):
    a,b=tmp_path/'farm',tmp_path/'other';a.mkdir();b.mkdir();s=WorkspaceService(tmp_path/'state.json')
    old_owner=desktop(25);old_inv=inventory(24)
    sync(s,'a',resolved(a),old_owner,old_inv)
    sync(s,'a',resolved(b),desktop(5,windowId=8),inventory(4,apps=[{'appName':'Code','windows':[{'windowId':8}]}]))
    sync(s,'a',resolved(a),old_owner,old_inv)
    assert s.state('a')['current']==str(b)
    sync(s,'a',resolved(a),context_sources={'foreground':False})
    assert s.state('a')['current'] is None
    sync(s,'a',resolved(b),desktop(5,windowId=8),inventory(4,apps=[{'appName':'Code','windows':[{'windowId':8}]}]))
    assert s.state('a')['current'] is None # An in-flight pre-revocation observation cannot reattach.


def test_ambiguous_project_never_becomes_an_attachment(tmp_path):
    s=WorkspaceService(tmp_path/'state.json')
    result=sync(s,'a',{'status':'ambiguous','path':None,'source':''},desktop(),inventory())
    assert result['path'] is None
    assert s.state('a')['current'] is None


def test_owner_named_read_context_is_expiring_and_never_write_authority(tmp_path, monkeypatch):
    root=tmp_path/'farm';root.mkdir();s=WorkspaceService(tmp_path/'state.json')
    monkeypatch.setattr(s,'_rebind',lambda *args:pytest.fail('Read context cannot retarget tools'))
    named={**resolved(root),'source':'owner_named_project'}
    sync(s,'a',named)
    assert s.state('a')['current']==str(root)
    assert s.state('b')['current'] is None
    assert s.state()['current'] is None
    assert s.is_authorized(str(root))  # Read scope, not approval to modify files.
    assert s.automatic['a']['focused'] is False
    assert not s.state_path.exists()
    s.automatic['a']['seen']-=91
    assert s.state('a')['current'] is None


def test_other_foreground_work_is_not_replaced_with_old_project_during_chat(tmp_path):
    root=tmp_path/'farm';root.mkdir();s=WorkspaceService(tmp_path/'state.json')
    sync(s,'a',resolved(root),desktop(),inventory())
    other=desktop(10,appName='Preview',windowTitle='a different document',windowId=9)
    unavailable={'status':'unavailable','path':None,'source':''}
    sync(s,'a',unavailable,other,inventory(9))
    result=sync(s,'a',unavailable,{**other,'isCurrent':False,'source':'last-owner-window'},inventory(5))
    assert result['path'] is None
    assert s.state('a')['current']==str(root) # Open, but not silently chosen as current work.


def test_discovery_endpoint_uses_temporary_binding_without_manual_selection(tmp_path, monkeypatch):
    from app.api import runtime as api
    from app.editor.service import editor_context_service
    root=tmp_path/'farm';root.mkdir();(root/'.git').mkdir()
    service=WorkspaceService(tmp_path/'state.json')
    monkeypatch.setattr(api,'workspace_service',service)
    monkeypatch.setattr(editor_context_service,'metadata',lambda:{'available':True,'workspace':str(root),'folder':str(root)})
    owner=desktop()
    request=api.ProjectDiscoveryRequest(context_task_id='a',bind=True,context={'desktop_context':owner,'context_inventory':inventory()})
    attached=api.runtime_discover_project(request)
    assert attached['current']==str(root)
    assert attached['write_permission_granted'] is False
    assert not service.state_path.exists()
    for age in [8,4]:
        request.context={'desktop_context':{**owner,'source':'last-owner-window','isCurrent':False},'context_inventory':inventory(age,apps=[])}
        detached=api.runtime_discover_project(request)
    assert detached['current'] is None
    assert detached['discovery']['path'] is None
