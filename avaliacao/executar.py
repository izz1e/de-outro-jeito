"""Evaluate the app with synthetic learning materials."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import pymupdf
from openai import OpenAI
from pydantic import ValidationError

import app
from interface.visual import show_material
from src import cache, cliente as generation
from src.documentos import StudyError, load_pdf, load_photos, render_material, select_pages
from src.esquemas import PRESETS, VisualSummary, Flashcards, Review
from src.exemplo import example_pdf, example_response


def create_pdf(path, pages):
    with pymupdf.open() as pdf:
        for title, text in pages:
            page = pdf.new_page(width=520, height=380)
            page.insert_text((36, 58), title, fontsize=23, fontname="hebo")
            page.insert_textbox((36, 88, 484, 340), text, fontsize=16)
        pdf.save(path)
    return path


def create_materials(folder):
    cycle = create_pdf(folder / "cycle.pdf", [
        ("Ciclo da água", "A água circula continuamente entre a superfície e a atmosfera."),
        ("Evaporação e condensação", "O calor faz a água da superfície evaporar. Quando o vapor esfria, ele se condensa em gotículas nas nuvens."),
        ("Transporte", "O vento desloca as nuvens de uma região para outra."),
        ("Precipitação e acúmulo", "As gotículas caem como chuva. A água se acumula em lagos e oceanos e volta a evaporar, reiniciando o ciclo."),
        ("Infiltração", "Parte da água penetra no solo."),
    ])
    flow = create_pdf(folder / "procedure.pdf", [(
        "Triagem de livros doados",
        "Primeiro, confira a capa e as páginas. Se o livro estiver seco e inteiro, registre-o no catálogo. Se estiver molhado, encaminhe-o para recuperação. Organize os exemplares catalogados por assunto. O processo termina quando os exemplares foram encaminhados ou organizados.",
    )])
    map_file = create_pdf(folder / "rock-types.pdf", [(
        "Os três tipos de rocha",
        "Rochas ígneas resultam da solidificação do magma ou da lava, como o granito. Sedimentares podem resultar do acúmulo e da compactação de sedimentos, como o arenito. Metamórficas se originam da transformação de rochas por pressão e temperatura, como o mármore.",
    )])
    mitral = folder / "mitral.pdf"
    mitral.write_bytes(example_pdf())
    photos = [str(folder / "evaporation.jpg"), str(folder / "rain.png")]
    with pymupdf.open(cycle) as pdf:
        for index, photo in zip((1, 3), photos):
            pdf[index].get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(photo)
    corrupt = folder / "corrupt.pdf"
    corrupt.write_text("Invalid input for testing error handling.", encoding="utf-8")
    return cycle, flow, map_file, mitral, photos, corrupt


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run_evaluation(folder, online):
    cycle, flow, map_file, mitral, photos, corrupt = create_materials(folder)
    book = load_pdf(str(cycle))
    photo_document = load_photos(photos)
    results = []
    usage = []

    def record_usage(model, preset, seconds, status, tokens, rates):
        input_tokens, output_tokens = tokens or (0, 0)
        cost = (input_tokens * float(rates[0]) + output_tokens * float(rates[1])) / 1_000_000 if tokens and all(rates) else None
        usage.append(dict(model=model, preset=preset, seconds=round(seconds, 3), status=status, input_tokens=input_tokens, output_tokens=output_tokens, usd=cost))

    def case(code, name, criterion, run, requires_api=False):
        record = dict(id=code, case=name, criterion=criterion, api=requires_api)
        before = len(usage)
        if requires_api and not online:
            record.update(status="skipped", detail="Run with --online.")
        else:
            start = perf_counter()
            try:
                detail = run()
                record.update(status="passed", detail=detail)
            except (AssertionError, StudyError, ValidationError) as error:
                record.update(status="failed", detail=str(error))
            record["elapsed_seconds"] = round(perf_counter() - start, 3)
        record["usage"] = usage[before:]
        results.append(record)
        print(f"{code} {record['status']} - {name}", flush=True)

    def nonconsecutive_pages():
        numbers = select_pages(book, "4, 2")
        require([n for n, _, _ in render_material(book, numbers)] == [2, 4], "Rendered pages outside the selection.")
        return "Rendered only pages 2 and 4."

    def selection_limit():
        _, html, *_ = app.update_pages(book, "1–4")
        require("Selecione até 3 páginas por vez" in html, "Missing selection limit message.")
        return "Rejected four pages and displayed the limit."

    def invalid_pdf():
        doc, _, html, *_ = app.open_material(str(corrupt))
        require(doc is None and "Não consegui ler" in html, "Invalid file was not handled.")
        return "The interface explained how to recover."

    def photo_reading():
        html = show_material(photo_document, select_pages(photo_document, ""))
        require('id="photo-1"' in html and 'id="photo-2"' in html, "The preview did not identify both photos.")
        return "Decoded and numbered both the JPG and PNG images."

    def example():
        doc = load_pdf(None)
        for preset in PRESETS:
            require(generation.generate(doc, (1,), "", preset).status == "ok", f"The {preset} mode did not open.")
        return "All four activities are available in the offline demo."

    def invalid_cycle():
        data = example_response("visual").content.model_dump()
        data["kind"] = "cycle"
        try:
            VisualSummary.model_validate(data)
        except ValidationError:
            return "The validator rejected a diagram without a return arrow."
        raise AssertionError("Accepted an open cycle.")

    def invalid_source():
        r = example_response("flashcards")
        r.content.cards[0].page = 9
        try:
            generation.validate_response(r, (1,))
        except StudyError:
            return "Rejected the card citing a page outside the selection."
        raise AssertionError("Accepted a source outside the selection.")

    def diagram(path, pages, concept, kind):
        response = generation.generate(load_pdf(str(path)), pages, concept, "visual")
        require(response.content.kind == kind, f"Observed type: {response.content.kind}.")
        return f"{len(response.content.nodes)} nodes, sources {', '.join(map(str, response.pages))}."

    cycle_args = (cycle, (2, 4), "Ciclo da água", "cycle")

    def flashcards():
        r = generation.generate(book, (2, 4), "Mudanças da água", "flashcards")
        require(isinstance(r.content, Flashcards) and len(r.content.cards) >= 3, "Expected at least three flashcards.")
        require(all(c.page in (2, 4) for c in r.content.cards), "A source is outside the selection.")
        return f"{len(r.content.cards)} cards citing pages 2 or 4."

    def review():
        r = generation.generate(photo_document, (1, 2), "Mudanças da água", "review")
        require(isinstance(r.content, Review) and len(r.content.questions) == 3, "The review does not have three questions.")
        require(all(p.page in (1, 2) for p in r.content.questions), "A source does not match the uploaded photos.")
        return "Three questions cite the uploaded photos."

    comparison = {}

    def analogy():
        doc = load_pdf(str(mitral))
        current = generation.generate(doc, (1,), "Válvula mitral", "analogy")
        require(current.content.plain_explanation.strip(), "The explanation is empty.")
        comparison["v3_reviewed"] = current.content.model_dump()
        return "Plain explanation with an approved comparison." if current.content.comparison else "Plain explanation with no approved comparison."

    def cache_reuse():
        doc = load_pdf(str(cycle))
        with patch.object(generation, "OpenAI", side_effect=AssertionError("A cache hit attempted an external call.")):
            activity = generation.generate(doc, (2, 4), "Ciclo da água", "visual")
        require(activity.from_cache, "The result did not come from the cache.")
        return "Retrieved the validated cycle with zero tokens."

    with patch.object(cache, "CACHE_FILE", folder / "cache.sqlite3"), patch.object(generation, "record_usage", side_effect=record_usage):
        case("01", "Nonconsecutive pages", "Render only pages 2 and 4.", nonconsecutive_pages)
        case("02", "Selection limit", "Reject a four-page range.", selection_limit)
        case("03", "Corrupt PDF", "Show a clear error message.", invalid_pdf)
        case("04", "Two photos", "Decode JPG and PNG and number both photos.", photo_reading)
        case("05", "Offline demo", "Open all four modes without an API call.", example)
        case("06", "Open cycle", "Reject a diagram without a return arrow.", invalid_cycle)
        case("07", "Invalid source", "Reject a card citing a page outside the selection.", invalid_source)
        case("08", "Procedure", "Choose a flowchart.", lambda: diagram(flow, (1,), "Triagem de livros", "flowchart"), True)
        case("09", "Rock categories", "Choose a mind map.", lambda: diagram(map_file, (1,), "Tipos de rocha", "mind_map"), True)
        case("10", "Water cycle", "Choose a cycle and validate the return arrow.", lambda: diagram(*cycle_args), True)
        case("11", "PDF flashcards", "Generate at least three cards citing page 2 or 4.", flashcards, True)
        case("12", "Review from photos", "Generate three questions citing photo 1 or 2.", review, True)
        case("13", "Mitral valve analogy", "Explain the concept in plain language and show the comparison if approved.", analogy, True)
        case("14", "Cache reuse", "Repeat case 10 without an external call.", cache_reuse, True)

        if online:
            provider, model, key, rates = generation.configuration()
            doc = load_pdf(str(mitral))
            source = [(f"PDF page {n}\nText extracted from this page:\n{text}", uri) for n, uri, text in render_material(doc, (1,))]
            prompts = generation.ROOT / "prompts"
            instructions = (prompts / "base_v3.md").read_text(encoding="utf-8") + "\n\n" + (prompts / "analogia_v2.md").read_text(encoding="utf-8")
            start = perf_counter()
            url = generation.GEMINI_URL if provider == "GEMINI" else None
            with OpenAI(api_key=key, base_url=url, timeout=45, max_retries=1) as api:
                baseline, tokens = generation._request(api, provider, model, instructions, "Requested concept: Válvula mitral", source, PRESETS["analogy"])
            record_usage(model, "analogy_v2", perf_counter() - start, "ok", tokens, rates)
            comparison["v2_unreviewed"] = generation.validate_response(baseline, (1,)).content.model_dump()
            comparison["v2_usage"] = usage[-1]

    return {"cases": results, "analogy_comparison": comparison, "usage": usage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="Also run the cases that require a configured API provider.")
    parser.add_argument("--output", "--saida", type=Path, help="Write the evaluation results as JSON.")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="de-outro-jeito-evaluation-") as tmp, patch.dict(os.environ, {"GRADIO_ANALYTICS_ENABLED": "False"}):
        summary = run_evaluation(Path(tmp), args.online)
    if args.output:
        args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    passed = sum(case["status"] == "passed" for case in summary["cases"])
    failed = sum(case["status"] == "failed" for case in summary["cases"])
    print(f"{passed} passed, {failed} failed, {len(summary['cases']) - passed - failed} skipped.")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
