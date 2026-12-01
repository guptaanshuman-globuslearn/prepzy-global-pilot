"""Brief section 9: documents, site and code agree. Fails when a doc states something the repo contradicts."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _version() -> str:
    v = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M).group(1)
    return v.replace(".dev0", "-dev")


def test_the_version_is_the_same_everywhere():
    v = _version()
    for doc in ("README.md", "docs/00_START_HERE.md"):
        assert v in (ROOT / doc).read_text(), doc
    assert json.loads((ROOT / "release_record.json").read_text())["release"] == v


def test_readme_does_not_state_a_stale_migration_range():
    text = (ROOT / "README.md").read_text()
    last = max(int(p.name[:4]) for p in (ROOT / "src/prepzy_check/migrations").glob("[0-9][0-9][0-9][0-9]_*.sql"))
    for lo, hi in re.findall(r"(\d{4}) to (\d{4})", text):
        assert int(hi) == last, f"README says migrations {lo} to {hi}; the last one is {last:04d}"


def test_every_historical_doc_carries_its_banner():
    s = (ROOT / "docs/00_START_HERE.md").read_text()
    hist = s[s.index("## HISTORICAL"):]
    for link in re.findall(r"\]\(([^)#]+\.md)\)", hist):
        head = "\n".join((ROOT / "docs" / link).read_text(errors="ignore").splitlines()[:6]).upper()
        assert "HISTORICAL" in head, link


def test_no_relative_markdown_link_is_dead():
    bad = []
    for f in [ROOT / "README.md", ROOT / "NEXT_SESSION_PROMPT.md", *ROOT.glob("docs/**/*.md")]:
        if "archive" in f.parts or not f.exists():
            continue
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", f.read_text(errors="ignore")):
            if not target.startswith(("http", "mailto:", "/")) and not (f.parent / target).exists():
                bad.append(f"{f.relative_to(ROOT)} -> {target}")
    assert not bad, bad


def test_the_trust_page_quotes_only_the_benchmark_the_site_is_built_from():
    from prepzy_check import site_content as C
    b = C.benchmark_scope()
    page = (ROOT / "web/trust.html").read_text()
    for slices in re.findall(r"(\d+) (?:in-scope )?slices", page):
        assert int(slices) in (b["slices"], len(b["failed"]), b["all_slices"]), \
            f"trust page says {slices} slices; {C.BENCHMARK_REPORT} has {b['slices']} in scope, {b['all_slices']} in all"
    assert C.BENCHMARK_RUN["version"] in page and C.benchmark_headline(b) in page


# ------------------------------------------------------------------ Round 4 (2.1.6): figures read from code
CURRENT_DOCS = ("README.md", "NEXT_SESSION_PROMPT.md", "docs/00_START_HERE.md", "docs/03_CARTRIDGES.md",
                "docs/09_LIMITATIONS.md", "docs/51_TESTING_AND_CICD.md", "docs/57_ROUND3_EXAM_LEVEL.md",
                "docs/VISION.md")


def _read(doc: str) -> str:
    return re.sub(r"\s+", " ", (ROOT / doc).read_text())


def _counts():
    from prepzy_check import catalog
    from prepzy_check.cartridge import load_all
    carts = load_all(ROOT / "cartridges")
    total = sum(len(c.questions) for c in carts.values())
    open_ = sum(len(carts[c].questions) for c in catalog.LIVE)
    return carts, total, open_


def test_item_and_cartridge_counts_in_docs_are_load_all_counts():
    carts, total, open_ = _counts()
    words = {"thirteen": 13, "twelve": 12, "fourteen": 14, "eleven": 11}
    for doc in ("README.md", "NEXT_SESSION_PROMPT.md", "docs/03_CARTRIDGES.md"):
        text = _read(doc)
        stated = [int(n.replace(",", "")) for n in re.findall(r"\b(\d{1,2},\d{3}) (?:items|in total)", text)]
        assert stated, f"{doc} should state the served item count"
        for n in stated:
            assert n in (total, open_), f"{doc} says {n:,} items; load_all serves {total:,} ({open_:,} in the open sections)"
        for n in re.findall(r"\b(\d{1,2},\d{3}) (?:are |of them )?in the (?:four )?open sections", text):
            assert int(n.replace(",", "")) == open_, doc
        for w in re.findall(r"\b(Thirteen|Twelve|Fourteen|Eleven|\d+) (?:cartridges|question banks)\b", text, re.I):
            k = words.get(w.lower(), None) if not w.isdigit() else int(w)
            assert k == len(carts), f"{doc} says {w} cartridges; load_all has {len(carts)}"


def test_no_doc_states_a_stale_migration_range():
    last = max(int(p.name[:4]) for p in (ROOT / "src/prepzy_check/migrations").glob("[0-9][0-9][0-9][0-9]_*.sql"))
    for doc in (*CURRENT_DOCS, "docs/42_DEPLOY_V016.md", "docs/02_ARCHITECTURE.md"):
        for lo, hi in re.findall(r"\b(?:migrations?|receives)\D{0,20}(\d{4}) to (\d{4})", _read(doc), re.I):
            assert int(hi) == last, f"{doc} says migrations {lo} to {hi}; the last one is {last:04d}"
    arch = (ROOT / "docs/02_ARCHITECTURE.md").read_text()
    assert f"| {last:04d}" in arch, f"docs/02 section 5 lists every migration; {last:04d} is missing"


def test_engine_version_in_docs_is_the_release_record():
    engine = json.loads((ROOT / "release_record.json").read_text())["engine"]
    for doc in (*CURRENT_DOCS, "docs/02_ARCHITECTURE.md", "docs/05_ENGINE_INTERNALS.md"):
        for v in re.findall(r"\b(\d+\.\d+\.\d+-[a-z]+-ref)\b", _read(doc)):
            assert v == engine, f"{doc} names engine {v}; release_record.json says {engine}"


def test_content_job_model_ids_in_docs_are_the_ones_in_code():
    from prepzy_check import diagnosis_gen, family_gen
    want = {"drafter": {family_gen.DRAFTER}, "drafted by": {family_gen.DRAFTER},
            "confirmer": {family_gen.CONFIRMER, diagnosis_gen.CONFIRMER},
            "confirmed by": {family_gen.CONFIRMER, diagnosis_gen.CONFIRMER},
            "proposer": {diagnosis_gen.PROPOSER}}
    found = 0
    for doc in CURRENT_DOCS:
        for role, mid in re.findall(r"\b(drafter|confirmer|proposer|drafted by|confirmed by)[ :]+\(?`(gpt-[A-Za-z0-9.-]+)`",
                                    _read(doc), re.I):
            assert mid in want[role.lower()], f"{doc}: {role} `{mid}`; code has {sorted(want[role.lower()])}"
            found += 1
    assert found, "the docs name the content-job models; the regex no longer finds them"


def test_benchmark_figures_in_docs_are_the_in_scope_figure():
    from prepzy_check import site_content as C
    b = C.benchmark_scope()
    headline = C.benchmark_headline(b)
    for doc in ("README.md", "docs/57_ROUND3_EXAM_LEVEL.md", "NEXT_SESSION_PROMPT.md", "docs/09_LIMITATIONS.md",
                "docs/51_TESTING_AND_CICD.md"):
        text = _read(doc).replace("**", "")
        assert headline in text, f"{doc} must quote the in-scope figure: {headline}"
        for m in re.finditer(r"\b(\d+) of (\d+)\b(?= (?:in-scope )?slices| on the older bank|\))", text):
            pair = (int(m.group(1)), int(m.group(2)))
            ctx = text[max(0, m.start() - 80):m.end() + 20]
            assert pair in ((b["passed"], b["slices"]), (b["all_passed"], b["all_slices"])) or "v0.19" in ctx, \
                f"{doc}: '{ctx}'"
            if pair == (b["all_passed"], b["all_slices"]):
                assert "full table" in ctx, f"{doc}: the whole-table figure must be labelled as the full table: '{ctx}'"
    vision = _read("docs/VISION.md")
    assert f"{b['passed']} of {b['slices']} in-scope slices" in vision and ("AWAITING THE OWNER'S SIGN-OFF" in vision or "Owner-approved wording" in vision)


def test_vision_is_linked_from_the_front_doors():
    assert "docs/VISION.md" in (ROOT / "README.md").read_text().split("## ")[0], "README links the vision at the top"
    start = (ROOT / "docs/00_START_HERE.md").read_text()
    assert "(VISION.md)" in start[start.index("## CURRENT"):start.index("## HISTORICAL")]


def test_owner_decisions_and_blueprints_are_linked_and_models_are_dated():
    start = (ROOT / "docs/00_START_HERE.md").read_text()
    for doc in ("OWNER_DECISIONS.md", "content/BLUEPRINTS.md", "content/LEVEL_AUDIT.md"):
        assert doc in start
    nxt = (ROOT / "NEXT_SESSION_PROMPT.md").read_text()
    assert "confirmed by a different model (gpt-6-luna)" not in nxt          # undated alias replaced (D5)
