from enum import Enum
from pydantic import BaseModel, Field


class Sentiment(str, Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class ComplaintType(str, Enum):
    late_delivery = "late_delivery"
    not_delivered = "not_delivered"
    damaged_item = "damaged_item"
    wrong_item = "wrong_item"
    product_quality = "product_quality"
    seller_communication = "seller_communication"
    other = "other"
    none = "none"


class Urgency(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class ReviewInsight(BaseModel):
    review_id: str
    language: str = Field(description="ISO 639-1 code of the review text, e.g. pt")
    sentiment: Sentiment
    summary_en: str = Field(description="One English sentence, at most 20 words")
    complaint_type: ComplaintType
    urgency: Urgency


class ReviewLabel(BaseModel):
    """What the LLM returns: a short index instead of the 32-char review_id (fewer output tokens)."""
    i: int = Field(description="Index of the review in the input list")
    language: str = Field(description="ISO 639-1 code of the review text, e.g. pt")
    sentiment: Sentiment
    summary_en: str = Field(description="One English sentence, at most 20 words")
    complaint_type: ComplaintType
    urgency: Urgency
