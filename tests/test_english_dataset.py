from pathlib import Path
import json
import pytest
from prepzy_english.dataset import load_gold_jsonl


def test_gold_dataset_requires_provenance(tmp_path: Path):
    p = tmp_path / "gold.jsonl"
    p.write_text(json.dumps({"case_id":"1","task":"ielts_writing_task2",
                             "response":"x","overall":6.0,"criteria":{},"source":"test"})+"\n")
    with pytest.raises(ValueError, match="missing"):
        list(load_gold_jsonl(p))


def test_gold_dataset_loads_with_provenance(tmp_path: Path):
    p = tmp_path / "gold.jsonl"
    p.write_text(json.dumps({"case_id":"1","task":"ielts_writing_task2",
                             "response":"x","overall":6.0,"criteria":{"grammar":6},
                             "source":"licensed","licence":"CC-BY-4.0"})+"\n")
    rows = list(load_gold_jsonl(p))
    assert rows[0].overall == 6.0 and rows[0].licence == "CC-BY-4.0"
