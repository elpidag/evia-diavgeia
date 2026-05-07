from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Category = Literal["Antinero", "Green Fund", "Other"]
Relevance = Literal["high", "uncertain", "none"]
TypeOfAct = Literal["prosklisi", "apofasi", "sumvasi", "anathesi", "paralavi", "plirwmi"]

CATEGORY_OPTIONS: list[str] = ["Antinero", "Green Fund", "Other"]
RELEVANCE_OPTIONS: list[str] = ["high", "uncertain", "none"]
TYPE_OF_ACT_OPTIONS: list[str] = [
    "prosklisi", "apofasi", "sumvasi", "anathesi", "paralavi", "plirwmi",
]


class AnnotationIn(BaseModel):
    """Form payload from the card's save button. All fields optional —
    the user can leave any dropdown unset."""
    category: Optional[Category] = None
    relevance: Optional[Relevance] = None
    type_of_act: Optional[TypeOfAct] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class Filters(BaseModel):
    """Query-string filters for the index page."""
    q: Optional[str] = None                       # subject substring
    org: Optional[str] = None                     # organization_id exact match
    type: Optional[str] = None                    # decision_type_id exact match
    relevance: Optional[str] = None               # 'high' | 'uncertain' | 'none' | 'unset' | None=any
    category: Optional[str] = None                # 'Antinero' | 'Green Fund' | 'Other' | 'unset' | None=any
    unannotated_only: bool = False
    page: int = Field(default=1, ge=1)
