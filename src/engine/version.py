"""The release and the versions of the rules a result was produced with (1.0.17).

Stored on every check outcome and benchmark report, so a result can be traced to the engine,
error taxonomy and rule set that produced it. Bump TAXONOMY_VERSION when error types or
subcategories change meaning; old outcomes keep the version they were made with.
"""

VERSION = "1.0.32-satgre-ref"
TAXONOMY_VERSION = "taxonomy-2"   # 11 error types (taxonomy-1) + subcategories (1.0.17)


def versions() -> dict[str, str]:
    from engine.pipeline.calculus_steps import RULES_VERSION

    return {"engine": VERSION, "taxonomy": TAXONOMY_VERSION, "calculus_rules": RULES_VERSION}
