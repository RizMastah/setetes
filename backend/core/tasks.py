"""Helpers for queuing Celery tasks from request code."""

import logging
from collections.abc import Callable
from functools import partial

from django.db import transaction

logger = logging.getLogger(__name__)


def _run_safely(func: Callable[[], object], label: str) -> None:
    try:
        func()
    except Exception:
        # The database change has already been committed; a failing email or
        # broker must not turn a successful request into an error response.
        logger.exception("Background task %s failed after commit", label)


def enqueue_on_commit(task, *args) -> None:
    """Queue ``task.delay(*args)`` after the current transaction commits.

    Failures (broker down, email error, or the task itself when running eagerly)
    are logged instead of raised.
    """
    label = getattr(task, "name", repr(task))
    transaction.on_commit(partial(_run_safely, partial(task.delay, *args), label))
