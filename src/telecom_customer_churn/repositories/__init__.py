"""SQL for reading and writing stored predictions, one concern per module.

``insights.py`` and ``health.py`` mirror the API route modules of the same name.
``scoring.py`` is the write path used by ``ml/score.py``; the live scorer will
reuse it with ``source="live"``.
"""
