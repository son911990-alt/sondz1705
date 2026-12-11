# SLIDEFORGE Step 6.0 API and ChatGPT Actions

The API wraps the current `SourceIngestionPipeline`, `SmartPresentationEngine`, PPTX structural QA, LibreOffice PDF export, and Poppler PNG rendering. It is a deterministic source-to-deck pipeline; it does not call an LLM and does not claim to follow arbitrary creative instructions. ChatGPT supplies the natural-language request, maps explicit title/audience/purpose/slide-count preferences to the API fields, and can pass conversation attachments through the Actions file-reference adapter. The engine currently derives slide content and layout from the uploaded source; arbitrary tone or visual-style instructions are not yet applied by a language model.

## Run locally

Install the optional API/runtime groups in a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[api,test,ocr]"
```

Install LibreOffice and Poppler from their official project or OS distribution packages. The API does not download or install system tools. Tesseract plus the `ocr` extra is needed for scanned PDFs and text inside images; image-only material without OCR text is rejected rather than silently treated as understood. Set a random API secret (at least 32 characters) and a private data directory outside the repository:

```powershell
$env:SLIDEFORGE_API_TOKEN = (python -c "import secrets; print(secrets.token_urlsafe(40))")
$env:SLIDEFORGE_DATA_DIR = "$env:LOCALAPPDATA\SLIDEFORGE\private-data"
slideforge-api
```

The service binds to `127.0.0.1` by default. For remote use, deploy behind HTTPS/TLS and a trusted reverse proxy, keep the data volume private, restrict access to the API token, and use one API worker. Jobs/artifacts carry a seven-day retention; expired job directories are purged on the next service startup, and download capabilities expire after 24 hours. Uploaded source files are removed after processing. The current SQLite job store and worker are for a single instance; production multi-instance deployments need a shared job queue and private object storage with equivalent access controls and retention enforcement.

## Direct API flow

`POST /v1/jobs` accepts multipart fields `prompt`, one or more `files`, and optional `title`, `audience`, `purpose`, `slide_count`. Allowed extensions: DOCX, PPTX, XLSX, PDF, CSV, TXT, Markdown, and common raster images. Maximum 10 files, 25 MiB each, 80 MiB aggregate. Poll `GET /v1/jobs/{job_id}`; completed jobs include SHA-256 values and authenticated download paths for editable PPTX, PDF, and a ZIP of per-slide PNG previews. Use the same Bearer token to retrieve job state and artifacts.

Example:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/jobs `
  -H "Authorization: Bearer $env:SLIDEFORGE_API_TOKEN" `
  -F "prompt=Create a concise, evidence-based presentation for a leadership audience" `
  -F "title=Quarterly Review" `
  -F "files=@report.docx"
```

The live OpenAPI schema is at `/openapi.json`. `GET /health` is unauthenticated and contains no customer data.

## Container deployment preparation

The repository includes a Python 3.13 Docker image with LibreOffice Impress, Poppler, Tesseract, and required fonts. It runs as a non-root user with a read-only root filesystem, dropped Linux capabilities, a private persistent data volume, and the API port bound to loopback. Build and start it with Docker Compose after setting `SLIDEFORGE_API_TOKEN` in the deployment environment. Terminate HTTPS at a trusted reverse proxy and configure its request-body ceiling to at least 82 MiB while applying request-rate limits. Do not publish port 8000 directly to the Internet. The image and Compose configuration are preparation only; they must be built and smoke-tested in a Docker-enabled environment before production use.

```powershell
$env:SLIDEFORGE_API_TOKEN = (python -c "import secrets; print(secrets.token_urlsafe(40))")
docker compose up --build -d
```

The generated [GPT Actions OpenAPI schema](slideforge-gpt-actions.openapi.json) contains only the two Action endpoints and an intentionally invalid example server URL. Replace that URL with the deployed HTTPS origin before importing it. For production, source the Bearer secret from the platform's secret manager; do not put it in this repository, the image, or a public environment file.

## Security and operational boundaries

The app requires a single shared Bearer secret of at least 32 characters, caps requests even without `Content-Length`, accepts at most ten files at 25 MiB each and 80 MiB total, and allows two active jobs. Uploads use generated private paths and are removed after processing. Artifact identifiers are random capabilities stored as hashes, downloads also require Bearer authentication, and job/artifact paths are checked to remain inside the job directory. Expired jobs become inaccessible after seven days and are removed when the service next starts. `/health` is intentionally public and contains no job data.

There is no per-user identity, per-IP rate limiter, distributed queue, or automatic background retention sweeper. Put the service behind a TLS reverse proxy with request-rate and concurrency controls. SQLite and local storage make this a single-instance deployment; multi-instance use requires a shared queue and private object storage. The API itself does not terminate TLS.

## Custom GPT Action configuration

Deploy the API at a public HTTPS origin first. In the GPT editor, add an Action using the origin and its `/openapi.json`, configure API-key authentication as Bearer with the same secret in the `Authorization` header, and allow only the service host. The GPT can send uploaded conversation files to a POST operation via `openaiFileIdRefs`; this adapter accepts those expiring links only from `files.oaiusercontent.com`, uses no redirects, verifies public DNS results, and enforces the same byte limits. It fetches the files immediately because those links are short-lived.

Call `POST /v1/actions/jobs` with `prompt` and `openaiFileIdRefs` plus optional structured preferences. Poll `GET /v1/actions/jobs/{job_id}`. On completion the API returns `openaiFileResponse` with up to three generated files (PPTX, PDF, preview ZIP), provided each is no larger than 10 MiB; larger artifacts remain available through the authenticated direct API paths for a client that can present the Bearer token. Action POST operations are consequential by default; review the generated deck before distributing it.

This repository does not configure a GPT, provide a public deployment, or contain a service token. ChatGPT Projects do not execute this Python source; use an external hosted API through Actions or a separately built client integration. GPT Actions availability and file-transfer limits depend on the current ChatGPT plan/workspace. Confirm the Action editor accepts the imported schema and run the Action test against the deployed HTTPS endpoint before describing the GPT integration as live.

## End-to-end acceptance

Run `python -m pytest tests/test_api.py -q`. The rendering acceptance test is skipped unless both `soffice` and `pdftoppm` are present. On a configured host it uploads a DOCX via HTTP, waits for real ingestion and generation, verifies an editable PPTX opens with `python-pptx`, checks that PDF/PNG counts align, and downloads all results through authenticated URLs. GitHub Actions installs LibreOffice and Poppler and runs this test. It does not verify Microsoft PowerPoint playback; the PPTX result explicitly reports runtime playback as not tested.
