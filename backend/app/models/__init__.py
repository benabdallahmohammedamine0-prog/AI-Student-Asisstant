"""Import every model so Alembic autogenerate and metadata.create_all see them."""

from app.models.base import Base
from app.models.course import Course, Document, DocumentChunk, DocumentPage, StoredFile
from app.models.learning import (
    Chapter,
    Flashcard,
    FlashcardReview,
    FsrsProfile,
    Quiz,
    Summary,
    SummaryExport,
    TutorTurn,
    VisualContent,
)
from app.models.operations import AIGenerationCache, AIUsageLog, ContentReport, ProcessingJob
from app.models.user import PasswordResetToken, User, UserPreferences, UserSession

__all__ = [
    "Base",
    "User",
    "UserPreferences",
    "PasswordResetToken",
    "UserSession",
    "Course",
    "StoredFile",
    "Document",
    "DocumentPage",
    "DocumentChunk",
    "Summary",
    "SummaryExport",
    "Chapter",
    "VisualContent",
    "Quiz",
    "Flashcard",
    "FlashcardReview",
    "FsrsProfile",
    "TutorTurn",
    "ProcessingJob",
    "AIGenerationCache",
    "AIUsageLog",
    "ContentReport",
]
