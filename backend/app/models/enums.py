"""Enumerations stored as constrained strings (portable, readable in SQL)."""

from enum import StrEnum


class Language(StrEnum):
    FR = "fr"
    AR = "ar"
    EN = "en"
    DE = "de"
    IT = "it"
    ES = "es"


class Theme(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class SummaryStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class TutorMode(StrEnum):
    """What the student asked the tutor (spec §4.7)."""

    ASK = "ask"  # a new question
    SIMPLER = "simpler"  # explain the previous answer more simply
    EXAMPLE = "example"  # give an example for the previous answer


class ExtractionStatus(StrEnum):
    """State of the shared, content-addressed extraction of one stored file."""

    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class SummaryLevel(StrEnum):
    VERY_SIMPLE = "very_simple"
    NORMAL = "normal"
    DETAILED = "detailed"


class SummaryLength(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    COMPLETE = "complete"


class SummaryMode(StrEnum):
    TEXT = "text"
    VISUAL = "visual"
    COMPLETE = "complete"


class VisualKind(StrEnum):
    DIAGRAM = "diagram"
    MIND_MAP = "mind_map"
    ILLUSTRATION = "illustration"


class VisualFormat(StrEnum):
    MERMAID = "mermaid"
    MARKMAP = "markmap"
    REACTFLOW = "reactflow"


class JobType(StrEnum):
    EXTRACTION = "extraction"
    SUMMARY = "summary"
    VISUALS = "visuals"
    EXPORT = "export"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ReportStatus(StrEnum):
    OPEN = "open"
    REVIEWED = "reviewed"
    RESOLVED = "resolved"
