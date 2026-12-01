# 06 · Models and handwriting readers

Status: current for v0.19.1. The application runs with **no model**: every verdict, key and score comes from
code. A model is optional and only reads, explains and converses.

## 0. In the deployed application

The entry point `prepzy_check.api:app` builds its providers from the environment (`engine/providers/http.py`,
`config.py`); nothing has to be written.

| Setting | Effect |
|---|---|
| `PREPZY_LLM` = `anthropic` or `openai`, with `PREPZY_LLM_MODEL` and the matching `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | Turns on photo reading, question extraction for off-bank questions, the step judge, Ask Prepzy, "ask about this question", Talk it through and (with a calibration file) English scoring. This is the master switch: without it the app is keyless |
| `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY` | Makes Mathpix the handwriting reader (`plugins.MathpixReader`) |
| CMS → AI settings (docs/48 section 9) | Chooses the provider and model per feature at run time, without a restart. Keys stay in the environment |
| `PREPZY_LLM_PRICES`, `PREPZY_AI_CATALOG` | Add prices and models to the built-in tables |
| `PREPZY_AI_TOKENS_*`, `PREPZY_AI_*_CAP_USD`, `PREPZY_AI_ALERT_PCT`, `PREPZY_ALERT_EMAIL` | Per-student token budgets, global spend caps and alerts (docs/42 section 2) |

Rules that apply to every model call (`ai_cost.py`, `ai_routing.py`): the model id must be a dated snapshot
with a price (production refuses to start otherwise); the call is metered with tokens and a code-computed
cost; a signed-in student's call is claimed against their daily and monthly token budget and re-checked for
consent; a call with no signed-in student (question generation in the CMS, the `tools benchmark` provider) is
reserved against the global daily and monthly caps before it is made. Over budget or at a cap the feature
gives its code-built answer or says AI is paused; it never guesses (docs/49 sections 2 and 3).

The rest of this page describes the plug points for someone using the checker as a library, or adding a
provider. There are three, all in `src/prepzy_check/plugins.py` and passed to `Checker(...)` or
`create_app(...)`:

| Plug point | What it does | Without it |
|---|---|---|
| `llm=` as **step judge** | Gives a view on lines the engine could not prove | Those lines stay unproven ("uncertain") |
| `llm=` as **question reader** | Transcribes a photo of the *question*, which is then searched in the cartridge | Question photos are ignored; the student picks or types the question |
| `reader=` (**PhotoReader**) | Turns photos of *working* into lines, each with a read confidence | Photo checks return HTTP 501 "plug in a reader" |

## 1. Wrap your LLM (one method)

Any object with `complete_json` works. It takes a system prompt, a user prompt and optional images,
and returns a `ModelResponse` whose `payload` is a dict parsed from the model's JSON.

```python
from engine.providers.base import ModelResponse, ModelUsage, ProviderError, extract_json

class MyLLM:
    name = "my-llm"

    def __init__(self, client, model):
        self.client, self.model = client, model

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        try:
            text = self.client.generate(            # your vendor's SDK call
                model=self.model, system=system, prompt=prompt,
                images=[(i.data, i.media_type) for i in images or []],
                max_tokens=max_tokens)
        except Exception as exc:                     # network, quota, timeout ...
            raise ProviderError(str(exc)) from exc
        return ModelResponse(payload=extract_json(text),          # tolerant JSON parse
                             usage=ModelUsage(provider=self.name, model=self.model))
```

Raise `ProviderError` on any failure. The checker then re-runs the check with proofs only, and
says so in the trace (`judge failed (...); re-checked with proofs only`). A model outage never
becomes a wrong verdict. Add retries and a fallback vendor inside your wrapper if you need them.

## 2. Plug it in

```python
from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker
from prepzy_check.plugins import VisionLLMReader

llm = MyLLM(client, "your-model")
checker = Checker(load_all("cartridges"), llm=llm, reader=VisionLLMReader(llm))

# or for the API
from prepzy_check.api import create_app
app = create_app(llm=llm, reader=VisionLLMReader(llm))
```

## 3. What each role is asked, and what is done with the answer

**Step judge.** Prompt: `engine/prompts/judge_steps.md`. It is called only when the engine
cannot settle the deciding lines. It must return one item per line:
`{"index", "correct", "uncertain", "error_type", "reason", "hint"}`. Incomplete or malformed
answers count as uncertain (`engine/pipeline/judge.py`).

*How its answer is used:* only to suggest a location (`basis="look_again"`), and only when
nothing is proven. It can never create a proof, change the final-answer comparison, or turn a
correct answer into `incorrect`. `tests/test_red_team.py` checks this with a judge that calls
everything wrong and one that calls everything right.

**Photo reader.** `VisionLLMReader` uses `engine/prompts/read_working.md`. It returns lines as
LaTeX for display, SymPy for checking, a bounding box and a `read_confidence`. Before any image
is sent, `prepare_image` validates it, rejects decompression bombs, fixes the EXIF rotation,
strips metadata and resizes it. `enhance=True` also flattens the page with OpenCV (install the
`photos` extra).

*How its answer is used:* the lines are checked like typed ones. Lines read below 0.70 that
decide the result produce `confirm_reading`: the student sees what was read and corrects it.
A misreading is never blamed on the student.

**Question reader.** It transcribes a question photo to `{"question_text"}`, which is then
searched in the cartridge. Only a cartridge match brings an answer key. The model's text never
becomes the key.

## 4. Your own OCR instead of an LLM

Implement `PhotoReader.read(images, question_text) -> (ParsedWorking, UsageLog)`. Return one
`Step` per line with `latex`, `sympy` (or `None` for words) and `read_confidence` (0 to 1). If
your OCR runs elsewhere, `TranscriptReader` shows the shape. It returns transcriptions registered
in advance, and the tests use it to simulate a low-confidence line.

## 5. Safety rules the plug-ins rely on

- Student text reaches a prompt only inside `<working>` / `<question>` blocks, which the prompts
  declare to be data. `checker.defuse` rewrites any `</working>` typed or written on the page,
  so a student cannot close the block and add instructions. Tested in `test_red_team.py`.
- The answer key, traps and solution are never in a prompt and never sent to the browser before a
  check. `/v1/cartridges/{id}/questions` returns question text and choices only (tested).
- Photos and lines of working go to the model vendor only for students who are adults or have guardian
  consent; under 13 never. Make sure the vendor terms allow it and that no data is retained or used for
  training ([09](09_LIMITATIONS.md) section 6).

## 6. Undated aliases: record what answered (Round 4)

Pin a dated model id whenever the vendor publishes one (`ai_cost.pinned_problem`). Where only an undated alias
exists (for example `gpt-6-luna`), the HTTP providers (`src/engine/providers/http.py`) copy the `model` field of
every response into `ModelUsage.resolved_model`, and the cost ledger (`ai_cost.py`, migration 0023) stores it per call
in `llm_usage.resolved_model` and as the set of ids seen per day, feature and model in `ai_spend.resolved_models`
(no student column, so it survives erasure). A provider you wrap yourself should do the same. The release check
`python -m prepzy_check.release_audit model-ids` (`release_audit.check_model_ids`) fails when one configured model
resolved to more than one id since the last release record (its `released_at`, else the record file's date): re-run
the benchmark against the new snapshot, then pin it or write a new release record, never ship the change silently.
