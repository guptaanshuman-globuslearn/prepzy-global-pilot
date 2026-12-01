"""Run the app's real pipeline (ingest -> ConsensusReader(MathpixReader, model) -> pipeline lines) on a corpus,
replaying the cached API responses, and score it against ground truth."""
import json; import sys; import warnings; warnings.filterwarnings("ignore")
CORP = sys.argv[1]; sys.argv = [sys.argv[0], CORP]
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent)); from score import CACHE, CORPUS, align, key  # noqa: E402
import httpx
from engine.domain.models import ParsedWorking, Step
from engine.providers.base import UsageLog
from prepzy_check.plugins import MathpixReader
from prepzy_check.transcribe import ingest, pipeline
from prepzy_check.transcribe.consensus import ConsensusReader

class Cached:
    name = "vision_llm"
    def __init__(self): self.steps = []
    def read(self, images, q=None):
        return ParsedWorking(question_text=q, steps=[Step(**s) for s in self.steps]), UsageLog(calls=[])

current = {}
mp = MathpixReader("x", "y", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=current["mp"])))
prim = Cached(); reader = ConsensusReader(prim, mp)
manifest = json.loads((CORPUS / "manifest.json").read_text())
tot = dict(lines=0, truth=0, exact=0, accepted=0, silent=0, asked=0, asked_right=0, pages_exact=0, measured=0)
for e in manifest:
    current["mp"] = json.loads((CACHE / f"{e['image']}.mathpix_word.json").read_text())
    prim.steps = json.loads((CACHE / f"{e['image']}.luna_low.json").read_text())["steps"]
    _, pages = ingest.ingest([(CORPUS / e["image"]).read_bytes()])
    r = pipeline.read_pages(reader, pages, None, env={})[0]
    lines = [(ln["latex"], ln["state"] == "accepted") for ln in r.lines]
    tot["measured"] += sum(ln["anchor"]["kind"] == "measured" for ln in r.lines)
    tk = [key(t) for t in e["truth"]]; rk = [key(t) for t, _ in lines]; pairs = align(tk, rk)
    tot["truth"] += len(tk); tot["lines"] += len(rk); pe = len(rk) == len(tk)
    for j, (_t, acc) in enumerate(lines):
        i = pairs.get(j); ok = i is not None and rk[j] == tk[i]; pe &= ok; tot["exact"] += ok
        if acc: tot["accepted"] += 1; tot["silent"] += not ok
        else: tot["asked"] += 1; tot["asked_right"] += ok
    tot["pages_exact"] += pe
print(json.dumps(tot))
print(f"exact {tot['exact']}/{tot['truth']}  accepted {tot['accepted']}/{tot['lines']}  SILENT {tot['silent']}  asked {tot['asked']} (already right {tot['asked_right']})  measured anchors {tot['measured']}")
