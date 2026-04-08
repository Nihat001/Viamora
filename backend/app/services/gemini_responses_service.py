import json
from urllib import error, parse, request

from fastapi import HTTPException, status

from app.core.config import settings

ALLOWED_SCHEMA_FIELDS = {
    "type",
    "properties",
    "required",
    "description",
    "enum",
    "items",
}


def _ensure_api_key() -> str:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini chat integration is not configured.",
        )
    return settings.gemini_api_key


def _sanitize_schema_for_gemini(schema: dict | None) -> dict:
    if not isinstance(schema, dict):
        return {"type": "object", "properties": {}}

    sanitized: dict = {}
    for key, value in schema.items():
        if key not in ALLOWED_SCHEMA_FIELDS:
            continue

        if key == "properties" and isinstance(value, dict):
            sanitized["properties"] = {
                property_name: _sanitize_schema_for_gemini(property_schema)
                for property_name, property_schema in value.items()
                if isinstance(property_schema, dict)
            }
            continue

        if key == "items":
            sanitized["items"] = _sanitize_schema_for_gemini(value if isinstance(value, dict) else {})
            continue

        sanitized[key] = value

    if "type" not in sanitized:
        sanitized["type"] = "object"
    if sanitized["type"] == "object" and "properties" not in sanitized:
        sanitized["properties"] = {}
    return sanitized


def _to_gemini_tools(tools: list[dict]) -> list[dict]:
    function_declarations = []
    for tool in tools:
        if tool.get("type") != "function":
            continue
        # Gemini function declarations accept only a subset of JSON schema fields,
        # so we sanitize our richer planner tool schemas before sending them.
        function_declarations.append(
            {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": _sanitize_schema_for_gemini(
                    tool.get("parameters", {"type": "object", "properties": {}})
                ),
            }
        )
    return [{"functionDeclarations": function_declarations}] if function_declarations else []


def create_gemini_response(
    *,
    system_instruction: str | None,
    contents: list[dict],
    tools: list[dict],
) -> dict:
    api_key = _ensure_api_key()
    model = parse.quote(settings.gemini_model, safe="")
    payload: dict = {
        "contents": contents,
        "tools": _to_gemini_tools(tools),
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 700,
        },
    }
    if system_instruction:
        payload["system_instruction"] = {
            "parts": [{"text": system_instruction}],
        }

    req = request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=40) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        if exc.code == 429:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini chat provider rate limit reached. Please try again shortly.",
            ) from exc
        if exc.code in {401, 403}:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini chat integration rejected the API key or model access.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini chat provider error: {detail or exc.reason}",
        ) from exc
    except error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach the Gemini chat provider.",
        ) from exc


def extract_function_calls(response: dict) -> list[dict]:
    calls: list[dict] = []
    candidate = (response.get("candidates") or [{}])[0]
    content = candidate.get("content") or {}
    for part in content.get("parts", []):
        function_call = part.get("functionCall")
        if not function_call:
            continue
        calls.append(
            {
                "call_id": function_call.get("id") or function_call.get("name"),
                "name": function_call.get("name"),
                "arguments": function_call.get("args") or {},
            }
        )
    return calls


def extract_model_content(response: dict) -> dict | None:
    candidate = (response.get("candidates") or [{}])[0]
    content = candidate.get("content")
    return content if isinstance(content, dict) else None


def extract_output_text(response: dict) -> str:
    candidate = (response.get("candidates") or [{}])[0]
    content = candidate.get("content") or {}
    parts: list[str] = []
    for part in content.get("parts", []):
        text = part.get("text")
        if text:
            parts.append(text)
    return "\n".join(part.strip() for part in parts if part.strip()).strip()
