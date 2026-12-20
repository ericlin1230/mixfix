"""End-to-end FastAPI server tests (system info, demo job, remix, FLAC download)."""

import time

from fastapi.testclient import TestClient

from mixfix.server import app


def test_server_demo_and_remix_flow():
    client = TestClient(app)

    # 1. Index & system info
    r_idx = client.get("/")
    assert r_idx.status_code == 200
    assert "MixFix" in r_idx.text

    r_sys = client.get("/api/system")
    assert r_sys.status_code == 200
    sys_data = r_sys.json()
    assert "hardware" in sys_data
    assert "presets" in sys_data

    # 2. Trigger synthetic bad-mix demo job
    r_demo = client.post("/api/demo")
    assert r_demo.status_code == 200
    job_id = r_demo.json()["job_id"]

    # Wait for background task (TestClient runs BackgroundTasks synchronously before returning)
    r_job = client.get(f"/api/jobs/{job_id}")
    assert r_job.status_code == 200
    job = r_job.json()
    assert job["status"] == "done"
    assert job["report"]["after"]["true_peak_db"] <= -0.95

    # 3. Verify lossless FLAC & stem WAV downloads
    r_flac = client.get(job["audio"]["fixed_flac"])
    assert r_flac.status_code == 200
    assert r_flac.content[:4] == b"fLaC"

    r_vox = client.get(job["audio"]["stems"]["vocals"])
    assert r_vox.status_code == 200
    assert r_vox.content[:4] == b"RIFF"

    # 4. Fast cached-stem remix with Vocal Forward preset
    r_remix = client.post(
        f"/api/jobs/{job_id}/remix",
        json={
            "preset": "vocal_forward",
            "vocal_clarity": 0.95,
            "drum_punch": 0.55,
            "mud_cleanup": 0.80,
            "stereo_width": 0.60,
            "target_lufs": -14.0,
            "separator_backend": "dsp_fallback",
        },
    )
    assert r_remix.status_code == 200
    r_job2 = client.get(f"/api/jobs/{job_id}")
    assert r_job2.json()["status"] == "done"
