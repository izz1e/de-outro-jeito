"""Render the reading and study views with escaped dynamic content."""

from collections import defaultdict
from html import escape
from pathlib import Path
from typing import Sequence

from src.documentos import Document, render_material
from src.esquemas import Analogy, VisualSummary, Flashcards, DiagramNode, Response, Review


DIAGRAM_LABELS = {"flowchart": "Fluxograma", "mind_map": "Mapa mental", "cycle": "Ciclo"}


NO_DOCUMENT = """
<section class="editorial-empty">
  <span class="empty-mark" aria-hidden="true"></span>
  <h3>Qual ideia você quer entender?</h3>
  <p>Abra fotos ou um PDF para liberar as atividades de estudo.</p>
</section>
"""

NO_RESULT = """
<section class="editorial-empty">
  <span class="empty-mark" aria-hidden="true"></span>
  <h3>Escolha como estudar</h3>
  <p>A atividade que você escolher aparece aqui.</p>
</section>
"""


def notice(message: str) -> str:
    return f'<p class="notice" role="alert">{escape(message)}</p>'


def _source_id(document: Document, number: int) -> str:
    return f"photo-{number}" if document.photos else f"pdf-page-{number}"


def show_material(document: Document, pages: Sequence[int]) -> str:
    sheets = []
    for number, image, text in render_material(document, pages, size=1000):
        text_alternative = ""
        if text:
            text_alternative = f'<details><summary>Ler texto da página</summary><p class="pdf-text">{escape(text)}</p></details>'
        if document.photos:
            name = escape(Path(document.photos[number - 1]).name)
            label = f"Foto {number}"
            caption = f"{label} <span>{name}</span>"
        else:
            label = f"Imagem da página {number} do PDF"
            caption = f"Página {number} de {document.total}"
        sheets.append(f'''
          <figure class="pdf-sheet" id="{_source_id(document, number)}">
            <figcaption>{caption}</figcaption>
            <img src="{image}" alt="{label}" />
            {text_alternative}
          </figure>
        ''')
    label = "Fotos enviadas" if document.photos else "Páginas selecionadas"
    return f'<div class="pdf-sheets" aria-label="{label}">{"".join(sheets)}</div>'


def source(document: Document, pages: list[int]) -> str:
    numbers = sorted(set(pages))
    links = ", ".join(f'<a href="#{_source_id(document, p)}">{p}</a>' for p in numbers)
    label = "Foto" if document.photos else "Página"
    label += "s" if len(numbers) > 1 else ""
    suffix = "" if document.photos else " do PDF"
    return f'<p class="source">{label} {links}{suffix}</p>'


def _analogy(analogy: Analogy) -> str:
    parts = f'''
      <section class="plain-explanation">
        <h4><span aria-hidden="true">💡</span> Em palavras simples</h4>
        <p>{escape(analogy.plain_explanation)}</p>
      </section>
    '''
    if comparison := analogy.comparison:
        pairs = "".join(
            f'<div><dt>{escape(pair.everyday_example)}</dt><dd>{escape(pair.in_source)}</dd></div>'
            for pair in comparison.correspondences
        )
        parts += f'''
          <section>
            <h4><span aria-hidden="true">🧩</span> Um exemplo do cotidiano</h4>
            <p>{escape(comparison.scene)}</p>
          </section>
          <section>
            <h4><span aria-hidden="true">🔗</span> Como a comparação funciona</h4>
            <dl class="analogy-mapping">{pairs}</dl>
          </section>
          <section>
            <h4><span aria-hidden="true">📌</span> Onde a analogia termina</h4>
            <p>{escape(comparison.limit)}</p>
          </section>
        '''
    return f'<h3>{escape(analogy.title)}</h3><div class="analogy-sections">{parts}</div>'


def _node_box(node: DiagramNode, *, highlight: bool = False, label: str = "") -> str:
    css_class = "diagram-node diagram-highlight" if highlight else "diagram-node"
    link = f'<p class="map-link">{escape(label)}</p>' if label else ""
    return f'<section class="{css_class}">{link}<h4>{escape(node.concept)}</h4><p>{escape(node.description)}</p></section>'


def _flowchart(diagram: VisualSummary, nodes: dict[int, DiagramNode]) -> str:
    children = defaultdict(list)
    for connection in diagram.connections:
        children[connection.source].append(connection)

    def branch(node_id: int, label: str = "") -> str:
        subtree = "".join(branch(connection.target, connection.label) for connection in children[node_id])
        branches = f'<ul class="diagram-branches">{subtree}</ul>' if subtree else ""
        arrow = f'<p class="diagram-arrow">{escape(label)}</p>' if label else ""
        return f'<li class="diagram-branch">{arrow}{_node_box(nodes[node_id], highlight=not label)}{branches}</li>'

    return f'<ul class="diagram-tree">{branch(diagram.nodes[0].id)}</ul>'


def _mind_map(diagram: VisualSummary, nodes: dict[int, DiagramNode]) -> str:
    branches = [f'<li class="map-branch">{_node_box(nodes[connection.target], label=connection.label)}</li>' for connection in diagram.connections]
    return f'''
      <div class="mind-map">
        <div class="map-center">{_node_box(diagram.nodes[0], highlight=True)}</div>
        <ul class="map-left">{"".join(branches[::2])}</ul>
        <ul class="map-right">{"".join(branches[1::2])}</ul>
      </div>
    '''


def _cycle(diagram: VisualSummary) -> str:
    labels = {connection.target: escape(connection.label) for connection in diagram.connections}
    steps = []
    for index, node in enumerate(diagram.nodes):
        arrow = f'<p class="diagram-arrow">{labels[node.id]}</p>' if index else ""
        steps.append(f'<li class="cycle-step">{arrow}{_node_box(node, highlight=index == 0)}</li>')
    return f'''
      <div class="cycle-diagram">
        <ol class="cycle-path">{"".join(steps)}</ol>
        <div class="cycle-return"><p>{labels[diagram.nodes[0].id]}</p></div>
      </div>
    '''


def _diagram(diagram: VisualSummary) -> str:
    nodes = {node.id: node for node in diagram.nodes}
    if diagram.kind == "cycle":
        drawing = _cycle(diagram)
    elif diagram.kind == "mind_map":
        drawing = _mind_map(diagram, nodes)
    else:
        drawing = _flowchart(diagram, nodes)
    relationships = []
    for connection in diagram.connections:
        source = escape(nodes[connection.source].concept)
        target = escape(nodes[connection.target].concept)
        relationships.append(f'<li><strong>{source}</strong> → {escape(connection.label)} → <strong>{target}</strong></li>')
    name = DIAGRAM_LABELS[diagram.kind]
    return f'''
      <h3>{escape(diagram.title)}</h3>
      <p class="diagram-type">{name}</p>
      <figure class="diagram" aria-label="{name}" tabindex="0">{drawing}</figure>
      <details class="diagram-text">
        <summary>Ver relações em texto</summary>
        <ul>{"".join(relationships)}</ul>
      </details>
    '''


def _question(review: Review, index: int, document: Document) -> str:
    question = review.questions[index]
    return f'''
      <p class="quiz-progress">Pergunta {index + 1} de {len(review.questions)}</p>
      <h3>{escape(question.prompt)}</h3>
      <div class="quiz-details">
        <details><summary>Ver dica</summary><p>{escape(question.hint)}</p></details>
        <details><summary>Ver resposta</summary><p>{escape(question.response)}</p>{source(document, [question.page])}</details>
      </div>
    '''


def _card(flashcards: Flashcards, index: int, document: Document) -> str:
    card = flashcards.cards[index]
    return f'''
      <p class="quiz-progress">Cartão {index + 1} de {len(flashcards.cards)}</p>
      <details class="flashcard">
        <summary>
          <span class="flashcard-front">{escape(card.front)}</span>
          <span class="flashcard-flip">Virar cartão</span>
          <span class="flashcard-reset">Voltar à pergunta</span>
        </summary>
        <div class="flashcard-back"><p>{escape(card.back)}</p>{source(document, [card.page])}</div>
      </details>
    '''


def show_result(response: Response, document: Document, index: int = 0) -> str:
    content = response.content
    if isinstance(content, Analogy):
        preset, name, body = "analogy", "Analogia", _analogy(content)
    elif isinstance(content, VisualSummary):
        preset, name, body = "visual", "Resumo visual", _diagram(content)
    elif isinstance(content, Flashcards):
        preset, name, body = "flashcards", "Flashcards", _card(content, index, document)
    else:
        preset, name, body = "review", "Revisão", _question(content, index, document)
    concepts = ", ".join(escape(concept) for concept in response.concepts)
    context = f'<p class="concepts">{concepts}</p>' if concepts else ""
    example_tag = '<span class="example-tag">Exemplo</span>' if document.example else ""
    reused = '<span class="cache-tag">Do cache</span>' if response.from_cache else ""
    source_warning = ""
    if response.source_warning:
        warning = response.source_warning
        source_warning = f'<aside class="notice source-conflict"><strong>Divergência no material</strong><p>{escape(warning.message)}</p>{source(document, warning.pages)}</aside>'
    return f'''
      <article class="result" data-preset="{preset}">
        <header class="result-header"><span>{name}</span>{example_tag}{reused}</header>
        {source_warning}
        {body}
        <footer><p class="topic">{escape(response.topic)}</p>{context}{source(document, response.pages)}</footer>
      </article>
    '''
