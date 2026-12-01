"""Shared CMS helpers used by content and allocation (docs/48). Keep them stable: hashes are stored."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from typing import Any

AUTHOR_KINDS = ("human", "helper", "template")
# Template names of per-item prose records written by the AI helper and compiled by code (one record,
# one item). Parametric generators (random numbers, seeds) have none of these markers.
_PROSE_TEMPLATE_MARKERS = ("original", "authored", "entailment", "blanks")


def content_hash(question: Any) -> str:
    """SHA-256 of the canonical JSON of a served `Question` (cartridge.Question) — what students see and
    are marked against. A verdict or a revision base is valid only while this hash is unchanged."""
    data = dataclasses.asdict(question)
    data.pop("provenance", None)        # bookkeeping, not content
    if data.get("learning") is None:    # v0.22.1: items without a learning block keep their earlier hash
        data.pop("learning", None)
    blob = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def author_kind(question: Any) -> str:
    """'template' for code-generated items, 'helper' for AI-helper-written prose items, 'human' otherwise.

    Rules, first match wins (from the provenance the bank actually carries, docs/46 and docs/48):
      1. an explicit `provenance.author_kind` (CMS-written items record "human");
      2. 'template': a seeded generator (`provenance.seed`) or a generated id (`gen-`, `tpl-`, `twin-`, `-gen-`);
      3. 'helper': a model or provider is named (`provenance.model` / `provider`, or "claude"/"helper"
         in the authoring fields — a QA `reviewer` note does not count);
      4. 'human': licensed datasets (written by their authors) and `original_author` items with no template;
      5. a named template: 'helper' when it is a per-item prose record ("original", "authored",
         "entailment", "blanks" in its name), otherwise 'template' (a parametric generator);
      6. 'human'.
    """
    prov = getattr(question, "provenance", None) or {}
    if not isinstance(prov, dict):
        prov = {}
    explicit = prov.get("author_kind")
    if explicit in AUTHOR_KINDS:
        return explicit
    qid = str(getattr(question, "id", ""))
    if "seed" in prov or qid.startswith(("gen-", "tpl-", "twin-")) or "-gen-" in qid:
        return "template"
    authoring = {k: v for k, v in prov.items() if k not in ("reviewer", "reviewed_at", "verification",
                                                                    "approval", "translation")}
    src = json.dumps(authoring, default=str).lower()
    if prov.get("model") or prov.get("provider") or any(k in src for k in ("helper", "claude", "ai_")):
        return "helper"
    template = str(prov.get("template") or "").lower()
    if prov.get("source") == "licensed" or (prov.get("source") == "original_author" and not template):
        return "human"
    if template:
        return "helper" if any(m in template for m in _PROSE_TEMPLATE_MARKERS) else "template"
    return "human"
