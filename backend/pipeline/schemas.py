"""Tool-input JSON schemas for the Bedrock calls of the content pipeline (one place for all).

These go into the Converse `toolConfig` as `inputSchema.json` (forced tool) AND are checked again
in code with jsonschema, because the model's tool input is not guaranteed to match the schema.
Keep them to the JSON Schema subset Bedrock tool specs accept (no $ref, no $defs).
"""

from __future__ import annotations

ID_PATTERN = "^[a-z][a-z0-9_]*$"
LANG_PATTERN = "^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$"

# ----------------------------------------------------------------------------- generation

GENERATE_TOOL_NAME = "submit_questions"
GENERATE_TOOL_DESCRIPTION = (
    "Submit new diagnosis questions for one concept. Every question has exactly one numeric answer."
)

GENERATED_QUESTION_SCHEMA: dict = {
    "type": "object",
    "required": ["text", "answer", "answer_type", "solution_expr", "key_terms", "mistakes"],
    "additionalProperties": False,
    "properties": {
        "text": {
            "type": "string",
            "minLength": 10,
            "maxLength": 400,
            "description": "The question in English. Inline LaTeX between $...$.",
        },
        "answer": {
            "type": "string",
            "minLength": 1,
            "maxLength": 20,
            "description": "Integer (12), decimal (0.25) or lowest-terms fraction (7/12).",
        },
        "answer_type": {"enum": ["integer", "decimal", "fraction"]},
        "solution_expr": {
            "type": "string",
            "minLength": 1,
            "maxLength": 120,
            "description": "Plain arithmetic (digits, + - * / **, brackets) equal to the answer.",
        },
        "key_terms": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "required": ["id", "text"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "pattern": ID_PATTERN, "maxLength": 40},
                    "text": {"type": "string", "minLength": 1, "maxLength": 40},
                },
            },
        },
        "mistakes": {
            "type": "array",
            "minItems": 1,
            "maxItems": 3,
            "items": {
                "type": "object",
                "required": ["answer", "misconception"],
                "additionalProperties": False,
                "properties": {
                    "answer": {"type": "string", "minLength": 1, "maxLength": 20},
                    "misconception": {"type": "string", "pattern": ID_PATTERN, "maxLength": 60},
                },
            },
        },
    },
}

GENERATE_TOOL_SCHEMA: dict = {
    "type": "object",
    "required": ["questions"],
    "additionalProperties": False,
    "properties": {
        "questions": {
            "type": "array",
            "minItems": 1,
            "maxItems": 10,
            "items": GENERATED_QUESTION_SCHEMA,
        },
    },
}

# ----------------------------------------------------------------------------- translation

TRANSLATE_TOOL_NAME = "submit_translations"
TRANSLATE_TOOL_DESCRIPTION = "Submit the translations of one maths question, one per language."

TRANSLATION_SCHEMA: dict = {
    "type": "object",
    "required": ["lang", "text", "key_terms"],
    "additionalProperties": False,
    "properties": {
        "lang": {"type": "string", "pattern": LANG_PATTERN},
        "text": {"type": "string", "minLength": 1, "maxLength": 2000},
        "key_terms": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "text"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "pattern": ID_PATTERN},
                    "text": {"type": "string", "minLength": 1, "maxLength": 60},
                },
            },
        },
    },
}

TRANSLATE_TOOL_SCHEMA: dict = {
    "type": "object",
    "required": ["translations"],
    "additionalProperties": False,
    "properties": {
        "translations": {
            "type": "array",
            "minItems": 1,
            "maxItems": 20,
            "items": TRANSLATION_SCHEMA,
        },
    },
}
