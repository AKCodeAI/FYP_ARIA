from pydantic import BaseModel, Field ,HttpUrl
from typing import List
class Paper(BaseModel):
    """ Metadata for a paper returned by a research ource ."""
    id: str = Field(min_length=1, description='Identifier assigned by the source')
    title :str = Field(min_length=1)
    source: str = Field(min_length=1, description="Service that returned the paper")
    authors: List[str] = Field(default_factory = list)
    abstract: str | None = None
    published : str |None = None
    url: HttpUrl| None = None
    doi:str | None = None
    pdf_url: HttpUrl | None = None
    publisher : str | None = None
    citation_count: int | None = Field(default=None, ge=0)
    is_open_access: bool | None = None 