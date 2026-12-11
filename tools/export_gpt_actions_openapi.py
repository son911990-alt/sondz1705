"""Export the two ChatGPT Action endpoints from the running app's OpenAPI model."""
from __future__ import annotations

import json
from pathlib import Path

from slideforge.api import app


def main() -> None:
    schema = app.openapi()
    schema["info"]["title"] = "SLIDEFORGE GPT Actions"
    schema["info"]["description"] = "Create a slide deck from conversation attachments, poll progress, and receive generated files. Replace the example server with the deployed HTTPS origin before importing."
    schema["servers"] = [{"url": "https://your-deployed-host.example.invalid"}]
    schema["paths"] = {
        path: details
        for path, details in schema["paths"].items()
        if path in {"/v1/actions/jobs", "/v1/actions/jobs/{job_id}"}
    }
    target = Path(__file__).resolve().parents[1] / "docs" / "slideforge-gpt-actions.openapi.json"
    target.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
