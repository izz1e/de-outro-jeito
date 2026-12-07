"""Original physiology material and fixed responses for the offline demo."""

from functools import lru_cache

import pymupdf

from src.esquemas import Analogy, Card, Comparison, Correspondence, VisualSummary, Flashcards, Connection, DiagramNode, Question, Response, Review


@lru_cache(maxsize=1)
def example_pdf() -> bytes:
    with pymupdf.open() as pdf:
        p = pdf.new_page(width=540, height=620)
        green = (0.12, 0.28, 0.23)
        light_green = (0.91, 0.96, 0.92)
        p.insert_text((42, 57), "FISIOLOGIA CARDIOVASCULAR", fontsize=11, color=green)
        p.insert_text((42, 98), "A válvula mitral", fontsize=33, fontname="hebo", color=green)
        p.insert_textbox(
            (42, 124, 491, 210),
            "A válvula mitral fica entre o átrio esquerdo e o ventrículo esquerdo. "
            "Ela se abre quando a pressão no átrio supera a do ventrículo, permitindo "
            "que o sangue passe para o ventrículo.",
            fontsize=15, color=green,
        )
        for y, label in [(214, "Átrio esquerdo"), (284, "Válvula mitral"), (354, "Ventrículo esquerdo")]:
            p.draw_rect((42, y, 490, y + 42), color=green, fill=light_green, width=0.7)
            p.insert_text((57, y + 26), label, fontsize=14, fontname="hebo", color=green)
        for y in (256, 326):
            p.draw_line((266, y + 5), (266, y + 20), color=green, width=1.2)
            p.draw_line((266, y + 20), (260, y + 14), color=green, width=1.2)
            p.draw_line((266, y + 20), (272, y + 14), color=green, width=1.2)
        p.insert_textbox(
            (42, 431, 491, 520),
            "Durante a contração do ventrículo, sua pressão supera a do átrio. "
            "A válvula fecha e ajuda a evitar que o sangue retorne ao átrio.",
            fontsize=15, color=green,
        )
        p.insert_text((42, 568), "Material didático original · De Outro Jeito", fontsize=10, color=green)
        return pdf.tobytes()


def example_response(preset: str, previous: str = "") -> Response:
    context = dict(status="ok", topic="Válvula mitral", concepts=["diferença de pressão", "fluxo sanguíneo"], pages=[1])
    if preset == "analogy":
        if "portinhola" in previous.casefold():
            comparison = Comparison(
                scene="Uma comporta no canal só abre em um sentido. A água empurra de um lado para abri-la e do outro para fechá-la. 💧",
                correspondences=[
                    Correspondence(everyday_example="A água empurra mais do lado da entrada", in_source="A pressão maior no átrio abre a mitral."),
                    Correspondence(everyday_example="A água empurra mais do outro lado", in_source="A pressão maior no ventrículo fecha a mitral."),
                ],
                limit="A comporta é rígida. Na válvula, folhetos flexíveis se movem a cada batimento.",
            )
        else:
            comparison = Comparison(
                scene="Imagine uma portinhola que só abre para um lado. Empurrar pelo lado certo abre a portinhola, e empurrar pelo lado oposto a fecha. 🚪",
                correspondences=[
                    Correspondence(everyday_example="Empurrar a portinhola pelo lado da entrada", in_source="A pressão no átrio abre a mitral e o sangue entra no ventrículo."),
                    Correspondence(everyday_example="Empurrar a portinhola pelo lado oposto", in_source="A pressão no ventrículo fecha a mitral quando fica maior que a do átrio."),
                ],
                limit="A portinhola é dura. As partes que abrem e fecham na válvula são flexíveis.",
            )
        analogy = Analogy(
            title="Válvula mitral",
            plain_explanation="A válvula mitral deixa o sangue passar entre duas partes do coração. Ela abre quando o sangue empurra mais do lado da entrada e fecha quando ele empurra mais do outro lado.",
            comparison=comparison,
        )
        return Response[Analogy](**context, content=analogy)
    if preset == "visual":
        return Response[VisualSummary](**context, content=VisualSummary(
            title="O que abre e fecha a válvula?",
            kind="flowchart",
            nodes=[
                DiagramNode(id=1, concept="Pressão dos dois lados da mitral", description="Compare o átrio esquerdo com o ventrículo esquerdo."),
                DiagramNode(id=2, concept="A mitral abre", description="O sangue passa do átrio para o ventrículo."),
                DiagramNode(id=3, concept="A mitral fecha", description="O fechamento ajuda a evitar o retorno ao átrio."),
            ],
            connections=[
                Connection(source=1, target=2, label="Maior no átrio"),
                Connection(source=1, target=3, label="Maior no ventrículo"),
            ],
        ))
    if preset == "flashcards":
        return Response[Flashcards](**context, content=Flashcards(cards=[
            Card(front="Onde fica a válvula mitral?", back="Entre o átrio esquerdo e o ventrículo esquerdo.", page=1),
            Card(front="Qual diferença de pressão abre a válvula mitral?", back="A pressão no átrio supera a pressão no ventrículo.", page=1),
            Card(front="Qual diferença de pressão fecha a válvula mitral?", back="A pressão no ventrículo supera a pressão no átrio.", page=1),
            Card(front="O que o fechamento da mitral ajuda a evitar?", back="O retorno do sangue do ventrículo esquerdo para o átrio esquerdo.", page=1),
        ]))
    return Response[Review](**context, content=Review(questions=[
        Question(prompt="Quais cavidades a válvula mitral separa?", hint="As duas cavidades ficam do lado esquerdo do coração.", response="O átrio esquerdo e o ventrículo esquerdo.", page=1),
        Question(prompt="Quando a válvula mitral se abre?", hint="Compare a pressão das duas cavidades.", response="Quando a pressão no átrio esquerdo supera a do ventrículo esquerdo.", page=1),
        Question(prompt="Qual é o efeito do fechamento da mitral?", hint="Pense no sentido de retorno do fluxo.", response="O fechamento ajuda a evitar que o sangue volte ao átrio esquerdo.", page=1),
    ]))
