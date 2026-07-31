import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "submaster"))
from submaster import Job, generate_id, ProgressParser

def test_job_creation():
    job = Job(job_id="test", command="echo", priority=5)
    assert job.status == "queued" and job.priority == 5

def test_progress_blender():
    assert ProgressParser.parse("blender -b f.blend -f 1..100", "Fra:50") == 50.0

def test_progress_epoch():
    assert ProgressParser.parse("python train.py", "Epoch 50/100") == 50.0

def test_progress_pct():
    assert ProgressParser.parse("cmd", "75%") == 75.0

def test_generate_id():
    jid = generate_id()
    assert jid.startswith("job_") and len(jid) > 20

def test_priority_sort():
    jobs = [Job("a","",1), Job("b","",10), Job("c","",5)]
    jobs.sort(key=lambda j: j.priority, reverse=True)
    assert [j.job_id for j in jobs] == ["b","c","a"]