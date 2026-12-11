"""API acceptance checks. Rendering E2E executes only where system tools exist."""
from __future__ import annotations

import io
import hashlib
import json
from pathlib import Path
import os
import secrets
import shutil
import zipfile

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from docx import Document
from pypdf import PdfReader
from pptx import Presentation
from PIL import Image

from slideforge.api import app
from slideforge.api import RequestBodyLimitMiddleware, RequestBodyTooLarge


def _docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("Coastal restoration", 0)
    doc.add_paragraph("This report explains the restoration plan and its goals.")
    doc.add_paragraph("The first phase maps damaged habitats and documents baseline conditions.")
    doc.add_paragraph("Teams plant native vegetation, monitor survival, and adjust methods each season.")
    doc.add_paragraph("The report recommends publishing measured outcomes with their source records.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def api_environment(tmp_path, monkeypatch):
    token = secrets.token_urlsafe(40)
    monkeypatch.setenv("SLIDEFORGE_API_TOKEN", token)
    monkeypatch.setenv("SLIDEFORGE_DATA_DIR", str(tmp_path / "private-data"))
    return token


def test_api_requires_bearer_token(api_environment):
    with TestClient(app) as client:
        response = client.post("/v1/jobs", data={"prompt": "Create a source-based deck"}, files={"files": ("report.docx", _docx_bytes())})
    assert response.status_code == 401


def test_openapi_exposes_gpt_action_file_transfer_and_bearer_auth():
    schema = app.openapi()
    request_ref = schema["paths"]["/v1/actions/jobs"]["post"]["requestBody"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    response_ref = schema["paths"]["/v1/actions/jobs/{job_id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    assert "openaiFileIdRefs" in schema["components"]["schemas"][request_ref]["properties"]
    assert "openaiFileResponse" in schema["components"]["schemas"][response_ref]["properties"]
    assert {"HTTPBearer": []} in schema["paths"]["/v1/actions/jobs"]["post"]["security"]
    static_path = Path(__file__).resolve().parents[1] / "docs" / "slideforge-gpt-actions.openapi.json"
    static = json.loads(static_path.read_text(encoding="utf-8"))
    assert set(static["paths"]) == {"/v1/actions/jobs", "/v1/actions/jobs/{job_id}"}
    assert static["servers"][0]["url"] == "https://your-deployed-host.example.invalid"


def test_chunked_request_without_content_length_is_capped(api_environment):
    from fastapi.responses import JSONResponse

    probe = FastAPI()
    probe.add_middleware(RequestBodyLimitMiddleware, max_bytes=4)

    @probe.exception_handler(RequestBodyTooLarge)
    async def too_large(_request, _exc):
        return JSONResponse(status_code=413, content={"detail": "too large"})

    @probe.post("/")
    async def read_all(request: Request):
        return {"bytes": len(await request.body())}

    with TestClient(probe) as client:
        response = client.post("/", content=iter([b"123", b"456"]))
    assert response.status_code == 413, response.text


def test_active_jobs_are_bounded(api_environment):
    from fastapi import HTTPException
    from slideforge.api import MAX_ACTIVE_JOBS, _create_job_record, _set_job

    for index in range(MAX_ACTIVE_JOBS):
        job_id = _create_job_record(f"request {index}")
        _set_job(job_id, status="running", progress=5, stage="test")
    with pytest.raises(HTTPException) as error:
        _create_job_record("overflow")
    assert error.value.status_code == 429


def test_artifact_requires_bearer_and_rejects_traversal(api_environment):
    from slideforge.api import _create_job_record, _issue_download

    token = api_environment
    job_id = _create_job_record("safe artifact test")
    from slideforge.api import _set_job, _db
    _set_job(job_id, status="completed", progress=100, stage="completed")
    from pathlib import Path
    job_dir = Path(os.environ["SLIDEFORGE_DATA_DIR"]) / job_id
    job_dir.mkdir()
    (job_dir / "presentation.pptx").write_bytes(b"private test artifact")
    (job_dir.parent / "outside.txt").write_text("not a job artifact")
    safe_url = _issue_download(job_id, "presentation.pptx")
    bad_token = secrets.token_urlsafe(32)
    with _db() as conn:
        conn.execute("INSERT INTO downloads VALUES (?,?,?,?)",
                     (hashlib.sha256(bad_token.encode()).hexdigest(), job_id, "../outside.txt", 4_000_000_000))
    headers = {"Authorization": f"Bearer {token}"}
    with TestClient(app) as client:
        assert client.get(safe_url).status_code == 401
        assert client.get(safe_url, headers=headers).content == b"private test artifact"
        assert client.get(f"/v1/download/{bad_token}", headers=headers).status_code == 404


def test_api_rejects_unsupported_extension(api_environment):
    token = api_environment
    with TestClient(app) as client:
        response = client.post("/v1/jobs", headers={"Authorization": f"Bearer {token}"},
                               data={"prompt": "Create a source-based deck"}, files={"files": ("report.exe", b"not a document")})
        assert response.status_code == 202
        payload = response.json()
        assert payload["status"] == "queued"
        status = client.get(payload["status_url"], headers={"Authorization": f"Bearer {token}"}).json()
        assert status["status"] == "failed"
        assert "Unsupported file extension" in status["error"]


@pytest.mark.skipif(bool(shutil.which("soffice")), reason="LibreOffice is present; run the real render E2E instead")
def test_real_ingestion_and_pptx_generation_reports_missing_pdf_renderer(tmp_path, monkeypatch, api_environment):
    from pptx import Presentation

    headers = {"Authorization": f"Bearer {api_environment}"}
    with TestClient(app) as client:
        created = client.post("/v1/jobs", headers=headers,
                             data={"prompt": "Create a concise presentation from the attached source", "title": "Coastal Restoration", "slide_count": "3"},
                             files={"files": ("coastal-report.docx", _docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert created.status_code == 202, created.text
        status = client.get(created.json()["status_url"], headers=headers).json()
        assert status["status"] == "failed"
        assert "PDF export requires LibreOffice" in status["error"]
        pptx_path = tmp_path / "private-data" / created.json()["job_id"] / "presentation.pptx"
        prs = Presentation(pptx_path)
        assert len(prs.slides) >= 3
        assert sum(len(slide.shapes) for slide in prs.slides) > 0


@pytest.mark.skipif(not shutil.which("soffice") or not shutil.which("pdftoppm"),
                    reason="full export E2E requires LibreOffice and Poppler")
def test_document_to_pptx_pdf_png_and_secure_download(api_environment):
    headers = {"Authorization": f"Bearer {api_environment}"}
    with TestClient(app) as client:
        created = client.post("/v1/jobs", headers=headers,
                             data={"prompt": "Create a concise presentation from the attached source", "title": "Coastal Restoration", "slide_count": "3"},
                             files={"files": ("coastal-report.docx", _docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert created.status_code == 202, created.text
        status = client.get(created.json()["status_url"], headers=headers).json()
        assert status["status"] == "completed", status
        result = status["result"]
        assert result["slide_count"] == result["preview_png_count"]
        assert result["pptx_validation"]["valid"] is True
        assert result["editable_shapes"] > 0
        assert len(result["artifacts"]["presentation.pptx"]["sha256"]) == 64
        downloads = {}
        for name in ("presentation.pptx", "presentation.pdf", "preview.zip"):
            artifact = result["artifacts"][name]
            response = client.get(artifact["download_url"], headers=headers)
            assert response.status_code == 200
            assert len(response.content) == artifact["size_bytes"]
            downloads[name] = response.content
        downloaded_pptx = Presentation(io.BytesIO(downloads["presentation.pptx"]))
        assert len(downloaded_pptx.slides) == result["slide_count"]
        assert sum(len(slide.shapes) for slide in downloaded_pptx.slides) == result["editable_shapes"]
        assert len(PdfReader(io.BytesIO(downloads["presentation.pdf"])).pages) == result["slide_count"]
        zip_path = io.BytesIO(downloads["preview.zip"])
        with zipfile.ZipFile(zip_path) as archive:
            pngs = [x for x in archive.namelist() if x.lower().endswith(".png")]
            assert len(pngs) == result["slide_count"]
            decoded_previews = {}
            for name in pngs:
                with Image.open(io.BytesIO(archive.read(name))) as image:
                    image.verify()
                    assert image.width > 0 and image.height > 0
                decoded_previews[name] = archive.read(name)

        artifact_dir_value = os.environ.get("SLIDEFORGE_API_E2E_ARTIFACT_DIR")
        if artifact_dir_value:
            artifact_dir = Path(artifact_dir_value)
            artifact_dir.mkdir(parents=True, exist_ok=True)
            (artifact_dir / "presentation.pptx").write_bytes(downloads["presentation.pptx"])
            (artifact_dir / "presentation.pdf").write_bytes(downloads["presentation.pdf"])
            (artifact_dir / "preview.zip").write_bytes(downloads["preview.zip"])
            preview_dir = artifact_dir / "preview"
            preview_dir.mkdir(exist_ok=True)
            for name, data in decoded_previews.items():
                if Path(name).name != name:
                    raise AssertionError(f"Unsafe preview member name: {name}")
                (preview_dir / name).write_bytes(data)
            columns, cell_w, cell_h = 2, 480, 300
            rows = (len(pngs) + columns - 1) // columns
            sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), "white")
            from PIL import ImageDraw
            draw = ImageDraw.Draw(sheet)
            for index, name in enumerate(pngs):
                with Image.open(io.BytesIO(decoded_previews[name])) as image:
                    thumb = image.convert("RGB")
                    thumb.thumbnail((cell_w - 20, cell_h - 40))
                    x = (index % columns) * cell_w + (cell_w - thumb.width) // 2
                    y = (index // columns) * cell_h + 4
                    sheet.paste(thumb, (x, y))
                    draw.text(((index % columns) * cell_w + 10, (index // columns) * cell_h + cell_h - 28), name, fill="black")
            sheet.save(artifact_dir / "contact-sheet.png")
            evidence = {
                "input_format": "DOCX",
                "api_job_status": status["status"],
                "downloaded_via_authenticated_api": ["presentation.pptx", "presentation.pdf", "preview.zip"],
                "slides": result["slide_count"],
                "editable_shapes": result["editable_shapes"],
                "native_charts": result["native_charts"],
                "pdf_pages": len(PdfReader(io.BytesIO(downloads["presentation.pdf"])).pages),
                "preview_png_count": len(decoded_previews),
                "pptx_validation": result["pptx_validation"]["valid"],
                "click_only_xml": result["click_only_policy"]["valid"],
            }
            (artifact_dir / "E2E_REPORT.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
            manifest = []
            for path in sorted(artifact_dir.rglob("*")):
                if path.is_file() and path.name != "SHA256SUMS.txt":
                    manifest.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(artifact_dir).as_posix()}")
            (artifact_dir / "SHA256SUMS.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")


def test_gpt_action_file_reference_rejects_non_openai_host():
    from slideforge.api import _download_action_ref
    with pytest.raises(ValueError, match="files.oaiusercontent.com"):
        _download_action_ref("https://example.com/file.docx", __import__("pathlib").Path("unused.docx"))
