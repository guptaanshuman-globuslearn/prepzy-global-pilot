"""Check corrected equation labels with the app's own readers (no human): each image is read by the production
two-reader pipeline (ConsensusReader: vision model + Mathpix) and compared with the label's literal reading.

    PREPZY_LLM=... PREPZY_MATHPIX_APP_ID=... PYTHONPATH=src python scripts/dataset_eval/equations_labels.py \\
        <corrected_manifest.json> <out.json>

label_confirmed   both readers produced the label's reading (consensus agreement, same reading key)
label_disputed    both readers agree with each other on a DIFFERENT reading than the label
undecided         the readers disagree, or a reader failed
Data: 60 PNG of unknown licence (register: hw_equations_60) -- internal evaluation only, not stored here."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from prepzy_check import ai_cost
from prepzy_check.plugins import MathpixReader, VisionLLMReader
from prepzy_check.transcribe import ingest, pipeline
from prepzy_check.transcribe.consensus import ConsensusReader, reading_key


def main(manifest, out):
    m = json.loads(Path(manifest).read_text())
    llm = ai_cost.provider_from_env()
    mp = MathpixReader.from_env()
    if llm is None or mp is None:
        raise SystemExit("needs PREPZY_LLM (+ key) and the Mathpix environment variables")
    reader = ConsensusReader(VisionLLMReader(llm), mp)
    base = Path(manifest).parent

    def one(it):
        if it["usable_for"] != "recognition_eval":
            return None
        _, pages = ingest.ingest([(base / it["image"]).read_bytes()])
        try:
            r = pipeline.read_pages(reader, pages, None, env={})[0]
        except Exception as exc:
            return {"id": it["id"], "result": "undecided", "why": f"reader error {type(exc).__name__}"}
        want = reading_key(it["corrected_label"]["literal"].rstrip("= ").strip())
        lines = [ln for ln in r.lines if ln["latex"]]
        got = [reading_key(ln["latex"].rstrip("= ").strip()) for ln in lines]
        agreed = [ln for ln in lines if ln["candidates"] and len(ln["candidates"]) == 1
                  and "readers_disagree" not in ln["reasons"] and "only_one_reader_saw_this_line" not in ln["reasons"]
                  and "single_reader" not in ln["reasons"]]
        a_keys = [reading_key(ln["latex"].rstrip("= ").strip()) for ln in agreed]
        if len(lines) == 1 and a_keys and a_keys[0] == want:
            res = "label_confirmed"
        elif len(lines) == 1 and a_keys and a_keys[0] != want:
            res = "label_disputed"
        else:
            res = "undecided"
        return {"id": it["id"], "result": res, "label": it["corrected_label"]["literal"],
                "read": [ln["latex"] for ln in lines], "reasons": [ln["reasons"] for ln in lines],
                "states": [ln["state"] for ln in lines], "keys_match": [g == want for g in got]}

    with ThreadPoolExecutor(8) as pool:
        rows = [r for r in pool.map(one, m["items"]) if r]
    summary = {k: sum(1 for r in rows if r["result"] == k) for k in ("label_confirmed", "label_disputed", "undecided")}
    summary["auto_accepted_lines"] = sum(s == "accepted" for r in rows for s in r.get("states", []))
    summary["silent_alterations"] = sum(1 for r in rows for s, km in zip(r.get("states", []), r.get("keys_match", []))
                                        if s == "accepted" and not km)
    Path(out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False))
    print(json.dumps(summary))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
