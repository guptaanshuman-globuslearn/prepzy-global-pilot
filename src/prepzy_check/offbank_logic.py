"""Off-bank reader for propositional LSAT-style questions (v0.13).

A question we do not host is turned back into formulas (logic.py's tuple form) and the key is
decided by truth table, never by a model:

  must be true / could be true         the one option entailed / consistent
  if-then translation / equivalence    the one option logically equivalent to the statement
  necessary / sufficient condition     the one option X with  premises |= target -> X  (or X -> target)
  "most accurately supported" claims   the one claim entailed
  name the flaw / parallel reasoning   the argument family by logic.argument_family

Clauses are read in two ways:
  * exactly, from the scenario lexicon (logic_scenes.py: every atom is written affirmed AND
    denied, plus the class statements), so "the farmers are absent" is known to deny "the
    farmers are present";
  * generically, by undoing "is not / does not / it is not the case that" (offbank_shapes._clause).
    Two generic clauses that are secretly related ("open" / "closed") become independent atoms.

Soundness. Treating related clauses as independent only REMOVES constraints, so anything that
holds in every relaxed world (entailment, equivalence) also holds for the real question. A key
found that way is therefore safe, because a well-formed item has exactly one correct option. A
property that needs a world to EXIST (could be true, "it is possible that", argument families)
is not preserved by relaxation, so those keys are released only when every clause was read
exactly from the lexicon. Anything else abstains (REFUSE).
"""

from __future__ import annotations

import re
from typing import Any

from prepzy_check import logic as lg

REFUSE = object()

MUST_RE = re.compile(r"if the statements above are true, which (?:one )?of the following must "
                     r"(?:also )?be true\?$")
COULD_RE = re.compile(r"if the statements above are true, which (?:one )?of the following could "
                      r"be true\?$")
TRANS_RE = re.compile(r"which (?:one )?of the following most accurately expresses the statement "
                      r"above in if-then form\?$")
EQUIV_RE = re.compile(r"which (?:one )?of the following is logically equivalent to the "
                      r"statement above\?$")
NSID_RE = re.compile(r"which (?:one )?of the following is a (necessary|sufficient) condition "
                     r"for the claim that (.+)\?$")
NSREL_RE = re.compile(r"which (?:one )?of the following is most accurately supported by the "
                      r"statement above\?$")
FLAW_RE = re.compile(r"the reasoning in the argument above is flawed because it$")
PARALLEL_RE = re.compile(r"which (?:one )?of the following arguments is most similar in its "
                         r"pattern of reasoning to the argument above\?$")
PROMPTS = [("must", MUST_RE), ("could", COULD_RE), ("trans", TRANS_RE), ("equiv", EQUIV_RE),
           ("nsid", NSID_RE), ("nsrel", NSREL_RE), ("flaw", FLAW_RE), ("parallel", PARALLEL_RE)]
SKILL = {"must": "conditional_reasoning", "could": "conditional_reasoning",
         "trans": "conditional_translation", "equiv": "conditional_translation",
         "nsid": "necessary_sufficient", "nsrel": "necessary_sufficient",
         "flaw": "argument_form", "parallel": "argument_form"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().rstrip(".").strip()).lower()


def _lexicon() -> tuple[dict[str, tuple[str, bool]], dict[str, tuple[str, str]]]:
    from prepzy_check.logic_scenes import CATEGORIES, SCENES
    clauses: dict[str, tuple[str, bool]] = {}
    for scene in SCENES:
        for pos, negd in scene.atoms:
            clauses.setdefault(_norm(pos), (_norm(pos), True))
            clauses.setdefault(_norm(negd), (_norm(pos), False))
    classes: dict[str, tuple[str, str]] = {}
    for c in CATEGORIES:
        for which, pair in ((0, c.x), (1, c.y)):
            key = f"class:{c.id}:{which}"
            for who in (c.ind, c.ref):
                clauses.setdefault(_norm(f"{who} {pair[0]}"), (key, True))
                clauses.setdefault(_norm(f"{who} {pair[1]}"), (key, False))
        classes[_norm(c.x_pl)] = (f"class:{c.id}:0", "")
        classes[_norm(c.y_pl)] = (f"class:{c.id}:1", "")
    return clauses, classes


_LEX: tuple | None = None


def lexicon():
    global _LEX
    if _LEX is None:
        _LEX = _lexicon()
    return _LEX


class Reader:
    """Clause and sentence reader for one question; atoms are numbered as they appear."""

    def __init__(self) -> None:
        self.atoms: dict[str, int] = {}
        self.exact = True
        # "Unless A, B" is read as  not A -> B. Its contrapositive  not B -> A  is the same
        # statement, but argument families (converse vs inverse, ...) are defined on the
        # written arrow, so a family is accepted only if both readings agree.
        self.unless: set[tuple] = set()

    def _atom(self, key: str) -> int:
        return self.atoms.setdefault(key, len(self.atoms))

    def clause(self, text: str) -> tuple | None:
        from prepzy_check.offbank_shapes import _clause
        s = _norm(text)
        hit = lexicon()[0].get(s)
        if hit is not None:
            return lg.L(self._atom(hit[0]), hit[1])
        generic = _clause(s)
        if generic is None:
            return None
        self.exact = False
        known = lexicon()[0].get(generic[0])     # "is not not met" -> the lexicon's "is met"
        if known is not None:
            return lg.L(self._atom(known[0]), known[1] == generic[1])
        return lg.L(self._atom("gen:" + generic[0]), generic[1])

    def _split(self, s: str, sep: str) -> list[tuple[str, str]]:
        out, start = [], 0
        while (i := s.find(sep, start)) >= 0:
            out.append((s[:i], s[i + len(sep):]))
            start = i + 1
        return out

    def _unless(self, f: tuple) -> tuple[tuple, str]:
        self.unless.add(f)
        return f, "if"

    def variants(self, premises: list[tuple[tuple, str]]) -> list[list[tuple[tuple, str]]]:
        """The premises with every 'unless' arrow written either way round."""
        out: list[list[tuple[tuple, str]]] = [[]]
        for f, tag in premises:
            alts = [(f, tag)]
            if f in self.unless and f[0] == "imp":
                alts.append((lg.imp(lg.neg(f[2]), lg.neg(f[1])), tag))
            out = [o + [a] for o in out for a in alts]
        return out

    def families(self, premises: list[tuple[tuple, str]], conclusion: tuple
                 ) -> set[tuple[str, str]]:
        """logic.argument_family under every way of writing the 'unless' arrows."""
        n = len(self.atoms)
        return {lg.argument_family(v, conclusion, n) for v in self.variants(premises)}

    def family(self, premises: list[tuple[tuple, str]], conclusion: tuple
               ) -> tuple[str, str] | None:
        """logic.argument_family, only when it does not depend on how 'unless' is written."""
        got = self.families(premises, conclusion)
        return got.pop() if len(got) == 1 else None

    def conditional(self, sentence: str) -> tuple[tuple, str] | None:
        """(formula, tag) for one conditional in any surface, or None. Every way of reading
        the sentence must agree, or it is not read at all."""
        s = _norm(sentence)
        readings: list[tuple[tuple, str]] = []

        def add(a: str, b: str, build) -> None:
            ca, cb = self.clause(a), self.clause(b)
            if ca is not None and cb is not None:
                readings.append(build(ca, cb))

        if s.startswith("if "):
            for a, b in self._split(s[3:], ", then "):
                add(a, b, lambda x, y: (lg.imp(x, y), "if"))
        if s.startswith("whenever "):
            for a, b in self._split(s[9:], ", "):
                add(a, b, lambda x, y: (lg.imp(x, y), "if"))
        if s.startswith("unless "):
            for a, b in self._split(s[7:], ", "):
                add(a, b, lambda x, y: self._unless(lg.imp(lg.neg(x), y)))
        for a, b in self._split(s, " only if "):
            add(a, b, lambda x, y: (lg.imp(x, y), "only_if"))
        for a, b in self._split(s, ", provided that "):
            add(a, b, lambda x, y: (lg.imp(y, x), "if"))
        if not s.startswith(("if ", "unless ", "whenever ")):
            for a, b in self._split(s, " unless "):
                add(a, b, lambda x, y: self._unless(lg.imp(lg.neg(y), x)))
            for a, b in self._split(s, " if "):
                if not a.endswith(" only"):
                    add(a, b, lambda x, y: (lg.imp(y, x), "if"))
        m = re.fullmatch(r"(all|no|only) (.+) are (.+)", s)
        if m:
            classes = lexicon()[1]
            x, y = classes.get(m[2]), classes.get(m[3])
            if x and y and x[0].rsplit(":", 1)[0] == y[0].rsplit(":", 1)[0]:
                X, Y = lg.L(self._atom(x[0])), lg.L(self._atom(y[0]))
                readings.append({"all": (lg.imp(X, Y), "if"), "no": (lg.imp(X, lg.neg(Y)), "if"),
                                 "only": (lg.imp(Y, X), "if")}[m[1]])
        if not readings:
            return None
        first = readings[0]
        n = max(len(self.atoms), 1)
        if any(not lg.equivalent(f, first[0], n) or t != first[1] for f, t in readings):
            return None                          # two readings disagree: ambiguous sentence
        return first

    def statement(self, sentence: str) -> tuple | None:
        """Any single option or premise sentence as a formula (no tag)."""
        s = _norm(sentence)
        if s.startswith("it is not the case that both "):
            rest = s[len("it is not the case that both "):]
            got = [lg.neg(lg.conj(x, y)) for a, b in self._split(rest, " and ")
                   if (x := self.clause(a)) is not None and (y := self.clause(b)) is not None]
            return got[0] if len(got) == 1 else None
        m = re.fullmatch(r"either (.+)", s)
        if m:
            got = [lg.disj(x, y) for a, b in self._split(m[1], " or ")
                   if (x := self.clause(a)) is not None and (y := self.clause(b)) is not None]
            return got[0] if len(got) == 1 else None
        cond = self.conditional(s)
        if cond is not None:
            return cond[0]
        got = [lg.conj(x, y) for a, b in self._split(s, ", and ")
               if (x := self.clause(a)) is not None and (y := self.clause(b)) is not None]
        if len(got) == 1:
            return got[0]
        if got:
            return None
        return self.clause(s)

    def argument(self, text: str) -> tuple[list[tuple[tuple, str]], tuple] | None:
        """'premise. premise. Therefore, conclusion.' -> ([(formula, tag)], conclusion)."""
        m = re.fullmatch(r"(.+?)\s*therefore, (.+)", _norm(text))
        if not m:
            return None
        premises = []
        for sent in _sentences(m[1]):
            cond = self.conditional(sent)
            if cond is not None:
                premises.append(cond)
                continue
            f = self.statement(sent)
            if f is None:
                return None
            premises.append((f, "fact"))
        concl = self.statement(m[2])
        if concl is None or not premises:
            return None
        return premises, concl


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=\.)\s+", text.strip()) if s.strip()]


def read(stem: str, choices: dict[str, str], cartridge: Any) -> Any:
    """Decide the key of a propositional logic question, or REFUSE, or None (not this kind)."""
    text = re.sub(r"\s+", " ", stem.strip())
    low = text.lower()
    found = None
    for kind, rx in PROMPTS:
        # the prompt is the final sentence (after the statements)
        m = rx.search(low)
        if m:
            found = (kind, m)
            break
    if found is None:
        return None
    kind, m = found
    if (SKILL[kind] not in cartridge.skills or "multiple_choice_one" not in cartridge.answer_formats
            or len(choices) < 4):
        return REFUSE
    body = text[:m.start()].strip()
    r = Reader()
    try:
        out = _decide(kind, m, body, choices, r)
    except (KeyError, ValueError, IndexError, RecursionError):
        return REFUSE
    if out is None:
        return REFUSE
    key, traps, steps = out
    return key, SKILL[kind], traps, steps


def _premises(r: Reader, body: str) -> list[tuple[tuple, str]] | None:
    out = []
    for sent in _sentences(body):
        s = _norm(sent)
        if s.startswith("in fact, "):
            f = r.clause(s[9:])
            if f is None:
                return None
            out.append((f, "fact"))
            continue
        cond = r.conditional(s)
        if cond is None:
            f = r.statement(s)            # "it is not the case that both ...", etc.
            if f is None or f[0] == "lit":
                return None               # a bare clause is not a stated premise here
            out.append((f, "fact"))
            continue
        out.append(cond)
    return out or None


def _unique(letters: list[str]) -> str | None:
    return letters[0] if len(letters) == 1 else None


def _decide(kind: str, m: re.Match, body: str, choices: dict[str, str], r: Reader):
    if kind in ("must", "could"):
        prem = _premises(r, body)
        if prem is None:
            return None
        opts: dict[str, tuple[str, tuple]] = {}
        for k, v in choices.items():
            pm = re.fullmatch(r"it is possible that (.+)", _norm(v))
            f = r.clause(pm[1]) if pm else r.statement(v)
            if f is None:
                return None
            opts[k] = ("possible" if pm else "formula", f)
        n = len(r.atoms)
        if n > 10:
            return None
        fs = [f for f, _ in prem]
        if not any(all(lg.ev(f, e) for f in fs) for e in lg._envs(n)):
            return None                          # contradictory premises: everything follows
        if kind == "could":
            if not r.exact:
                return None
            key = _unique([k for k, (t, f) in opts.items() if lg.consistent(fs, f, n)])
            return (key, [], ["Only this option is consistent with every premise."]) \
                if key else None
        universal = [k for k, (t, f) in opts.items() if t == "formula" and lg.holds(fs, f, n)]
        possible = [k for k, (t, f) in opts.items() if t == "possible" and lg.consistent(fs, f, n)]
        if r.exact:
            key = _unique(universal + possible)
        elif len(universal) == 1:
            key = universal[0]                   # sound under relaxation (see module doc)
        else:
            key = None
        if key is None:
            return None
        traps = []
        for k, (t, f) in sorted(opts.items()):
            if k == key or t != "formula":
                continue
            labels = {lg.classify_inference(v, f, n) for v in r.variants(prem)}
            label = labels.pop() if len(labels) == 1 else None
            if label in (lg.AC, lg.DA, lg.SWAP, lg.CHAIN) or (
                    r.exact and label in (lg.POSSIBLE, lg.CONTRADICTS)):
                traps.append({"misconception": label, "choice": k, "params": {}})
        return key, traps, ["Premises translated to arrows; every option checked over all "
                            "truth assignments", f"Only option {key} holds in every case"]
    if kind in ("trans", "equiv"):
        sents = _sentences(body)
        if len(sents) != 1:
            return None
        stem_f = r.statement(sents[0])
        if stem_f is None or stem_f[0] == "lit":
            return None
        opts = {k: r.statement(v) for k, v in choices.items()}
        if any(f is None for f in opts.values()):
            return None
        n = len(r.atoms)
        key = _unique([k for k, f in opts.items() if lg.equivalent(f, stem_f, n)])
        return (key, [], ["Only this option is true in exactly the same cases as the "
                          "statement."]) if key else None
    if kind == "nsid":
        prem = _premises(r, body)
        target = r.clause(m[2])
        if prem is None or target is None or any(t == "fact" for _, t in prem):
            return None
        opts = {k: r.clause(v) for k, v in choices.items()}
        if any(f is None for f in opts.values()):
            return None
        n = len(r.atoms)
        fs = [f for f, _ in prem]
        nec = m[1] == "necessary"
        rel = (lambda x: lg.imp(target, x)) if nec else (lambda x: lg.imp(x, target))
        back = (lambda x: lg.imp(x, target)) if nec else (lambda x: lg.imp(target, x))
        key = _unique([k for k, x in opts.items() if lg.holds(fs, rel(x), n)])
        if key is None:
            return None
        traps = [{"misconception": lg.SWAP, "choice": k, "params": {}}
                 for k, x in sorted(opts.items()) if k != key and lg.holds(fs, back(x), n)]
        return key, traps, [f"The {m[1]} condition follows from the arrows; checked over all "
                            "truth assignments."]
    if kind == "nsrel":
        prem = _premises(r, body)
        if prem is None:
            return None
        opts = {k: _claim(r, v) for k, v in choices.items()}
        if any(f is None for f in opts.values()):
            return None
        n = len(r.atoms)
        fs = [f for f, _ in prem]
        key = _unique([k for k, f in opts.items() if lg.holds(fs, f, n)])
        return (key, [], ["Only this claim follows from the statement."]) if key else None
    if kind == "flaw":
        arg = r.argument(body)
        if arg is None or not r.exact:
            return None
        prem, concl = arg
        got = r.family(prem, concl)
        if got is None:
            return None                          # the flaw's name depends on the reading
        fam, tag = got
        if fam not in lg.FLAW_FAMILIES:
            return None
        texts = {_norm(t): t for t in lg.FLAW_TEXT.values()}
        if any(_norm(v) not in texts for v in choices.values()):
            return None                          # a flaw description we do not know
        want = _norm(lg._flaw_key(fam, tag))
        key = _unique([k for k, v in choices.items() if _norm(v) == want])
        if key is None:
            return None
        traps = [{"misconception": lg.MISNAMED, "choice": k, "params": {}}
                 for k in sorted(choices) if k != key]
        return key, traps, [f"The argument has the form '{fam}'; only option {key} names it."]
    if kind == "parallel":
        stem_arg = r.argument(body)
        if stem_arg is None or not r.exact:
            return None
        got = r.family(*stem_arg)
        if got is None:
            return None
        s_fam = got[0]
        fams = {}
        for k, v in choices.items():
            rk = Reader()
            arg = rk.argument(v)
            if arg is None or not rk.exact:
                return None
            fams[k] = {f for f, _ in rk.families(*arg)}, rk.family(*arg)
        if s_fam in ("valid_other", "other_invalid"):
            return None
        # the key must have the stem's form under every reading, every other option under none
        key = _unique([k for k, (fs_, _) in fams.items() if fs_ == {s_fam}])
        if key is None or any(s_fam in fs_ for k, (fs_, _) in fams.items() if k != key):
            return None
        traps = []
        for k, (_fs, one) in sorted(fams.items()):
            if k == key or one is None:
                continue
            f, tag = one
            label = None if f.startswith("valid") else lg.fallacy_id(f, tag)
            if label:
                traps.append({"misconception": label, "choice": k, "params": {}})
        return key, traps, [f"The argument has the form '{s_fam}'; only option {key} shares it."]
    return None


def _claim(r: Reader, text: str) -> tuple | None:
    s = _norm(text)
    m = re.fullmatch(r"the fact that (.+) is sufficient to guarantee that (.+)", s)
    if m:
        x, y = r.clause(m[1]), r.clause(m[2])
        return lg.imp(x, y) if x and y else None
    m = re.fullmatch(r"for it to be true that (.+), it is necessary that (.+)", s)
    if m:
        y, x = r.clause(m[1]), r.clause(m[2])
        return lg.imp(y, x) if x and y else None
    m = re.fullmatch(r"it is true that (.+) if and only if it is true that (.+)", s)
    if m:
        x, y = r.clause(m[1]), r.clause(m[2])
        return lg.iff(x, y) if x and y else None
    m = re.fullmatch(r"the fact that (.+) does not guarantee that (.+), and the fact that (.+) "
                     r"does not guarantee that (.+)", s)
    if m:
        x, y, y2, x2 = (r.clause(m[i]) for i in range(1, 5))
        if None in (x, y, y2, x2) or x != x2 or y != y2:
            return None
        return lg.conj(lg.neg(lg.imp(x, y)), lg.neg(lg.imp(y, x)))
    return None
