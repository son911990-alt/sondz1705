"""Authenticated, single-instance job API wrapping the existing SLIDEFORGE engine."""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import sqlite3
import subprocess
import tempfile
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from slideforge.content_intelligence.ingestion import SourceIngestionPipeline
from slideforge.design_intelligence.smart_presentation import SmartPresentationEngine

SUPPORTED = {".docx", ".pptx", ".xlsx", ".pdf", ".csv", ".txt", ".md", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_BYTES = 80 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_TOTAL_BYTES + 2 * 1024 * 1024
MAX_FILES = 10
MAX_ACTIVE_JOBS = 2
JOB_RETENTION_SECONDS = 7 * 24 * 60 * 60
DOWNLOAD_TOKEN_TTL = 24 * 60 * 60


def _data_root() -> Path:
    root = Path(os.environ.get("SLIDEFORGE_DATA_DIR", str(Path.home() / ".slideforge" / "data"))).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(_data_root() / "jobs.sqlite3", timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY, status TEXT NOT NULL, progress INTEGER NOT NULL,
        stage TEXT NOT NULL, prompt TEXT NOT NULL, created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL, result_json TEXT, error TEXT, expires_at INTEGER NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS downloads (
        token_hash TEXT PRIMARY KEY, job_id TEXT NOT NULL, artifact TEXT NOT NULL,
        expires_at INTEGER NOT NULL
    )""")
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _set_job(job_id: str, *, status: str, progress: int, stage: str,
             result: dict | None = None, error: str | None = None) -> None:
    with _db() as conn:
        conn.execute("UPDATE jobs SET status=?,progress=?,stage=?,updated_at=?,result_json=?,error=? WHERE id=?",
                     (status, progress, stage, _now(), json.dumps(result) if result else None, error, job_id))


_bearer = HTTPBearer(auto_error=False)


def _require_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None) -> None:
    expected = os.environ.get("SLIDEFORGE_API_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(503, "API is not configured: SLIDEFORGE_API_TOKEN must be set to at least 32 characters.")
    supplied = credentials.credentials if credentials and credentials.scheme.lower() == "bearer" else ""
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(401, "A valid Bearer token is required.", headers={"WWW-Authenticate": "Bearer"})


@asynccontextmanager
async def lifespan(_app):
    purge_expired_jobs()
    yield


app = FastAPI(title="SLIDEFORGE AI", version="6.0.0", description="Create editable PowerPoint decks and private PDF/PNG artifacts.", lifespan=lifespan)


class RequestBodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    """Enforce the request cap even when a client omits Content-Length."""
    def __init__(self, app, max_bytes: int = MAX_REQUEST_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        total = 0

        async def bounded_receive():
            nonlocal total
            message = await receive()
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_bytes:
                    raise RequestBodyTooLarge
            return message

        await self.app(scope, bounded_receive, send)


app.add_middleware(RequestBodyLimitMiddleware)
Auth = Annotated[None, Depends(_require_token)]


class ActionFileRef(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    id: str = Field(min_length=1, max_length=200)
    mime_type: str = Field(min_length=1, max_length=200)
    download_link: str = Field(min_length=1, max_length=2048)


class ActionJobRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000, description="User's natural-language presentation request and constraints")
    openaiFileIdRefs: list[ActionFileRef] = Field(min_length=1, max_length=MAX_FILES,
                                                  description="Up to ten files attached in this conversation; supported source types include DOCX, PPTX, XLSX, PDF, CSV, TXT, Markdown, and images")
    title: str | None = Field(default=None, max_length=200, description="Deck title inferred from the request or explicitly requested")
    audience: str | None = Field(default=None, max_length=300, description="Audience named in the natural-language request")
    purpose: str | None = Field(default=None, max_length=300, description="Presentation purpose, such as inform, persuade, teach, or report")
    slide_count: int | None = Field(default=None, ge=3, le=30, description="Requested number of slides, if stated")


class ActionFileOutput(BaseModel):
    name: str
    mime_type: str
    content: str = Field(description="Base64-encoded generated file content")


class ActionJobPollResponse(BaseModel):
    job_id: str
    status: str
    progress: int
    stage: str
    created_at: str
    updated_at: str
    result: dict | None = None
    error: str | None = None
    openaiFileResponse: list[ActionFileOutput] = Field(default_factory=list)
    artifact_size_limit_notice: str | None = None


@app.middleware("http")
async def limit_content_length(request: Request, call_next):
    length = request.headers.get("content-length")
    if length:
        try:
            if int(length) > MAX_REQUEST_BYTES:
                return JSONResponse(status_code=413, content={"detail": "Request exceeds the 82 MiB request limit."})
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
    return await call_next(request)


@app.exception_handler(RequestBodyTooLarge)
async def request_body_too_large(_request: Request, _exc: RequestBodyTooLarge):
    return JSONResponse(status_code=413, content={"detail": "Request exceeds the 82 MiB request limit."})


@app.get("/health")
def health():
    return {"status": "ok", "product": "SLIDEFORGE AI", "api": "6.0.0"}


def purge_expired_jobs() -> None:
    """Remove only expired directories created by this service, under its private data root."""
    root = _data_root()
    now = int(time.time())
    with _db() as conn:
        expired = [row["id"] for row in conn.execute("SELECT id FROM jobs WHERE expires_at < ?", (now,))]
        for job_id in expired:
            if re.fullmatch(r"[0-9a-f]{32}", job_id):
                job_dir = root / job_id
                if job_dir.resolve().parent == root.resolve() and job_dir.is_dir():
                    shutil.rmtree(job_dir)
            conn.execute("DELETE FROM downloads WHERE job_id=?", (job_id,))
            conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))


def _create_job_record(prompt: str) -> str:
    job_id = uuid.uuid4().hex
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        active = conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running') AND expires_at>=?", (int(time.time()),)).fetchone()[0]
        if active >= MAX_ACTIVE_JOBS:
            raise HTTPException(429, "The service already has two active jobs. Retry after one completes.", headers={"Retry-After": "30"})
        conn.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (job_id, "queued", 0, "queued", prompt, _now(), _now(), None, None, int(time.time()) + JOB_RETENTION_SECONDS))
    return job_id


@app.post("/v1/jobs", status_code=202)
async def create_job(background: BackgroundTasks, _auth: Auth,
                     prompt: Annotated[str, Form(min_length=3, max_length=4000)],
                     files: Annotated[list[UploadFile], File(min_length=1)],
                     title: Annotated[str | None, Form(max_length=200)] = None,
                     audience: Annotated[str | None, Form(max_length=300)] = None,
                     purpose: Annotated[str | None, Form(max_length=300)] = None,
                     slide_count: Annotated[int | None, Form(ge=3, le=30)] = None):
    if len(files) > MAX_FILES:
        raise HTTPException(413, f"At most {MAX_FILES} files are allowed.")
    job_id = _create_job_record(prompt)
    background.add_task(_run_job, job_id, prompt, title, audience, purpose, slide_count, files)
    return {"job_id": job_id, "status": "queued", "status_url": f"/v1/jobs/{job_id}"}


@app.post("/v1/actions/jobs", status_code=202, tags=["ChatGPT Actions"])
def create_action_job(body: ActionJobRequest, background: BackgroundTasks, _auth: Auth):
    """Custom GPT Actions adapter: accept short-lived OpenAI conversation file references."""
    job_id = _create_job_record(body.prompt)
    background.add_task(_run_action_job, job_id, body)
    return {"job_id": job_id, "status": "queued", "status_url": f"/v1/actions/jobs/{job_id}"}


@app.get("/v1/jobs/{job_id}")
def get_job(job_id: str, _auth: Auth):
    with _db() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None or row["expires_at"] < int(time.time()):
        raise HTTPException(404, "Job not found.")
    body = {"job_id": row["id"], "status": row["status"], "progress": row["progress"],
            "stage": row["stage"], "created_at": row["created_at"], "updated_at": row["updated_at"]}
    if row["result_json"]:
        body["result"] = json.loads(row["result_json"])
    if row["error"]:
        body["error"] = row["error"]
    return body


@app.get("/v1/actions/jobs/{job_id}", response_model=ActionJobPollResponse, tags=["ChatGPT Actions"])
def get_action_job(job_id: str, _auth: Auth):
    """Action polling endpoint; completed small artifacts are attached to the ChatGPT response."""
    body = get_job(job_id, None)
    result = body.get("result")
    if not result:
        return body
    base = _data_root() / job_id
    response_files = []
    too_large = []
    for name, media in (("presentation.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
                        ("presentation.pdf", "application/pdf"), ("preview.zip", "application/zip")):
        path = base / name
        if not path.is_file():
            continue
        if path.stat().st_size > 10 * 1024 * 1024:
            too_large.append(name)
            continue
        import base64
        response_files.append({"name": name, "mime_type": media, "content": base64.b64encode(path.read_bytes()).decode("ascii")})
    body["openaiFileResponse"] = response_files
    if too_large:
        body["artifact_size_limit_notice"] = "These artifacts exceed ChatGPT Actions' 10 MiB response-file limit: " + ", ".join(too_large)
    return body


def _issue_download(job_id: str, filename: str) -> str:
    token = secrets.token_urlsafe(32)
    with _db() as conn:
        conn.execute("INSERT INTO downloads VALUES (?,?,?,?)",
                     (hashlib.sha256(token.encode()).hexdigest(), job_id, filename, int(time.time()) + DOWNLOAD_TOKEN_TTL))
    return f"/v1/download/{token}"


@app.get("/v1/download/{token}")
def download(token: str, _auth: Auth):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with _db() as conn:
        row = conn.execute("SELECT job_id,artifact,expires_at FROM downloads WHERE token_hash=?", (token_hash,)).fetchone()
        if row is None or row["expires_at"] < int(time.time()):
            raise HTTPException(404, "Download link is invalid or expired.")
        job = conn.execute("SELECT status,expires_at FROM jobs WHERE id=?", (row["job_id"],)).fetchone()
    if job is None or job["status"] != "completed" or job["expires_at"] < int(time.time()):
        raise HTTPException(404, "Artifact is unavailable.")
    job_dir = _data_root() / row["job_id"]
    path = job_dir / row["artifact"]
    if not path.is_file() or path.parent.resolve() != job_dir.resolve():
        raise HTTPException(404, "Artifact is unavailable.")
    media = {"presentation.pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
             "presentation.pdf": "application/pdf", "preview.zip": "application/zip"}.get(path.name, "application/octet-stream")
    return FileResponse(path, media_type=media, filename=path.name,
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


async def _run_job(job_id: str, prompt: str, title: str | None, audience: str | None,
                   purpose: str | None, slide_count: int | None, files: list[UploadFile]) -> None:
    base = _data_root() / job_id
    input_dir = None
    inputs: list[Path] = []
    total = 0
    try:
        base.mkdir(mode=0o700, parents=True, exist_ok=False)
        input_dir = Path(tempfile.mkdtemp(prefix="input-", dir=base))
        _set_job(job_id, status="running", progress=5, stage="validating uploads")
        for upload in files:
            ext = Path(upload.filename or "").suffix.lower()
            if ext not in SUPPORTED:
                raise ValueError(f"Unsupported file extension: {ext or '(none)'}")
            original_name = Path(upload.filename or "source" + ext).name
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", original_name).strip("._")[:120] or "source" + ext
            path = input_dir / f"{uuid.uuid4().hex}_{safe_name}"
            size = 0
            with path.open("xb") as handle:
                while chunk := await upload.read(1024 * 1024):
                    size += len(chunk); total += len(chunk)
                    if size > MAX_FILE_BYTES:
                        raise ValueError(f"File {Path(upload.filename or path.name).name} exceeds the 25 MiB limit.")
                    if total > MAX_TOTAL_BYTES:
                        raise ValueError("Uploads exceed the 80 MiB total request limit.")
                    handle.write(chunk)
            if size == 0:
                raise ValueError(f"File {Path(upload.filename or path.name).name} is empty.")
            inputs.append(path)
        _set_job(job_id, status="running", progress=25, stage="extracting and analyzing sources")
        ingestion = await run_in_threadpool(SourceIngestionPipeline().run, inputs)
        docs = ingestion["extraction"]["documents"]
        if not docs:
            raise ValueError("No uploaded source could be extracted: " + json.dumps(ingestion["extraction"]["failures"], ensure_ascii=False))
        content = "\n\n".join(d["text"] for d in docs if d.get("text", "").strip())
        if not content.strip():
            raise ValueError("Sources contained no extractable text. For image-only or scanned files, configure Tesseract OCR.")
        _set_job(job_id, status="running", progress=55, stage="building editable PowerPoint")
        pptx_path = base / "presentation.pptx"
        generated = await run_in_threadpool(SmartPresentationEngine().export_pptx, content, str(pptx_path),
                                             title=title, audience=audience,
                                             purpose=purpose, slide_count=slide_count,
                                             asset_directory=str(input_dir))
        _set_job(job_id, status="running", progress=75, stage="rendering PDF and PNG previews")
        pdf_path = _convert_to_pdf(pptx_path, base)
        preview_dir = base / "preview"
        preview_dir.mkdir()
        _render_png(pdf_path, preview_dir)
        preview_zip = base / "preview.zip"
        shutil.make_archive(str(preview_zip.with_suffix("")), "zip", preview_dir)
        (base / "ingestion-report.json").write_text(json.dumps(ingestion["document_ingestion_report"], ensure_ascii=False, indent=2), encoding="utf-8")
        (base / "source-traceability.json").write_text(json.dumps(ingestion["source_traceability_report"], ensure_ascii=False, indent=2), encoding="utf-8")
        _set_job(job_id, status="running", progress=95, stage="validating artifacts")
        from slideforge.pptx_builder.qc import inspect_pptx
        from slideforge.pptx_builder.interaction import inspect_interaction_policy
        qc = inspect_pptx(pptx_path)
        if not qc.get("valid"):
            raise RuntimeError("PPTX structural validation failed: " + json.dumps(qc.get("errors", [])))
        interaction = inspect_interaction_policy(pptx_path)
        if not interaction.get("valid"):
            raise RuntimeError("PPTX click-only/autoplay policy failed: " + json.dumps(interaction.get("issues", [])))
        artifacts = {}
        for name in ("presentation.pptx", "presentation.pdf", "preview.zip", "ingestion-report.json", "source-traceability.json"):
            path = base / name
            artifacts[name] = {"size_bytes": path.stat().st_size, "sha256": _sha256(path), "download_url": _issue_download(job_id, name)}
        pngs = sorted(preview_dir.glob("*.png"))
        result = {"slide_count": qc["slide_count"], "editable_shapes": sum(s["shape_count"] for s in qc["slides"]),
                  "native_charts": qc["native_chart_count"], "preview_png_count": len(pngs),
                  "source_files": len(docs), "source_extraction_status": ingestion["extraction"]["status"],
                  "pptx_validation": qc, "click_only_policy": interaction,
                  "runtime_playback": generated["runtime_playback"], "artifacts": artifacts}
        _set_job(job_id, status="completed", progress=100, stage="completed", result=result)
    except Exception as exc:
        _set_job(job_id, status="failed", progress=100, stage="failed", error=f"{type(exc).__name__}: {exc}")
    finally:
        for upload in files:
            await upload.close()
        if input_dir is not None:
            shutil.rmtree(input_dir, ignore_errors=True)


async def _run_action_job(job_id: str, body: ActionJobRequest) -> None:
    """Download only OpenAI-hosted, short-lived file references, then use the same pipeline."""
    tmp = None
    uploads = []
    try:
        tmp = tempfile.TemporaryDirectory(prefix="slideforge-action-source-", dir=_data_root())
        _set_job(job_id, status="running", progress=5, stage="validating ChatGPT file references")
        total = 0
        for ref in body.openaiFileIdRefs:
            ext = Path(ref.name).suffix.lower()
            if ext not in SUPPORTED:
                raise ValueError(f"Unsupported source format in ChatGPT attachment: {ext or '(none)'}")
            path = Path(tmp.name) / f"{uuid.uuid4().hex}_{Path(ref.name).name}"
            size = await run_in_threadpool(_download_action_ref, ref.download_link, path)
            total += size
            if total > MAX_TOTAL_BYTES:
                raise ValueError("ChatGPT attachment files exceed the 80 MiB aggregate limit.")
            uploads.append(UploadFile(filename=Path(ref.name).name, file=path.open("rb")))
        await _run_job(job_id, body.prompt, body.title, body.audience, body.purpose, body.slide_count, uploads)
    except Exception as exc:
        _set_job(job_id, status="failed", progress=100, stage="failed", error=f"{type(exc).__name__}: {exc}")
        for upload in uploads:
            await upload.close()
    finally:
        if tmp is not None:
            tmp.cleanup()


def _download_action_ref(url: str, destination: Path) -> int:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "files.oaiusercontent.com" or parsed.port not in (None, 443) or parsed.username or parsed.password:
        raise ValueError("ChatGPT file links must use HTTPS on files.oaiusercontent.com.")
    addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("ChatGPT file host did not resolve exclusively to public addresses.")
    public_ip = addresses[0][4][0]

    class _PinnedHTTPSConnection(http.client.HTTPSConnection):
        def connect(self):
            sock = socket.create_connection((public_ip, 443), timeout=self.timeout)
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)

    connection = _PinnedHTTPSConnection(parsed.hostname, timeout=20, context=ssl.create_default_context())
    try:
        connection.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""), headers={"Accept": "application/octet-stream", "User-Agent": "SLIDEFORGE-AI/6.0"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"ChatGPT file download returned HTTP {response.status}.")
        length = response.getheader("Content-Length")
        if length and int(length) > MAX_FILE_BYTES:
            raise ValueError("A ChatGPT attachment exceeds the 25 MiB per-file limit.")
        written = 0
        with destination.open("xb") as output:
            while chunk := response.read(1024 * 1024):
                written += len(chunk)
                if written > MAX_FILE_BYTES:
                    raise ValueError("A ChatGPT attachment exceeds the 25 MiB per-file limit.")
                output.write(chunk)
        return written
    finally:
        connection.close()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _convert_to_pdf(pptx_path: Path, output_dir: Path) -> Path:
    exe = os.environ.get("SLIDEFORGE_SOFFICE") or shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        raise RuntimeError("PDF export requires LibreOffice (soffice) on PATH or SLIDEFORGE_SOFFICE pointing to it.")
    profile = (output_dir / "lo-profile").resolve().as_uri()
    result = subprocess.run([exe, "-env:UserInstallation=" + profile, "--headless", "--convert-to", "pdf", "--outdir", str(output_dir), str(pptx_path)],
                            capture_output=True, text=True, timeout=180, check=False)
    pdf_path = output_dir / (pptx_path.stem + ".pdf")
    if result.returncode or not pdf_path.is_file():
        raise RuntimeError(f"LibreOffice PDF conversion failed ({result.returncode}): {(result.stderr or result.stdout)[-2000:]}")
    return pdf_path


def _render_png(pdf_path: Path, output_dir: Path) -> None:
    exe = os.environ.get("SLIDEFORGE_PDFTOPPM") or shutil.which("pdftoppm")
    if not exe:
        raise RuntimeError("PNG preview export requires Poppler pdftoppm on PATH or SLIDEFORGE_PDFTOPPM pointing to it.")
    result = subprocess.run([exe, "-png", "-r", "120", str(pdf_path), str(output_dir / "slide")],
                            capture_output=True, text=True, timeout=180, check=False)
    if result.returncode or not list(output_dir.glob("*.png")):
        raise RuntimeError(f"Poppler preview rendering failed ({result.returncode}): {(result.stderr or result.stdout)[-2000:]}")


def main() -> None:
    import uvicorn
    uvicorn.run("slideforge.api:app", host=os.environ.get("SLIDEFORGE_HOST", "127.0.0.1"),
                port=int(os.environ.get("SLIDEFORGE_PORT", "8000")), workers=1)
