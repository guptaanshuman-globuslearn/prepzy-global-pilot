"""Mathematics handwriting transcription (docs/54_MATH_TRANSCRIPTION.md).

Upstream of the trusted checker: it reads what the student wrote, keeps the original evidence and every
reading, and hands only accepted or student-confirmed lines to the existing typed check path. It never
decides correctness and never uses an answer key, SymPy or a solver to choose what the student wrote.

    ingest.py     uploads -> original assets (hashed) and page views with a recorded transform
    pipeline.py   reader -> lines with candidates, source anchors and a state per line
    structure.py  per-version expression trees (interpretation only; the literal text is never changed)
    store.py      tables of migration 0014 (append-only runs, versioned transcriptions, handoffs)
    routes.py     /v1/transcriptions/* behind PREPZY_TRANSCRIPTION_V2
"""
