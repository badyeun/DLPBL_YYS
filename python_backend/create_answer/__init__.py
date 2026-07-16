"""Public interface for the answer-generator package.

Existing callers can continue to use::

    from create_answer import AnswerCreator, get_answer, get_answer_async
"""

from .creator import (
    AnswerCreator,
    RecommendationGenerator,
    get_answer,
    get_answer_async,
)
from .template import TemplateRecommendationGenerator

__all__ = [
    "AnswerCreator",
    "RecommendationGenerator",
    "TemplateRecommendationGenerator",
    "get_answer",
    "get_answer_async",
]
