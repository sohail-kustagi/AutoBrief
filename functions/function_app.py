"""Azure Functions Python v2 skeleton for AutoBrief deterministic validation & diffing."""

import json
import logging

import azure.functions as func

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)


@app.route(route="health", methods=["GET"])
def health(req: func.HttpRequest) -> func.HttpResponse:
    """Basic health check endpoint for Phase 1/3 readiness."""
    return func.HttpResponse(
        json.dumps({"status": "ok", "service": "autobrief-functions"}),
        mimetype="application/json",
        status_code=200,
    )


@app.route(route="validate-and-diff", methods=["POST"])
def validate_and_diff(req: func.HttpRequest) -> func.HttpResponse:
    """Stub endpoint for Day 3 JSON schema validation, quote enrichment, and Cosmos DB diffing."""
    logging.info("Received validate-and-diff request (Phase 1 stub).")
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            json.dumps({"error": "Invalid JSON payload"}),
            mimetype="application/json",
            status_code=400,
        )

    return func.HttpResponse(
        json.dumps(
            {
                "status": "stub",
                "message": "Full validation and Cosmos DB baseline diffing will be implemented in Phase 3 (Day 3).",
                "received_keys": sorted(body.keys()) if isinstance(body, dict) else [],
            }
        ),
        mimetype="application/json",
        status_code=200,
    )
