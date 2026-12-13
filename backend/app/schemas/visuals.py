"""Diagrams and mind maps (Phase 5)."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class VisualsCreate(BaseModel):
    accept_data_use: bool = False


class VisualOut(BaseModel):
    id: uuid.UUID
    kind: str  # diagram | mind_map
    format: str  # mermaid | markmap
    title: str | None
    caption: str | None
    source: str | None  # Mermaid code; None for mind maps
    tree: dict | None  # mind map (edited version when there is one)
    edited: bool
    citations: list[dict]


class VisualsOut(BaseModel):
    summary_id: uuid.UUID
    status: str | None  # None = never asked
    error_code: str | None
    items: list[VisualOut]  # only what compiled / is well formed
    hidden: int  # diagrams that failed validation and are never shown


class MindMapEdit(BaseModel):
    tree: dict


class VisualListItem(BaseModel):
    id: uuid.UUID
    kind: str
    title: str | None
    summary_id: uuid.UUID
    summary_title: str
    language: str
    created_at: datetime
