"""Structured response contracts for the study activities."""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field, PrivateAttr, model_validator


class Correspondence(BaseModel):
    everyday_example: str
    in_source: str


class Comparison(BaseModel):
    scene: str
    correspondences: list[Correspondence] = Field(min_length=1, max_length=3)
    limit: str


class PlainExplanation(BaseModel):
    title: str
    plain_explanation: str


class AnalogyDraft(PlainExplanation):
    comparisons: list[Comparison] = Field(max_length=2)


class Analogy(PlainExplanation):
    comparison: Comparison | None


class AnalogyReview(BaseModel):
    selected: int | None
    same_relationship: bool
    faithful_correspondences: bool
    scene_evidence: list[str]


class DiagramNode(BaseModel):
    id: int
    concept: str
    description: str


class Connection(BaseModel):
    source: int
    target: int
    label: str


class VisualSummary(BaseModel):
    title: str
    kind: Literal["flowchart", "mind_map", "cycle"]
    nodes: list[DiagramNode] = Field(min_length=2, max_length=6)
    connections: list[Connection]

    @model_validator(mode="after")
    def validate_connections(self):
        ids = [node.id for node in self.nodes]
        order = {node_id: index for index, node_id in enumerate(ids)}
        if len(order) != len(ids):
            raise ValueError("Each node must have a unique ID.")
        if any(not connection.label.strip() for connection in self.connections):
            raise ValueError("Each arrow must have a label.")

        if self.kind == "cycle":
            expected = set(zip(ids, ids[1:] + ids[:1]))
            received = {(connection.source, connection.target) for connection in self.connections}
            if received != expected or len(self.connections) != len(ids):
                raise ValueError("A cycle must link every step in order and return to the first.")
            return self

        targets = {connection.target for connection in self.connections}
        if targets != {node.id for node in self.nodes[1:]} or len(self.connections) != len(targets):
            raise ValueError("Each node after the first must have one incoming connection.")
        if self.kind == "mind_map" and (len(ids) < 3 or any(connection.source != ids[0] for connection in self.connections)):
            raise ValueError("A mind map must have a central topic and at least two direct branches.")
        for connection in self.connections:
            if connection.source not in order or order[connection.source] >= order[connection.target]:
                raise ValueError("Each connection must start at an earlier node in the list.")
        return self


class Question(BaseModel):
    prompt: str
    hint: str
    response: str
    page: int


class Review(BaseModel):
    questions: list[Question] = Field(min_length=3, max_length=3)


class Card(BaseModel):
    front: str
    back: str
    page: int


class Flashcards(BaseModel):
    cards: list[Card] = Field(min_length=1, max_length=6)


class SourceWarning(BaseModel):
    message: str
    pages: list[int] = Field(min_length=1)
    terms: list[str] = Field(min_length=1)


T = TypeVar("T", Analogy, AnalogyDraft, VisualSummary, Review, Flashcards)


class Response(BaseModel, Generic[T]):
    status: Literal["ok", "unreadable", "outside_selection"]
    topic: str
    concepts: list[str]
    pages: list[int]
    content: T | None
    source_warning: SourceWarning | None = None
    _from_cache: bool = PrivateAttr(default=False)

    @property
    def from_cache(self) -> bool:
        return self._from_cache

    @classmethod
    def model_parametrized_name(cls, params: tuple[type, ...]) -> str:
        return f"Response{params[0].__name__}"


PRESETS = {
    "analogy": Response[Analogy],
    "visual": Response[VisualSummary],
    "review": Response[Review],
    "flashcards": Response[Flashcards],
}
