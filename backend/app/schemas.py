from pydantic import BaseModel, Field, HttpUrl


class Paper(BaseModel):
    """Metadata for a paper returned by a research source."""

    id: str = Field(min_length=1, description="Identifier assigned by the source")
    title: str = Field(min_length=1)
    source: str = Field(min_length=1, description="Service(s) that returned the paper")
    authors: list[str] = Field(default_factory=list)
    abstract: str | None = None
    published: str | None = None
    url: HttpUrl | None = None
    doi: str | None = None
    pdf_url: HttpUrl | None = None
    publisher: str | None = None
    citation_count: int | None = Field(default=None, ge=0)
    is_open_access: bool | None = None


class SearchResponse(BaseModel):
    """Response of the multi-source search route."""

    papers: list[Paper]
    failed_sources: list[str] = Field(default_factory=list)


class SummaryResponse(BaseModel):
    """Response of the paper summarization route."""

    summary: str = Field(min_length=1)
