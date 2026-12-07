"""Response models: the shape of every resource the API returns (also shown in the OpenAPI docs at /api/docs)."""
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Verdict = Literal["pro", "neu", "unp", "idea", "base"]


class Image(BaseModel):
    src: str = Field(description="Path served by the frontend, e.g. assets/examples/1583.png")
    label: str


class Example(BaseModel):
    """A real test question: what goes into the model and the expected output."""
    title: Optional[str] = None
    images: list[Image]
    question: str
    answer: str


class Achieved(BaseModel):
    rows: list[list[Any]] = Field(description="[model, authors, reproduced, our best, method]")
    note: str = ""


class QuestionType(BaseModel):
    name: str
    size: str
    note: str
    example: Example
    achieved: Achieved


class About(BaseModel):
    line: str = Field(description="One-sentence description of the task")
    examples: list[Example]
    sets: list[list[str]] = Field(description="Test sets: [split, dataset, size, note]")
    setExamples: list[Example] = Field(description="One question per test set, same order as sets")
    achieved: list[Achieved] = Field(description="Scores per test set, same order as sets")
    groups: list[list[QuestionType]] = Field(default_factory=list, description="Question types per test set")


class TaskSummary(BaseModel):
    id: str
    title: str
    ideaCount: int
    url: str = Field(description="URL of the task resource")


class Task(BaseModel):
    id: str
    title: str
    runs: Optional[int] = Field(None, description="Number of runs; each has 1000 questions unless total is set")
    total: Optional[int] = Field(None, description="Total number of questions in the benchmark")
    size: Optional[str] = Field(None, description="Benchmark size as text, when it is not runs x 1000")
    about: About


class Idea(BaseModel):
    id: str
    title: str
    verdict: Verdict
    parents: list[str] = Field(description="Ids of the ideas this one grew out of")
    date: str
    tested: int = Field(description="Number of questions the idea has been tested on")
    stage: str
    scope: str
    summary: str
    experiments: list[list[Any]] = Field(
        description="[label, score, reference score, reference name, wins-losses, p, delta override]")
    final: str
    code: list[str]
    results: list[str]
    best: Optional[bool] = None
    edge: Optional[str] = Field(None, description="Short label of the arrow from the parent")
    edgeWhy: Optional[str] = Field(None, description="Why this idea followed its parent")


class Error(BaseModel):
    detail: str
