"""Celery routing: a task must land in exactly one queue."""

from app.workers.celery_app import QUEUE_NAMES, celery_app


def test_each_queue_has_its_own_routing_key():
    queues = {q.name: q for q in celery_app.conf.task_queues}
    assert set(queues) == set(QUEUE_NAMES)
    keys = [q.routing_key for q in queues.values()]
    assert keys == [q.name for q in queues.values()]
    assert len(set(keys)) == len(keys)


def test_ping_task_is_registered():
    import app.workers.tasks  # noqa: F401  (the worker imports it via `include`)

    assert "system.ping" in celery_app.tasks
