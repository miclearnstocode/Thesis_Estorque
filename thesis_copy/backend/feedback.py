"""Report backend operation feedback without depending on a GUI toolkit."""

import logging

_feedback_handler = None


def set_feedback_handler(handler):
    global _feedback_handler
    _feedback_handler = handler


def notify(level, title, message):
    if _feedback_handler is not None and _feedback_handler(level, title, message):
        return
    logger = logging.getLogger(__name__)
    getattr(logger, level)("%s: %s", title, message)

