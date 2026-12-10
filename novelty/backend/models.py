"""Response models: the shape of every resource the API returns (also shown in the OpenAPI docs at /api/docs)."""
from typing import Annotated, Any, Literal, Optional

from datetime import date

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
    setTotals: list[Annotated[int, Field(gt=0)]] = Field(default_factory=list,
                                                        description="Question counts per model, in test-set order")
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
    total: int = Field(description="Size of the task in units (see the project's labels.unit); an idea's `tested` is out of this")
    size: Optional[str] = Field(None, description="The size as text, e.g. '4 runs × 1,000 questions'; default: total and unit")
    about: About
    totalByModel: dict[str, Annotated[int, Field(gt=0)]] = Field(default_factory=dict)


class Link(BaseModel):
    label: str
    url: str


class AccuracyComparison(BaseModel):
    run: str
    single: float
    vote: float
    score: float
    signs: str = Field("", description="Paired wins and losses against majority voting")
    p: str


class Idea(BaseModel):
    id: str
    title: str
    verdict: Verdict
    parents: list[str] = Field(description="Ids of the ideas this one grew out of")
    date: str
    tested: int = Field(description="Number of questions the idea has been tested on")
    testedByModel: dict[str, Annotated[int, Field(ge=0)]] = Field(default_factory=dict)
    testedByModelSet: dict[str, list[Annotated[int, Field(ge=0)]]] = Field(
        default_factory=dict, description="Tested counts by model, in task test-set order")
    stage: str
    scope: str
    summary: str
    experiments: list[list[Any]] = Field(
        description="[label, score, reference score, reference name, wins-losses, p, delta override]")
    accuracySummary: list[AccuracyComparison] = Field(
        default_factory=list, description="Headline accuracy comparisons; p compares the idea with majority voting")
    final: str
    code: list[str]
    results: list[str]
    best: Optional[bool] = None
    criterion: Optional[str] = Field(None, description="The success rule, written before the run")
    outcome: Optional[Literal["met", "not met", "pending"]] = Field(None, description="Whether the criterion was met")
    effort: Optional[Literal["low", "medium", "high"]] = Field(None, description="Rough cost to test it (time, compute)")
    impact: Optional[Literal["low", "medium", "high"]] = Field(None, description="Expected gain if it works")
    next: Optional[str] = Field(None, description="The next step planned for this idea; shown on the overview")
    tags: list[str] = Field(default_factory=list, description="Free labels for filtering, e.g. 7B, cheap, analysis")
    links: list[Link] = Field(default_factory=list, description="Notebooks, runs, papers, discussions")
    edge: Optional[str] = Field(None, description="Short label of the arrow from the parent")
    edgeWhy: Optional[str] = Field(None, description="Why this idea followed its parent")


class Labels(BaseModel):
    """Wording of the interface, so it fits the project. Every field has a default."""
    unit: str = Field("samples", description="What `tested` and `total` count, plural, e.g. questions, images, episodes")
    sets: str = Field("test sets", description="The task's parts, plural, e.g. test sets, benchmarks, environments")
    types: str = Field("types", description="Subdivisions of a set, plural, e.g. question types, categories")
    model: str = Field("Model", description="Column naming what an `achieved` row is about, e.g. Model, System")
    published: str = Field("Published", description="Column of the published or reference score")
    reproduced: str = Field("Baseline", description="Column of our own baseline score")
    best: str = Field("Our best", description="Column of our best score")
    baseline: str = Field("Published vs our baseline", description="Heading of the table in the baseline idea")
    input: str = Field("Input", description="Heading over an example's input")
    output: str = Field("Expected output", description="Heading over an example's expected output")


class Project(BaseModel):
    title: str = Field("novelty", description="Project name, shown in the browser tab")
    description: str = ""
    labels: Labels = Field(default_factory=Labels)
    glossary: dict[str, str] = Field(default_factory=dict,
                                     description="Terms and abbreviations used in the data, with a short definition each")
    stages: list[str] = Field(default_factory=lambda: ["Planned", "Not run", "Cheap test", "Full run", "Done"],
                              description="Columns of the pipeline board, in order; ideas in other stages go to 'Other'")


class IdeaInTask(Idea):
    task: str = Field(description="Id of the task the idea belongs to")


class PaperTaskDatasets(BaseModel):
    training: list[str] | None = None
    evaluation: list[str] | None = None


class Paper(BaseModel):
    title: str
    authors: str
    venue: str
    pdf: str
    cover: str
    classification: Literal["core", "related", "background"] | None = None
    ring: int | None = Field(default=None, ge=0, description="Legacy impact ring")
    first_published: date | None = Field(default=None, description="Release date of the first public version")
    tasks: list[str] | None = Field(default=None, description="Research tasks targeted by the paper")
    task_datasets: dict[str, PaperTaskDatasets] | None = Field(default=None, description="Datasets keyed by target task")
    github: str | None = Field(default=None, description="Official GitHub repository")


class Finding(BaseModel):
    kind: str = Field(description="stale, missing-path, summary-behind, no-best, no-next, unknown-stage, verdict-without-test, "
                                  "no-criterion, outcome-pending")
    level: Literal["warn", "info"]
    task: str
    idea: Optional[str] = None
    message: str


class Error(BaseModel):
    detail: str
