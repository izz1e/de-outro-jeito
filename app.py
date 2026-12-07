"""The De Outro Jeito interface. Run `python app.py` from the project root."""

from functools import partial
from html import escape
from pathlib import Path

import gradio as gr

from interface.visual import NO_DOCUMENT, NO_RESULT, notice, show_material, show_result
from src.cliente import generate
from src.documentos import MAX_ITEMS, Document, StudyError, load_pdf, load_photos, select_pages
from src.esquemas import Analogy, Flashcards, Response, Review

STYLESHEET = Path(__file__).resolve().parent / "interface" / "estilo.css"
STUDY_EVENT = dict(concurrency_id="study", api_visibility="private", show_progress="minimal")
NO_PREVIEW = '<p class="empty-preview">As fotos ou páginas selecionadas aparecem aqui.</p>'


def open_material(path: str | None = None, *, photos: list[str] | None = None, example: bool = False):
    try:
        if not path and not photos and not example:
            return close_material()
        document = load_photos(photos) if photos else load_pdf(path)
        selection = select_pages(document, "1")
        preview = show_material(document, selection)
    except StudyError as error:
        return close_material(notice(str(error)))

    name = escape(document.name)
    unit = "foto" if document.photos else "página"
    count = f"{document.total} {unit}{'s' if document.total > 1 else ''}"
    kind = "Exemplo" if example else "Fotos" if document.photos else "PDF"
    status = f'<div class="material-status"><span>{kind}</span><strong>{name}</strong><small>{count}</small></div>'
    focus = gr.update(value="Válvula mitral" if example else "", visible=True, interactive=not example)
    activity = clear_result()
    if example:
        activity = present(generate(document, selection, "Válvula mitral", "visual"), document, "visual")
    return document, selection, preview, gr.update(value=status, visible=True), gr.update(visible=not document.photos and not example), "1", focus, *activity


def close_material(message: str = NO_PREVIEW):
    return None, None, message, gr.update(value="", visible=False), gr.update(visible=False), "1", gr.update(value="", visible=False), *clear_result(NO_DOCUMENT)


def clear_result(html: str = NO_RESULT):
    return html, None, 0, gr.update(visible=False), gr.update(visible=False), gr.update(interactive=False), gr.update(interactive=True)


def update_pages(document: Document, request: str):
    if document is None:
        return None, NO_PREVIEW, *clear_result(NO_DOCUMENT)
    try:
        selection = select_pages(document, request)
        return selection, show_material(document, selection), *clear_result()
    except StudyError as error:
        return None, notice(str(error)), *clear_result()


def study(document: Document, current: tuple[int, ...] | None, request: str, concept: str, response: Response | None, *, preset: str, retry: bool = False):
    preview = gr.skip()
    try:
        if document is None:
            raise StudyError("Abra fotos ou um PDF para começar.")
        pages = select_pages(document, request)
        if pages != current:
            preview = show_material(document, pages)
            current, response = pages, None
        previous = response.content if retry and response else None
        previous_comparison = previous.comparison.scene if isinstance(previous, Analogy) and previous.comparison else ""
        focus = concept.strip() or (response.topic if response else "")
        response = generate(document, pages, focus, preset, previous_comparison, new_analogy=retry)
    except StudyError as error:
        return current, preview, *clear_result(notice(str(error)))
    return current, preview, *present(response, document, preset)


def present(response: Response, document: Document, preset: str):
    content = response.content
    has_navigation = isinstance(content, Review) or (isinstance(content, Flashcards) and len(content.cards) > 1)
    label = "Tenta outra analogia" if not isinstance(content, Analogy) or content.comparison else "Tentar uma comparação"
    return (
        show_result(response, document), response, 0,
        gr.update(visible=preset == "analogy", value=label), gr.update(visible=has_navigation),
        gr.update(interactive=False), gr.update(interactive=has_navigation),
    )


def navigate(document: Document, response: Response, index: int, *, step: int):
    if not document or not response or not isinstance(response.content, (Review, Flashcards)):
        return gr.skip(), gr.skip(), gr.skip(), gr.skip()
    content = response.content
    last = len(content.cards if isinstance(content, Flashcards) else content.questions) - 1
    index = max(0, min(last, index + step))
    return show_result(response, document, index), index, gr.update(interactive=index > 0), gr.update(interactive=index < last)


with gr.Blocks(title="De Outro Jeito", analytics_enabled=False, fill_width=True) as site:
    document = gr.State()
    selection = gr.State()
    response = gr.State()
    index = gr.State(0)
    with gr.Row(elem_classes="top-bar"):
        gr.HTML('''
          <div class="brand-block">
            <span class="brand-icon" aria-hidden="true">↪</span>
            <span class="brand">De Outro Jeito</span>
          </div>
        ''', elem_classes="top-bar-brand")
        example = gr.Button("Ver exemplo", elem_classes="example-button", scale=0, min_width=130)
    with gr.Column(elem_classes="site-content"):
        gr.HTML('''
          <section class="intro">
            <h1>Estude do seu jeito<span>.</span></h1>
            <p>Abra fotos ou um PDF e escolha como explorar o material.</p>
          </section>
        ''')
        with gr.Row(elem_classes="workspace"):
            with gr.Column(scale=1, min_width=305, elem_classes=["panel", "reading"]):
                gr.HTML('<h2>Material de estudo</h2>')
                with gr.Row(elem_classes="source-options"):
                    with gr.Column(min_width=110, elem_classes=["source-option", "photo-option"]):
                        photos = gr.UploadButton("Abrir fotos", file_types=[".jpg", ".jpeg", ".png", ".webp"], file_count="multiple", elem_classes="source-button")
                        gr.HTML(f'<p>Até {MAX_ITEMS} imagens em JPG, PNG ou WebP</p>')
                    with gr.Column(min_width=110, elem_classes=["source-option", "pdf-option"]):
                        file = gr.UploadButton("Abrir PDF", file_types=[".pdf"], elem_classes="source-button")
                        gr.HTML('<p>Escolha as páginas de um livro ou apostila</p>')
                status = gr.HTML(visible=False)
                with gr.Column(visible=False, elem_classes="page-selector") as page_selector:
                    pages = gr.Textbox(label="Páginas para estudar", value="1", placeholder="Ex.: 12, 15–16", info=f"Até {MAX_ITEMS} páginas por vez. Use os números do visualizador.", max_lines=1, lines=1, max_length=60)
                    show_pages = gr.Button("Ver páginas", size="sm", elem_classes="pages-button")
                preview = gr.HTML(NO_PREVIEW, elem_classes="material-preview")
            with gr.Column(scale=1, min_width=305, elem_classes=["panel", "study"]):
                gr.HTML('<h2>Atividades</h2>')
                with gr.Column(elem_classes="presets"):
                    concept = gr.Textbox(label="Conceito (opcional)", placeholder="Ex.: válvula mitral", visible=False, max_lines=1, lines=1, max_length=180)
                    with gr.Row(elem_classes="preset-row"):
                        analogy = gr.Button("Analogia", interactive=False, elem_classes=["preset", "preset-analogy"])
                        diagram = gr.Button("Resumo visual", interactive=False, elem_classes=["preset", "preset-visual"])
                        review = gr.Button("Revisão", interactive=False, elem_classes=["preset", "preset-review"])
                        flashcards = gr.Button("Flashcards", interactive=False, elem_classes=["preset", "preset-flashcards"])
                result = gr.HTML(NO_DOCUMENT)
                retry = gr.Button("Tenta outra analogia", visible=False, elem_classes="study-action")
                with gr.Row(visible=False, elem_classes="quiz-nav") as navigation:
                    previous = gr.Button("Anterior", interactive=False)
                    next_item = gr.Button("Avançar", interactive=False)

    result_fields = [result, response, index, retry, navigation, previous, next_item]
    activities = [(analogy, "analogy"), (diagram, "visual"), (review, "review"), (flashcards, "flashcards")]
    source_fields = [document, selection, preview, status, page_selector, pages, concept, *result_fields, *(button for button, _ in activities)]

    def prepare_open(values):
        return *values, *(gr.update(interactive=values[0] is not None) for _ in activities)

    def open_upload(path):
        return *prepare_open(open_material(path)), None

    def open_images(paths):
        return *prepare_open(open_material(photos=paths)), None

    def open_example():
        return *prepare_open(open_material(example=True)), None, None

    file.upload(open_upload, file, [*source_fields, file], **STUDY_EVENT)
    photos.upload(open_images, photos, [*source_fields, photos], **STUDY_EVENT)
    example.click(open_example, None, [*source_fields, photos, file], **STUDY_EVENT)
    show_pages.click(update_pages, [document, pages], [selection, preview, *result_fields], **STUDY_EVENT)
    pages.submit(update_pages, [document, pages], [selection, preview, *result_fields], **STUDY_EVENT)
    concept.input(clear_result, None, result_fields, **STUDY_EVENT)

    inputs = [document, selection, pages, concept, response]
    outputs = [selection, preview, *result_fields]
    for button, preset in activities:
        button.click(partial(study, preset=preset), inputs, outputs, **STUDY_EVENT)
    retry.click(partial(study, preset="analogy", retry=True), inputs, outputs, **STUDY_EVENT)
    for button, step in ((previous, -1), (next_item, 1)):
        button.click(partial(navigate, step=step), [document, response, index], [result, index, previous, next_item], **STUDY_EVENT)


if __name__ == "__main__":
    theme = gr.themes.Soft(primary_hue="emerald", neutral_hue="stone", font=["Arial", "sans-serif"]).set(
        block_label_background_fill="transparent", block_label_text_color="#294738",
        block_label_background_fill_dark="transparent", block_label_text_color_dark="#294738",
        input_shadow="none", input_shadow_focus="none",
    )
    site.launch(
        theme=theme,
        css=STYLESHEET.read_text(encoding="utf-8"), footer_links=[], max_file_size="100mb",
        server_name="127.0.0.1", show_error=False,
    )
