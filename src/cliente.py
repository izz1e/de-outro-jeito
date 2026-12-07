"""Generate one structured activity per request and record its usage."""

import csv
import re
from datetime import datetime, timezone
from os import getenv
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Sequence
from unicodedata import combining, normalize

from dotenv import dotenv_values
from openai import APIConnectionError, APIError, AuthenticationError, LengthFinishReasonError, OpenAI, OpenAIError, PermissionDeniedError, RateLimitError
from pydantic import ValidationError

from src import cache
from src.documentos import Document, StudyError, render_material
from src.esquemas import PRESETS, Analogy, Comparison, Flashcards, AnalogyReview, AnalogyDraft, Response, Review
from src.exemplo import example_response

ROOT = Path(__file__).resolve().parent.parent
OPENAI_MODEL = "gpt-5.4-mini"
GEMINI_MODEL = "gemini-3.1-flash-lite"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
ANALOGY_DRAFT = Response[AnalogyDraft]
_log_lock = Lock()


def configuration():
    local = dotenv_values(ROOT / ".env")

    def value(name):
        return (getenv(name) or local.get(name) or "").strip()

    key = value("OPENAI_API_KEY")
    if key:
        provider, model = "OPENAI", value("OPENAI_MODEL") or OPENAI_MODEL
    else:
        key = value("GEMINI_API_KEY")
        if not key and ROOT.parent.name == "tasks" and ROOT.parent.parent.name == "_llm_multimodal_apps_development":
            course = dotenv_values(ROOT.parent / ".env")
            key = (course.get("GEMINI_API_KEY") or "").strip()
        provider, model = "GEMINI", value("GEMINI_MODEL") or GEMINI_MODEL
    if not key:
        raise StudyError("Para gerar atividades com seu material, configure GEMINI_API_KEY ou OPENAI_API_KEY no arquivo .env. O exemplo funciona sem chave.")

    rates = (value(f"{provider}_INPUT_USD_PER_MILLION"), value(f"{provider}_OUTPUT_USD_PER_MILLION"))
    if not any(rates) and provider == "OPENAI" and model == OPENAI_MODEL:
        rates = ("0.75", "4.50")
    if not any(rates) and provider == "GEMINI" and model == GEMINI_MODEL:
        rates = ("0.25", "1.50")
    return provider, model, key, rates


def record_usage(model: str, preset: str, seconds: float, status: str, tokens, rates):
    input_tokens, output_tokens = tokens or (0, 0)
    cost = ""
    if all(rates) and tokens is not None:
        try:
            cost = f"{(input_tokens * float(rates[0]) + output_tokens * float(rates[1])) / 1_000_000:.8f}"
        except ValueError:
            pass  # Leave the cost blank when the rate is invalid.
    # Keep the existing CSV filename and column names for append compatibility.
    path = ROOT / "logs" / "uso.csv"
    with _log_lock:
        path.parent.mkdir(exist_ok=True)
        new_file = not path.exists()
        with path.open("a", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            if new_file:
                writer.writerow(["quando_utc", "modelo", "preset", "latencia_s", "status", "tokens_entrada", "tokens_saida", "custo_estimado_usd"])
            writer.writerow([datetime.now(timezone.utc).isoformat(), model, preset, round(seconds, 3), status, input_tokens, output_tokens, cost])


def normalize_term(text: str) -> str:
    unaccented = "".join(char for char in normalize("NFKD", text.casefold()) if not combining(char))
    return " ".join(word.removesuffix("s") for word in re.findall(r"\w+", unaccented))


def validate_response(response: Response, pages: Sequence[int]) -> Response:
    if response.status == "unreadable":
        raise StudyError("O material está ilegível. Tente uma foto mais nítida ou outras páginas do PDF.")
    if response.status == "outside_selection":
        raise StudyError("O conceito não apareceu no material selecionado. Tente outro trecho ou ajuste o conceito.")
    if response.content is None or not response.pages or not set(response.pages).issubset(pages):
        raise StudyError("A resposta ficou sem uma referência válida. Tente gerar novamente.")
    if response.source_warning and not set(response.source_warning.pages).issubset(pages):
        raise StudyError("Um aviso sobre a fonte veio sem uma referência válida. Tente gerar novamente.")
    content = response.content
    if isinstance(content, Review) and any(p.page not in response.pages for p in content.questions):
        raise StudyError("Uma pergunta veio sem uma referência válida. Tente gerar a revisão novamente.")
    if isinstance(content, Flashcards):
        if any(card.page not in response.pages for card in content.cards):
            raise StudyError("Um cartão veio sem uma referência válida. Tente gerar os flashcards novamente.")
        if response.source_warning:
            terms = {normalize_term(term) for term in response.source_warning.terms} - {""}
            cards = []
            for card in content.cards:
                text = normalize_term(card.front + " " + card.back)
                if not any(f" {term} " in f" {text} " for term in terms):
                    cards.append(card)
            if not cards:
                raise StudyError("O material traz informações conflitantes sobre os conceitos dos cartões. Escolha um trecho com descrições consistentes.")
            response = response.model_copy(update={"content": Flashcards(cards=cards)})
    return response


def _read_cache(cache_id: str, preset: str, pages: Sequence[int]) -> Response | None:
    content = cache.read(cache_id)
    if content is None:
        return None
    try:
        return validate_response(PRESETS[preset].model_validate_json(content), pages)
    except (ValidationError, StudyError):
        return None


def _chat_tokens(usage):
    if usage:
        return usage.prompt_tokens, max(usage.completion_tokens, usage.total_tokens - usage.prompt_tokens)
    return None


def _request(client, provider, model, instructions, request, material, diagram):
    reviewing_analogy = diagram is AnalogyReview
    if provider == "GEMINI":
        parts = [{"type": "text", "text": request}]
        for context, image in material:
            parts.append({"type": "text", "text": context})
            parts.append({"type": "image_url", "image_url": {"url": image}})
        result = client.chat.completions.parse(
            model=model, reasoning_effort="low" if diagram in (AnalogyReview, ANALOGY_DRAFT) or model != GEMINI_MODEL else "minimal",
            max_tokens=1500 if reviewing_analogy else 3500, response_format=diagram,
            messages=[{"role": "system", "content": instructions}, {"role": "user", "content": parts}],
        )
        response = result.choices[0].message.parsed if result.choices else None
        tokens = _chat_tokens(result.usage)
    else:
        parts = [{"type": "input_text", "text": request}]
        for context, image in material:
            parts.append({"type": "input_text", "text": context})
            parts.append({"type": "input_image", "image_url": image, "detail": "high"})
        result = client.responses.parse(
            model=model, instructions=instructions, input=[{"role": "user", "content": parts}],
            text_format=diagram, store=False, max_output_tokens=1000 if reviewing_analogy else 1800,
        )
        response = result.output_parsed
        tokens = (result.usage.input_tokens, result.usage.output_tokens) if result.usage else None
    if response is None:
        raise StudyError("O modelo não devolveu uma resposta utilizável. Tente outro trecho ou gere novamente.")
    return response, tokens


def _approved_comparison(analogy: AnalogyDraft, assessment: AnalogyReview) -> Comparison | None:
    index = assessment.selected
    if index is None or not 1 <= index <= len(analogy.comparisons):
        return None
    comparison = analogy.comparisons[index - 1]
    if (
        assessment.same_relationship
        and assessment.faithful_correspondences
        and len(assessment.scene_evidence) == len(comparison.correspondences)
        and all(selection.strip() and selection.strip() in comparison.scene for selection in assessment.scene_evidence)
    ):
        return comparison
    return None


def generate(document: Document, pages: Sequence[int], concept: str, preset: str, previous: str = "", *, new_analogy: bool = False) -> Response:
    if document.example:
        return example_response(preset, previous)
    provider, model, key, rates = configuration()
    prompts = ROOT / "prompts"
    instructions = (prompts / "base_v3.md").read_text(encoding="utf-8")
    prompt_file = {
        "visual": "visual_v4.md", "flashcards": "flashcards_v3.md",
        "review": "revisao_v2.md", "analogy": "analogia_v3.md",
    }[preset]
    instructions += "\n\n" + (prompts / prompt_file).read_text(encoding="utf-8")
    analogy_review = (prompts / "analogia_revisao_v1.md").read_text(encoding="utf-8") if preset == "analogy" else None
    generation_schema = ANALOGY_DRAFT if analogy_review else PRESETS[preset]
    concept = " ".join(concept.split())
    request = f"Requested concept: {concept}" if concept else "Explore the central concept in the selected material."
    if previous:
        request += f"\nUse a different comparison from this one: {previous}"
    material = []
    for page, image, text in render_material(document, pages):
        context = f"Photo {page}" if document.photos else f"PDF page {page}"
        if text:
            context += f"\nText extracted from this page:\n{text}"
        material.append((context, image))

    start = perf_counter()
    cache_id = None
    if not (new_analogy or previous):
        inputs = [provider, model, preset, instructions, PRESETS[preset].model_json_schema(), material]
        if analogy_review:
            inputs.extend([generation_schema.model_json_schema(), analogy_review, AnalogyReview.model_json_schema()])
        signature = cache.key(inputs)
        cache_id = cache.key([signature, concept])
        cached = _read_cache(cache_id, preset, pages)
        if cached is None and concept:
            automatic = _read_cache(cache.key([signature, ""]), preset, pages)
            if automatic and " ".join(automatic.topic.split()) == concept:
                cached = automatic
        if cached:
            cached._from_cache = True
            record_usage(model, preset, perf_counter() - start, "cache", (0, 0), rates)
            return cached

    tokens = None
    status = "error"
    try:
        url = GEMINI_URL if provider == "GEMINI" else None
        with OpenAI(api_key=key, base_url=url, timeout=45, max_retries=1) as client:
            response, tokens = _request(client, provider, model, instructions, request, material, generation_schema)
            response = validate_response(response, pages)
            reviewed = True
            if isinstance(response.content, AnalogyDraft):
                analogy = response.content
                comparison = None
                if analogy.comparisons:
                    proposal = f"{request}\nCandidates to review, numbered starting at 1:\n{analogy.model_dump_json()}"
                    try:
                        assessment, review_tokens = _request(client, provider, model, analogy_review, proposal, material, AnalogyReview)
                        comparison = _approved_comparison(analogy, assessment)
                    except (StudyError, OpenAIError, ValidationError) as error:
                        reviewed = False
                        review_tokens = _chat_tokens(error.completion.usage) if isinstance(error, LengthFinishReasonError) else None
                    if review_tokens:
                        input_tokens, output_tokens = tokens or (0, 0)
                        tokens = (input_tokens + review_tokens[0], output_tokens + review_tokens[1])
                final_analogy = Analogy(title=analogy.title, plain_explanation=analogy.plain_explanation, comparison=comparison)
                response = Response[Analogy](**response.model_dump(exclude={"content"}), content=final_analogy)
        if cache_id and reviewed:
            cache.write(cache_id, response.model_dump_json())
        status = "ok" if reviewed else "review_unavailable"
        return response
    except (AuthenticationError, PermissionDeniedError) as error:
        raise StudyError("A API recusou a chave ou o acesso ao modelo. Confira a configuração do provedor.") from error
    except RateLimitError as error:
        raise StudyError("A API atingiu o limite de uso. Confira a cota ou tente novamente em instantes.") from error
    except APIConnectionError as error:
        raise StudyError("Não consegui me conectar à API. Tente novamente em instantes.") from error
    except LengthFinishReasonError as error:
        tokens = _chat_tokens(error.completion.usage)
        raise StudyError("O modelo atingiu o limite de resposta. Tente selecionar menos páginas ou fotos, ou indique um conceito mais específico.") from error
    except APIError as error:
        raise StudyError("A API não conseguiu gerar a atividade. Tente novamente em instantes.") from error
    except ValidationError as error:
        raise StudyError("O modelo enviou uma resposta fora do formato esperado. Tente gerar novamente.") from error
    finally:
        record_usage(model, preset, perf_counter() - start, status, tokens, rates)
