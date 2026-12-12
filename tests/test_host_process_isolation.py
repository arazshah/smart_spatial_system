import json
import os
import subprocess
import sys
from pathlib import Path

CODE = r"""
import json,sys
from pathlib import Path
from smart_spatial_system.host_worker import create_worker_app
from orchestrator.plugin_config_store import read_plugin_config,write_plugin_config
root=Path.cwd(); label=sys.argv[1]; phase=sys.argv[2]
import dotenv
dotenv_calls=[]
dotenv.load_dotenv=lambda *args,**kwargs: dotenv_calls.append(True)
app=create_worker_app(); s=app.state.service
assert dotenv_calls==[], 'A context worker must not load a shared checkout dotenv file.'
if phase=='write':
    p=s.create_project(name=label)
    u=s.save_upload(filename='same.geojson',content=b'{"type":"FeatureCollection","features":[]}',content_type='application/geo+json',kind='vector',user_context={'label':label},project_id=p['project_id'])
    s._remember(request_id='same',record={'request_id':'same','query':label,'production_response':{'status':'success','answer':label},'feedback':{'comment':label}})
    s._persist_outputs_for_record(s.get_request('same'))
    s.update_plugin_state('buffer_analysis',enabled=label=='a')
    write_plugin_config('buffer_analysis',parsed={'default_distance':1 if label=='a' else 2})
    s.weight_store.set_weight('plugin','buffer_analysis',1 if label=='a' else 2)
    s.save_weights()
    for path in [root/'artifacts/reports/same.txt',root/'output/plugins/same.txt',s.runtime_paths.cache/'same.txt']:
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(label)
print(json.dumps({'query':s.get_request('same')['query'],'feedback':s.get_request('same')['feedback']['comment'],
 'projects':[p['name'] for p in s.list_projects()], 'uploads':len(s.list_uploads()),
 'persisted':s.get_request('same')['production_response'].get('metadata',{}).get('outputs_persisted',False), 'output':s.get_output_manifest('same')['request_id'], 'config':read_plugin_config('buffer_analysis')['parsed']['default_distance'],
 'enabled':s.get_plugin('buffer_analysis')['enabled'],'weights':s.get_weights()['plugin_weights']['buffer_analysis'],
 'files':[(root/x).read_text() for x in ['artifacts/reports/same.txt','output/plugins/same.txt','var/cache/same.txt']]}))
"""


def test_two_concurrent_workers_and_restart_preserve_independent_state(tmp_path):
    import importlib.util

    assert importlib.util.find_spec("smart_spatial_system.host_worker") is not None
    from smart_spatial_system import host_worker

    assert callable(getattr(host_worker, "prepare_worker", None))
    before = dict(os.environ)
    roots = [tmp_path / "a", tmp_path / "b"]
    for root in roots:
        host_worker.prepare_worker(root)

    def start(root, phase):
        env = {
            **os.environ,
            "SMART_SPATIAL_CONTEXT_ROOT": str(root),
            "SMART_SPATIAL_API_KEY": "server-only-test-key",
            "GEOCHAT_PLUGIN_CONFIG_DIR": str(root / "config/plugins"),
            "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        }
        return subprocess.Popen(
            [sys.executable, "-c", CODE, root.name, phase],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    for phase in ["write", "read"]:
        processes = [start(root, phase) for root in roots]
        for label, p in zip(["a", "b"], processes):
            out, err = p.communicate(timeout=60)
            assert p.returncode == 0, err
            data = json.loads(out)
            assert data["query"] == data["feedback"] == label
            assert data["persisted"] is True
            assert data["projects"] == [label] and data["uploads"] == 1
            assert data["files"] == [label] * 3
            assert data["config"] == data["weights"] == (1 if label == "a" else 2)
            assert data["enabled"] == (label == "a")
    assert dict(os.environ) == before
