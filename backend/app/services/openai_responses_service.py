from app.services.gemini_responses_service import (
    create_gemini_response,
    extract_function_calls,
    extract_output_text,
)


def create_openai_response(
    *,
    input_items: list[dict],
    tools: list[dict],
    previous_response_id: str | None = None,
) -> dict:
    return create_gemini_response(
        system_instruction=None,
        contents=input_items,
        tools=tools,
    )
