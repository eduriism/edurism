"""Live on-demand translation for POST /translate (BUILD_PLAN A6).

    cache hit (DynamoDB, same source hash) -> return it (cached=True)
    miss -> Bedrock forced-tool call -> validate in code -> one retry with the reasons
         -> store (conditional put) -> return (cached=False)

The source is always the English text and English key-term words. Validation is hand-written
plus `app.text_checks.translation_problems` (no jsonschema/sympy: they are not in the Lambda).

DynamoDB item (table key `pk`):
    pk                  "<item id>#<base language>"
    lang                the base language
    text                the translated text
    key_terms           List of Maps {id, text}, in the item's key-term order
    source_hash         live_source_hash(): pipeline.common.source_hash(en text, en terms,
                        answer) plus TRANSLATION_VERSION and the model id; a different hash means
                        the source, the checks or the model changed and the stored text is stale
    model_id, created_at (ISO 8601 UTC), translation_status ("machine")

A rejected translation is remembered too (negative cache), so a pair that fails the checks
costs at most one Bedrock round per REJECTION_TTL_S:
    pk, source_hash, status ("rejected"), expires_at (epoch seconds; the table's TTL attribute,
    and checked in code because DynamoDB deletes expired items lazily)

Logs one JSON line per translation on the `edurism.translate` logger: ids, language, outcome,
attempts, latency, tokens and, on rejection, fixed problem codes (app.text_checks.Problem).
Never the learner's input or any text.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sys
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.content_store import TextItem
from app.languages import base_language, is_supported, language_name
from app.text_checks import (
    Problem,
    decimal_separator,
    normalize_digits,
    prompt_notes,
    translation_issues,
)
from app.translator import (
    TranslatedTerm,
    Translation,
    TranslationError,
    TranslationRejected,
    TranslationThrottled,
    TranslationUnavailable,
    UnsupportedLanguage,
)
from pipeline.bedrock import (
    BedrockConfigError,
    BedrockError,
    StructuredOutputError,
    converse_structured,
)
from pipeline.common import load_prompt, render, source_hash
from pipeline.schemas import (
    TRANSLATE_TOOL_DESCRIPTION,
    TRANSLATE_TOOL_NAME,
    TRANSLATE_TOOL_SCHEMA,
)

log = logging.getLogger("edurism.translate")

SOURCE_LANG = "en"
# Part of the live cache's source hash: bump it when the prompt or the checks change in a way
# that should retranslate everything (it invalidates every cached live translation).
TRANSLATION_VERSION = "2"
MAX_TOKENS = 1500  # v2 items are up to ~530 characters, with LaTeX tables
MAX_TOKENS_RETRY = 3000  # the retry after a reply cut off at MAX_TOKENS
# The whole request must finish within DEADLINE_S (the frontend gives up after 25 s; API
# Gateway after 30 s). A model call can take up to CALL_BUDGET_S (connect + read timeout), so
# the retry is only made while elapsed + CALL_BUDGET_S <= DEADLINE_S.
DEADLINE_S = 25.0
BEDROCK_CONNECT_TIMEOUT_S = 2
BEDROCK_READ_TIMEOUT_S = 12
CALL_BUDGET_S = float(BEDROCK_CONNECT_TIMEOUT_S + BEDROCK_READ_TIMEOUT_S)
# The consistent read after a lost put race is skipped when less than this is left.
CACHE_READ_BUDGET_S = 3.0
# How long a rejected (item, language) pair is answered from the negative cache.
REJECTION_TTL_S = 6 * 3600
MAX_TEXT_LEN = 2000
MAX_TERM_LEN = 60
THROTTLE_CODES = frozenset(
    {"ThrottlingException", "TooManyRequestsException", "ServiceQuotaExceededException"}
)
_CONDITION_FAILED = "ConditionalCheckFailedException"


def _configure_log() -> None:
    """One JSON object per line on stdout (CloudWatch on Lambda), like the request log."""
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False


@dataclass
class _Run:
    """What one translate() call did, for its log line."""

    item_id: str
    lang: str
    started: float
    attempts: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def add_usage(self, usage: Any) -> None:
        if usage is not None:
            self.input_tokens += usage.input_tokens
            self.output_tokens += usage.output_tokens


@dataclass(frozen=True)
class _Source:
    text: str
    terms: dict[str, str]  # key-term id -> English word, in the item's order
    answer: str | None
    hash: str


class CachedBedrockTranslator:
    """`Translator` backed by a DynamoDB cache and Amazon Bedrock (see the module docstring).

    Clients are created lazily (on the first cache lookup / model call) and reused; tests pass
    stubs. `clock` (monotonic, for the deadline) and `wall_clock` (epoch seconds, for the
    negative cache's expiry) are injectable for tests.
    """

    def __init__(
        self,
        *,
        table: str,
        model_id: str,
        region: str,
        bedrock_client: Any = None,
        dynamodb_client: Any = None,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
        deadline_s: float = DEADLINE_S,
    ) -> None:
        self.table = table
        self.model_id = model_id
        self.region = region
        self._bedrock_client = bedrock_client
        self._dynamodb_client = dynamodb_client
        self._clock = clock
        self._wall_clock = wall_clock
        self._deadline_s = deadline_s
        self._lock = threading.Lock()
        _configure_log()

    # ------------------------------------------------------------------------ public

    def translate(self, item: TextItem, lang: str) -> Translation:
        run = _Run(item_id=item.id, lang=lang, started=self._clock())
        try:
            result = self._translate(item, lang, run)
        except TranslationError as exc:
            self._log(run, outcome=_outcome(exc), cached=False)
            raise
        self._log(run, outcome="hit" if result.cached else "translated", cached=result.cached)
        return result

    # ------------------------------------------------------------------------ flow

    def _translate(self, item: TextItem, lang: str, run: _Run) -> Translation:
        if not is_supported(lang):
            raise UnsupportedLanguage(f"Language {lang!r} is not supported.")
        source = _source(item, self.model_id)
        # Keyed by, and translated into, the base language: regional tags (uk-UA, uk-ZZ, ...)
        # share one entry, so the cache bounds Bedrock calls at (#ids x #languages) whatever tags
        # clients send. Only the base language reaches the prompt: a crafted tag can't steer the
        # model ("uk-pirate") and then poison the entry every other learner of `uk` is served.
        base = base_language(lang)
        pk = f"{item.id}#{base}"

        stored = self._cache_get(pk, source.hash, consistent=False)
        if stored is not None:
            return _with_lang(stored, lang, cached=True)

        try:
            text, terms = self._from_model(source, base, run)
        except TranslationRejected:
            self._remember_rejection(pk, source.hash)
            raise
        fresh = Translation(
            lang=lang,
            text=text,
            key_terms=tuple(TranslatedTerm(tid, terms[tid]) for tid in source.terms),
            translation_status="machine",
            cached=False,
        )
        winner = self._cache_put(pk, base, source.hash, fresh, run)
        return _with_lang(winner, lang, cached=True) if winner is not None else fresh

    def _remaining(self, run: _Run) -> float:
        return self._deadline_s - (self._clock() - run.started)

    def _from_model(self, source: _Source, lang: str, run: _Run) -> tuple[str, dict[str, str]]:
        """Up to two model calls; the second one carries the first one's rejection reasons.

        `lang` is the base language. The retry is skipped when it might not finish before the
        deadline; a reply cut off at MAX_TOKENS is retried with MAX_TOKENS_RETRY.
        """
        feedback: list[Problem] = []
        codes: set[str] = set()
        max_tokens = MAX_TOKENS
        for attempt in (1, 2):
            if attempt == 2 and self._remaining(run) < CALL_BUDGET_S:
                run.extra["retry_skipped"] = "deadline"
                break
            run.attempts = attempt
            try:
                data, usage = converse_structured(
                    _user_prompt(source, lang, [p.message for p in feedback]),
                    TRANSLATE_TOOL_SCHEMA,
                    tool_name=TRANSLATE_TOOL_NAME,
                    tool_description=TRANSLATE_TOOL_DESCRIPTION,
                    system=_system_prompt(),
                    client=self._bedrock(),
                    model_id=self.model_id,
                    max_tokens=max_tokens,
                    temperature=0.0,
                    max_attempts=1,
                )
            except StructuredOutputError as exc:
                run.add_usage(exc.usage)
                if exc.stop_reason == "max_tokens":
                    max_tokens = MAX_TOKENS_RETRY
                    feedback = [Problem("max_tokens", "your reply was cut off; keep it short")]
                else:
                    feedback = [
                        Problem(
                            "no_tool_call",
                            f"you did not call the {TRANSLATE_TOOL_NAME} tool correctly",
                        )
                    ]
                codes.update(p.code for p in feedback)
                continue
            except BedrockConfigError as exc:
                raise TranslationUnavailable("Translation is not configured.") from exc
            except BedrockError as exc:
                run.extra["error_code"] = exc.code
                if exc.code in THROTTLE_CODES:
                    raise TranslationThrottled("Translation is busy, try again later.") from exc
                raise TranslationUnavailable("Translation is unavailable.") from exc
            except BotoCoreError as exc:  # credentials, endpoint resolution, other transport
                run.extra["error_code"] = type(exc).__name__
                raise TranslationUnavailable("Translation is unavailable.") from exc
            run.add_usage(usage)

            parsed, problems = _parse(data, lang)
            if parsed is not None:
                text, term_ids, terms = parsed
                text = normalize_digits(text)
                problems = translation_issues(
                    source.text,
                    source.terms,
                    lang,
                    text,
                    term_ids,
                    terms,
                    source_lang=SOURCE_LANG,
                    answer=source.answer,
                )
                if not problems:
                    return text, terms
            feedback = problems
            codes.update(p.code for p in problems)
        # Counts and fixed codes only: the messages can quote the text.
        run.extra["problems"] = len(feedback)
        run.extra["problem_codes"] = sorted(codes)
        raise TranslationRejected("The translation did not pass the checks.")

    # ------------------------------------------------------------------------ DynamoDB

    def _cache_get(self, pk: str, wanted_hash: str, *, consistent: bool) -> Translation | None:
        try:
            resp = self._dynamodb().get_item(
                TableName=self.table,
                Key={"pk": {"S": pk}},
                ConsistentRead=consistent,
            )
        except (BotoCoreError, ClientError) as exc:
            log.warning(json.dumps({"event": "translate_cache_get_failed", "error": _code(exc)}))
            return None
        return _from_item(resp.get("Item"), wanted_hash, now=self._wall_clock())

    def _cache_put(
        self, pk: str, lang: str, h: str, tr: Translation, run: _Run
    ) -> Translation | None:
        """Store `tr`. Returns the stored translation if another request stored one first."""
        try:
            self._dynamodb().put_item(
                TableName=self.table,
                Item=_to_item(pk, lang, h, tr, self.model_id),
                **_put_condition(h),
            )
            return None
        except ClientError as exc:
            if _code(exc) == _CONDITION_FAILED:
                # A concurrent request stored this translation first: serve that one, so every
                # learner sees the same text (unless the deadline is too close for the read).
                run.extra["race"] = True
                if self._remaining(run) < CACHE_READ_BUDGET_S:
                    run.extra["race_read_skipped"] = True
                    return None
                try:
                    return self._cache_get(pk, h, consistent=True)
                except TranslationRejected:
                    return None
            log.warning(json.dumps({"event": "translate_cache_put_failed", "error": _code(exc)}))
        except BotoCoreError as exc:
            log.warning(json.dumps({"event": "translate_cache_put_failed", "error": _code(exc)}))
        return None

    def _remember_rejection(self, pk: str, h: str) -> None:
        """Negative cache: the same (item, language, source) is not sent to Bedrock again
        until the entry expires. Never overwrites a good translation of the same source."""
        expires = int(self._wall_clock()) + REJECTION_TTL_S
        try:
            self._dynamodb().put_item(
                TableName=self.table,
                Item={
                    "pk": {"S": pk},
                    "source_hash": {"S": h},
                    "status": {"S": "rejected"},
                    "expires_at": {"N": str(expires)},
                },
                **_put_condition(h),
            )
        except ClientError as exc:
            if _code(exc) != _CONDITION_FAILED:
                log.warning(
                    json.dumps({"event": "translate_reject_put_failed", "error": _code(exc)})
                )
        except BotoCoreError as exc:
            log.warning(json.dumps({"event": "translate_reject_put_failed", "error": _code(exc)}))

    # ------------------------------------------------------------------------ clients

    def _bedrock(self) -> Any:
        if self._bedrock_client is None:
            with self._lock:
                if self._bedrock_client is None:
                    self._bedrock_client = _make_client(
                        "bedrock-runtime",
                        self.region,
                        connect_timeout=BEDROCK_CONNECT_TIMEOUT_S,
                        read_timeout=BEDROCK_READ_TIMEOUT_S,
                        max_attempts=1,  # one model call per attempt; our retry is the 2nd attempt
                    )
        return self._bedrock_client

    def _dynamodb(self) -> Any:
        if self._dynamodb_client is None:
            with self._lock:
                if self._dynamodb_client is None:
                    self._dynamodb_client = _make_client(
                        "dynamodb", self.region, connect_timeout=1, read_timeout=2, max_attempts=2
                    )
        return self._dynamodb_client

    # ------------------------------------------------------------------------ logging

    def _log(self, run: _Run, *, outcome: str, cached: bool) -> None:
        fields = {
            "event": "translate",
            "item": run.item_id,
            "lang": run.lang,
            "cached": cached,
            "outcome": outcome,
            "attempts": run.attempts,
            "latency_ms": round((self._clock() - run.started) * 1000, 1),
            "input_tokens": run.input_tokens,
            "output_tokens": run.output_tokens,
            "model_id": self.model_id,
            **run.extra,
        }
        log.info(json.dumps(fields))


# ---------------------------------------------------------------------------- helpers


def _make_client(
    service: str, region: str, *, connect_timeout: int, read_timeout: int, max_attempts: int
) -> Any:
    import boto3  # lazy: cold-start cost only on the paths that talk to AWS
    from botocore.config import Config

    config = Config(
        connect_timeout=connect_timeout,
        read_timeout=read_timeout,
        retries={"total_max_attempts": max_attempts, "mode": "standard"},
    )
    # A fresh session per client: boto3's default session is not thread-safe.
    return boto3.session.Session().client(service, region_name=region, config=config)


def _outcome(exc: TranslationError) -> str:
    return {
        UnsupportedLanguage: "unsupported",
        TranslationRejected: "rejected",
        TranslationThrottled: "throttled",
    }.get(type(exc), "unavailable")


def _code(exc: Exception) -> str:
    if isinstance(exc, ClientError):
        return str(exc.response.get("Error", {}).get("Code", "ClientError"))
    return type(exc).__name__


def live_source_hash(text: str, terms: dict[str, str], answer: str, model_id: str) -> str:
    """The live cache's source hash: the pipeline's source hash plus TRANSLATION_VERSION and the
    model id, so a new version or model makes every stored translation a miss."""
    blob = json.dumps(
        {
            "source": source_hash(text, terms, answer),
            "version": TRANSLATION_VERSION,
            "model": model_id,
        },
        sort_keys=True,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _put_condition(h: str) -> dict[str, Any]:
    """Write unless a good translation of this same source is already stored (a stale one, a
    rejection marker or no item at all may be replaced)."""
    return {
        "ConditionExpression": "attribute_not_exists(pk) OR source_hash <> :h "
        "OR attribute_exists(#st)",
        "ExpressionAttributeNames": {"#st": "status"},
        "ExpressionAttributeValues": {":h": {"S": h}},
    }


def _source(item: TextItem, model_id: str) -> _Source:
    text = item.text.get(SOURCE_LANG)
    if not text:
        raise TranslationUnavailable("This item has no English source text.")
    terms: dict[str, str] = {}
    for term in item.key_terms:
        word = term.text.get(SOURCE_LANG)
        if not word:
            raise TranslationUnavailable("A key term has no English source word.")
        terms[term.id] = word
    return _Source(
        text, terms, item.answer, live_source_hash(text, terms, item.answer or "", model_id)
    )


_PROMPTS: dict[str, str] = {}


def _prompt_file(name: str) -> str:
    if name not in _PROMPTS:
        _PROMPTS[name] = load_prompt(name)
    return _PROMPTS[name]


def _system_prompt() -> str:
    return _prompt_file("translate_system.txt")


def _user_prompt(source: _Source, lang: str, feedback: list[str]) -> str:
    """translate_user.txt for one target, plus the target's number rule (and any feedback)."""
    sep = decimal_separator(lang)
    sep_name = "a comma" if sep == "," else "a dot"
    extra = (
        f"\nNumbers in {language_name(lang)}: outside $...$ use {sep_name} ({sep}) as the decimal "
        "separator, and write every number with the digits 0-9.\n"
    ) + prompt_notes(source.text)
    if feedback:
        extra += (
            "\nYour previous translation was rejected; fix these problems:\n"
            + "\n".join(f"- {lang}: {reason}" for reason in feedback[:5])
            + "\n"
        )
    return render(
        _prompt_file("translate_user.txt"),
        source_name=language_name(SOURCE_LANG),
        source_lang=SOURCE_LANG,
        targets=f"{language_name(lang)} ({lang})",
        text=source.text,
        key_terms="\n".join(f"- {k}: {v}" for k, v in source.terms.items()) or "(none)",
        required_terms="(none)",
        feedback=extra,
        tool_name=TRANSLATE_TOOL_NAME,
    )


def _parse(
    data: Mapping[str, Any], lang: str
) -> tuple[tuple[str, list[str], dict[str, str]] | None, list[Problem]]:
    """Hand-check the tool input (it is not guaranteed to match the schema). `lang` is a base
    language.

    Returns ((text, term ids as returned, id -> word), []) or (None, problems).
    """
    entries = data.get("translations")
    if not isinstance(entries, list):
        return None, [Problem("malformed", "the tool input has no 'translations' list")]
    wanted = base_language(lang)  # the prompt asks for the base language only
    candidates = [e for e in entries if isinstance(e, dict) and isinstance(e.get("lang"), str)]
    entry = next((e for e in candidates if e["lang"].lower() == wanted), None)
    if entry is None:  # the model may still answer with a regional tag (pt-BR for pt)
        entry = next((e for e in candidates if base_language(e["lang"]) == wanted), None)
    if entry is None:
        return None, [Problem("malformed", f"no translation with lang {lang!r} was returned")]

    text = entry.get("text")
    if not isinstance(text, str) or not text.strip():
        return None, [Problem("malformed", "'text' must be a non-empty string")]
    text = text.strip()
    if len(text) > MAX_TEXT_LEN:
        return None, [Problem("malformed", f"'text' is longer than {MAX_TEXT_LEN} characters")]

    raw_terms = entry.get("key_terms")
    if not isinstance(raw_terms, list):
        return None, [Problem("malformed", "'key_terms' must be a list of {id, text}")]
    term_ids: list[str] = []
    terms: dict[str, str] = {}
    for raw in raw_terms:
        if not (
            isinstance(raw, dict)
            and isinstance(raw.get("id"), str)
            and isinstance(raw.get("text"), str)
            and 1 <= len(raw["text"].strip()) <= MAX_TERM_LEN
        ):
            return None, [
                Problem(
                    "malformed",
                    f"each key term must be {{id, text}} with 1-{MAX_TERM_LEN} characters",
                )
            ]
        term_ids.append(raw["id"])
        terms.setdefault(raw["id"], raw["text"].strip())
    return (text, term_ids, terms), []


def _with_lang(tr: Translation, lang: str, *, cached: bool) -> Translation:
    """The response echoes the language exactly as requested (the frontend checks it)."""
    return Translation(
        lang=lang,
        text=tr.text,
        key_terms=tr.key_terms,
        translation_status=tr.translation_status,
        cached=cached,
    )


def _to_item(pk: str, lang: str, h: str, tr: Translation, model_id: str) -> dict[str, Any]:
    return {
        "pk": {"S": pk},
        "lang": {"S": lang.lower()},
        "text": {"S": tr.text},
        "key_terms": {
            "L": [{"M": {"id": {"S": t.id}, "text": {"S": t.text}}} for t in tr.key_terms]
        },
        "source_hash": {"S": h},
        "model_id": {"S": model_id},
        "created_at": {"S": datetime.now(UTC).isoformat(timespec="seconds")},
        "translation_status": {"S": "machine"},
    }


def _from_item(
    item: Mapping[str, Any] | None, wanted_hash: str, *, now: float
) -> Translation | None:
    """A stored translation if it is present, well-formed and made from the current source.

    Raises TranslationRejected for an unexpired rejection of the current source."""
    if not item:
        return None
    try:
        if item["source_hash"]["S"] != wanted_hash:
            return None  # the source changed since: stale, translate again
        if "status" in item:
            if item["status"]["S"] == "rejected" and float(item["expires_at"]["N"]) > now:
                raise TranslationRejected("The translation did not pass the checks.")
            return None  # an expired rejection (TTL deletes it lazily): try again
        terms = tuple(
            TranslatedTerm(t["M"]["id"]["S"], t["M"]["text"]["S"]) for t in item["key_terms"]["L"]
        )
        return Translation(
            lang=item["lang"]["S"],
            text=item["text"]["S"],
            key_terms=terms,
            translation_status="machine",
            cached=True,
        )
    except (KeyError, TypeError, ValueError):
        log.warning(json.dumps({"event": "translate_cache_item_malformed"}))
        return None


class MemoryCachedBedrockTranslator(CachedBedrockTranslator):
    """Local development: the same Bedrock translation and checks, cached in process memory
    instead of DynamoDB (used when BEDROCK_MODEL_ID is set but TRANSLATIONS_TABLE is not)."""

    def __init__(self, *, model_id: str, region: str, **kwargs: Any) -> None:
        super().__init__(table="", model_id=model_id, region=region, **kwargs)
        self._memory: dict[str, tuple[str, Translation | None]] = {}

    def _cache_get(self, pk: str, wanted_hash: str, *, consistent: bool) -> Translation | None:
        hit = self._memory.get(pk)
        if hit is None or hit[0] != wanted_hash:
            return None
        if hit[1] is None:
            raise TranslationRejected("This text could not be translated just now.")
        return hit[1]

    def _cache_put(
        self, pk: str, lang: str, h: str, tr: Translation, run: _Run
    ) -> Translation | None:
        with self._lock:
            existing = self._memory.get(pk)
            if existing and existing[0] == h and existing[1] is not None:
                return existing[1]
            self._memory[pk] = (h, tr)
        return None

    def _remember_rejection(self, pk: str, h: str) -> None:
        with self._lock:
            if pk not in self._memory:
                self._memory[pk] = (h, None)
