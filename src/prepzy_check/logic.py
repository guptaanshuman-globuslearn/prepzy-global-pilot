"""Logical reasoning items whose answers are proven by truth table.

Conditional reasoning is the backbone of LSAT Logical Reasoning and appears in GMAT Critical
Reasoning and GRE argument questions. No commercially licensed public dataset of such items
exists (ReClor, AR-LSAT and LogiQA are research-only or built from official exams), so these
items are original: wording and scenarios are written here (logic_scenes.py), the logical
structure is generic.

Eight generators, four skills (every skill has at least two generators, so the learning loop's
transfer step, docs/25, has a genuinely different kind of question to serve):

  conditional_reasoning    cond      modus tollens, affirm/deny branches, exclusion, "only if"
                                     premises, could-be-true
                           chain     chains of 3 or 4 conditionals: forward, backward, middle
                                     fact, could-be-true
  conditional_translation  trans     "only if", "if" reversed, "unless" (both orders), All / No /
                                     Only, "not both" -> if-then form
                           equiv     which statement is logically equivalent (contrapositive)
  necessary_sufficient     nsid      identify the necessary / sufficient condition
                           nsrel     describe the relationship (necessary, sufficient, both)
  argument_form            flaw      name the formal fallacy an argument commits
                           parallel  pick the argument with the same logical form

How a key is decided (code, never typed):
  * Premises and options are propositional formulas over up to five atoms.
  * The key is the option entailed by the premises (or equivalent to the stem, or the one
    consistent option) over ALL truth assignments, and exactly one option may qualify.
  * Every wrong option that carries a label is classified by structure (classify_inference,
    argument_family, the error definitions of each translation). The label is accepted only if
    the classifier returns exactly that error and no other. Wrong options that match no named
    error carry no label; they are still proven wrong.
  * Each item stores its formulas in `logic`; reverify(item) re-proves the key and every label
    from the stored item alone (tests do this over thousands of generated items).

Argument-structure questions about real prose (assumption, strengthen, weaken, flaw in an
informal argument) cannot be proven by code; they need human-written, human-reviewed items
(docs/26).
"""

from __future__ import annotations

import itertools
import random
from typing import Any, Callable

from prepzy_check import misconceptions as mc
from prepzy_check.logic_scenes import CATEGORIES, SCENES, Category, Scene

Formula = Callable[[dict], bool]          # legacy callable form used by entails()

# ---------------------------------------------------------------------- misconception library

AC = "lsat.affirming_consequent"
DA = "lsat.denying_antecedent"
SWAP = "lsat.necessary_sufficient_swap"
CHAIN = "lsat.broken_chain"
UNLESS = "lsat.unless_misread"
NODROP = "lsat.negation_dropped"
ILLICIT = "lsat.illicit_negation"
CONVERSE_EQ = "lsat.converse_as_equivalent"
HALF = "lsat.half_negation"
POSSIBLE = "lsat.possible_not_certain"
CONTRADICTS = "lsat.contradicts_premises"
BICOND = "lsat.biconditional_assumed"
UNLINKED = "lsat.unlinked_chain"
MISNAMED = "lsat.misnamed_flaw"

ERRORS = [
    mc.Misconception(AC, "conditional_reasoning", "concept",
                     "Affirmed the consequent",
                     "'If A then B' and B being true says nothing about A: B can happen for "
                     "other reasons.", "Only 'not B, so not A' follows",
                     ("Can the result happen without the condition?",)),
    mc.Misconception(DA, "conditional_reasoning", "concept",
                     "Denied the antecedent",
                     "'If A then B' and A being false says nothing about B.",
                     "Only 'not B, so not A' follows",
                     ("If the condition fails, is the result ruled out?",)),
    mc.Misconception(SWAP, "conditional_reasoning", "concept",
                     "Swapped necessary and sufficient",
                     "'A only if B' makes B necessary for A, not sufficient: it means if A then B.",
                     "Rewrite 'A only if B' as 'if A then B'",
                     ("Which side does 'only if' introduce?",)),
    mc.Misconception(CHAIN, "conditional_reasoning", "concept",
                     "Ran a chain of conditionals backwards",
                     "A chain 'A→B, B→C' only runs forward, or backward through negations "
                     "(not C → not B → not A).", "Follow the arrows, or negate and reverse",
                     ("Which direction do the arrows point?",)),
    mc.Misconception(UNLESS, "conditional_translation", "concept",
                     "Misread 'unless'",
                     "'A unless B' says that if B does not happen, A does. It does not say that "
                     "A and B exclude each other, and it does not say that A needs B.",
                     "Replace 'unless B' by 'if not B': 'A unless B' means if not B, then A",
                     ("What must be true for the 'unless' exception NOT to apply?",
                      "Rewrite 'unless B' as 'if not B' before anything else.")),
    mc.Misconception(NODROP, "conditional_translation", "concept",
                     "Dropped the negation in 'No X are Y'",
                     "'No X are Y' says that being X rules out being Y; the translation lost "
                     "the 'not'.", "'No X are Y' means: if X, then not Y (and if Y, then not X)",
                     ("If something is X, may it also be Y?",)),
    mc.Misconception(ILLICIT, "conditional_translation", "concept",
                     "Negated a conjunction illicitly",
                     "'Not both A and B' only rules out the combination. It does not say that "
                     "either one is false, still less that both are.",
                     "'Not both A and B' means at least one is false: if A, then not B",
                     ("If A is true, what is left for B?",
                      "Is 'not both' the same as 'neither'?")),
    mc.Misconception(CONVERSE_EQ, "conditional_translation", "concept",
                     "Treated the converse as equivalent",
                     "Reversing 'if A then B' into 'if B then A' (or negating both parts without "
                     "reversing them) gives a different statement, not an equivalent one.",
                     "The equivalent form negates both parts AND reverses them: if not B, then "
                     "not A",
                     ("Does 'B' alone guarantee 'A'?", "Negate both parts, then swap them.")),
    mc.Misconception(HALF, "conditional_translation", "concept",
                     "Negated only one side of the conditional",
                     "Negating just one part of a conditional changes its meaning; the "
                     "equivalent form negates both parts and swaps them.",
                     "Contrapositive of 'if A then B': if not B, then not A",
                     ("Which parts did you negate? Should it be both?",)),
    mc.Misconception(POSSIBLE, "conditional_reasoning", "strategy",
                     "Chose a statement that is only possible",
                     "That statement is consistent with the premises but not forced by them. "
                     "'Must be true' needs it to hold in every case the premises allow.",
                     "Test: can the statement be false while every premise stays true? If yes, "
                     "it is not a 'must'",
                     ("Can you build a case where this is false and all premises hold?",)),
    mc.Misconception(CONTRADICTS, "conditional_reasoning", "misread",
                     "Chose a statement the premises rule out",
                     "That statement cannot be true together with the premises.",
                     "Check each option against the premises first, and discard any that clash",
                     ("Which premise does this option break?",)),
    mc.Misconception(BICOND, "necessary_sufficient", "concept",
                     "Assumed the condition works both ways",
                     "'If A then B' does not give 'if B then A': B is needed for A without "
                     "being enough for it.",
                     "Treat each direction separately; 'if A then B' says nothing about B → A",
                     ("Does the statement tell you what follows from B?",)),
    mc.Misconception(UNLINKED, "argument_form", "concept",
                     "Joined two conditionals that do not connect",
                     "Two conditionals only form a chain when the result of the first is the "
                     "condition of the second.",
                     "Check that the consequent of one link is the antecedent of the next",
                     ("Does the first result appear as the second condition?",)),
    mc.Misconception(MISNAMED, "argument_form", "concept",
                     "Named a flaw the argument does not commit",
                     "That describes a different fallacy: check which way the conditional was "
                     "used and what the argument concluded.",
                     "Write the argument as arrows and compare its conclusion with what the "
                     "arrows allow (the contrapositive)",
                     ("Write the premises as arrows. Which way does the conclusion point?",)),
]
for _m in ERRORS:
    mc.LIBRARY.setdefault(_m.id, _m)
mc.STAGE.update({SWAP: "read", UNLESS: "read", NODROP: "formulate", ILLICIT: "formulate",
                 CONVERSE_EQ: "model", HALF: "formulate", POSSIBLE: "answer",
                 CONTRADICTS: "read", BICOND: "model", UNLINKED: "formulate", MISNAMED: "model"})

# ---------------------------------------------------------------------- formulas and truth tables
# A formula is a nested tuple:  ("lit", atom, positive) | ("not", f) | ("and"|"or"|"imp", f, g)


def L(i: int, pos: bool = True) -> tuple:
    return ("lit", i, pos)


def neg(f: tuple) -> tuple:
    if f[0] == "lit":
        return ("lit", f[1], not f[2])
    if f[0] == "not":
        return f[1]
    return ("not", f)


def imp(a: tuple, b: tuple) -> tuple:
    return ("imp", a, b)


def conj(a: tuple, b: tuple) -> tuple:
    return ("and", a, b)


def disj(a: tuple, b: tuple) -> tuple:
    return ("or", a, b)


def iff(a: tuple, b: tuple) -> tuple:
    return conj(imp(a, b), imp(b, a))


def _t(f: Any) -> tuple:
    """JSON round trip turns tuples into lists; turn them back."""
    if isinstance(f, (list, tuple)):
        return tuple(_t(x) if isinstance(x, (list, tuple)) else x for x in f)
    return f


def ev(f: tuple, env: tuple) -> bool:
    t = f[0]
    if t == "lit":
        return env[f[1]] == f[2]
    if t == "not":
        return not ev(f[1], env)
    if t == "imp":
        return (not ev(f[1], env)) or ev(f[2], env)
    if t == "and":
        return ev(f[1], env) and ev(f[2], env)
    if t == "or":
        return ev(f[1], env) or ev(f[2], env)
    raise ValueError(f"unknown connective {t!r}")


def _envs(n: int):
    return itertools.product((False, True), repeat=n)


def holds(premises: list[tuple], f: tuple, n: int) -> bool:
    """Premises entail f: no assignment makes every premise true and f false."""
    return all(ev(f, e) for e in _envs(n) if all(ev(p, e) for p in premises))


def consistent(premises: list[tuple], f: tuple, n: int) -> bool:
    return any(ev(f, e) for e in _envs(n) if all(ev(p, e) for p in premises))


def equivalent(f: tuple, g: tuple, n: int) -> bool:
    return all(ev(f, e) == ev(g, e) for e in _envs(n))


def stronger(f: tuple, g: tuple, n: int) -> bool:
    """f entails g but g does not entail f."""
    return holds([f], g, n) and not holds([g], f, n)


def entails(premises: list[Formula], conclusion: Formula, atoms: list[str]) -> bool:
    """Legacy callable-based entailment (kept for existing callers and tests)."""
    for values in itertools.product([False, True], repeat=len(atoms)):
        env = dict(zip(atoms, values))
        if all(p(env) for p in premises) and not conclusion(env):
            return False
    return True


# ---------------------------------------------------------------------- scenes and wording

N_ATOMS = 5


def _cap(s: str) -> str:
    return s[0].upper() + s[1:]


class World:
    """A scenario (or a class statement) giving each atom its words."""

    def __init__(self, scene: Scene | Category):
        self.scene = scene
        self.is_cat = isinstance(scene, Category)

    def t(self, lit: tuple, ref: bool = False) -> str:
        i, pos = lit[1], lit[2]
        if self.is_cat:
            c: Category = self.scene                                     # type: ignore[assignment]
            pred = (c.x if i == 0 else c.y)[0 if pos else 1]
            return f"{c.ref if ref else c.ind} {pred}"
        return self.scene.atoms[i][0 if pos else 1]                      # type: ignore[union-attr]

    def sentence(self, f: tuple) -> str:
        """An option or fact as a full sentence."""
        k = f[0]
        if k == "lit":
            return _cap(self.t(f)) + "."
        if k == "not":
            g = f[1]
            if g[0] == "and":
                return f"It is not the case that both {self.t(g[1])} and {self.t(g[2])}."
            raise ValueError("unrenderable negation")
        if k == "and":
            return f"{_cap(self.t(f[1]))}, and {self.t(f[2])}."
        if k == "or":
            return f"Either {self.t(f[1])} or {self.t(f[2])}."
        if k == "imp":
            return self.cond(f[1], f[2], "if_then")
        raise ValueError(k)

    def cond(self, p: tuple, q: tuple, surface: str) -> str:
        tp, tq = self.t(p), self.t(q, ref=True)
        if surface == "if_then":
            return f"If {tp}, then {tq}."
        if surface == "only_if":
            return f"{_cap(tp)} only if {tq}."
        if surface == "if_rev":
            return f"{_cap(tq)} if {tp}."
        if surface == "whenever":
            return f"Whenever {tp}, {tq}."
        if surface == "provided":
            return f"{_cap(tq)}, provided that {tp}."
        if surface == "unless":                      # p -> q  as  "Unless q, not p"
            return f"Unless {self.t(q)}, {self.t(neg(p))}."
        if surface == "unless_after":                # p -> q  as  "q unless not p"
            return f"{_cap(self.t(q))} unless {self.t(neg(p))}."
        raise ValueError(surface)


SURFACES = ("if_then", "only_if", "if_rev", "whenever", "provided", "unless")
PROP_ONLY = {"only_if", "if_rev", "whenever", "provided", "unless", "unless_after"}


def _tag(surface: str) -> str:
    return "only_if" if surface == "only_if" else "if"


def _arrow(f: tuple, letters: dict[int, str]) -> str:
    k = f[0]
    if k == "lit":
        return ("" if f[2] else "¬") + letters.get(f[1], "?")
    if k == "not":
        return "¬(" + _arrow(f[1], letters) + ")"
    sym = {"imp": "→", "and": "∧", "or": "∨"}[k]
    body = f"{_arrow(f[1], letters)} {sym} {_arrow(f[2], letters)}"
    return body if k == "imp" else f"({body})"


# ---------------------------------------------------------------------- classifiers


def _links(premises: list[tuple[tuple, str]]) -> list[tuple[tuple, tuple, str]]:
    return [(f[1], f[2], tag) for f, tag in premises
            if f[0] == "imp" and f[1][0] == "lit" and f[2][0] == "lit"]


def _facts(premises: list[tuple[tuple, str]]) -> list[tuple]:
    return [f for f, _ in premises if f[0] == "lit"]


def inference_patterns(premises: list[tuple[tuple, str]], option: tuple, n: int) -> list[str]:
    """Every named error the option commits, by structure. Empty when it matches none."""
    found: list[str] = []
    links, facts = _links(premises), _facts(premises)
    if option[0] == "lit":
        # one step against an arrow: a link p->q, the fact q, the option p
        for p, q, tag in links:
            if q in facts and option == p:
                found.append(SWAP if tag == "only_if" else AC)
        # inverse edges neg(p) => neg(q), followed from a fact (denying the antecedent)
        seen, frontier = set(), list(facts)
        while frontier:
            cur = frontier.pop()
            for p, q, _t_ in links:
                if neg(p) == cur and neg(q) not in seen:
                    seen.add(neg(q))
                    frontier.append(neg(q))
        if option in seen:
            found.append(DA)
        # converse edges q => p followed two or more steps from a fact (chain run backwards)
        depth = {f: 0 for f in facts}
        frontier = list(facts)
        while frontier:
            cur = frontier.pop(0)
            for p, q, _t_ in links:
                if q == cur and p not in depth:
                    depth[p] = depth[cur] + 1
                    frontier.append(p)
        if depth.get(option, 0) >= 2:
            found.append(CHAIN)
    return found


def classify_inference(premises: list[tuple[tuple, str]], option: tuple, n: int) -> str:
    """'KEY' when entailed; else the single named error; else CONTRADICTS / POSSIBLE;
    'AMBIGUOUS' when two named errors match (such an option is never used as a labelled trap)."""
    fs = [f for f, _ in premises]
    if holds(fs, option, n):
        return "KEY"
    pats = inference_patterns(premises, option, n)
    if len(set(pats)) > 1:
        return "AMBIGUOUS"
    if pats:
        return pats[0]
    return POSSIBLE if consistent(fs, option, n) else CONTRADICTS


# argument families (for flaw / parallel items)
FALLACY_OF = {"converse": None, "inverse": DA, "chain_back": CHAIN, "unlinked": UNLINKED,
              "illicit": ILLICIT}


def argument_family(premises: list[tuple[tuple, str]], conclusion: tuple, n: int) -> tuple[str, str]:
    """(family, tag). Valid forms: valid_mp, valid_mt, valid_chain, valid_other. Invalid forms:
    converse, inverse, chain_back, unlinked, illicit, other_invalid. `tag` is the surface of
    the link used by a converse argument ('only_if' -> swap wording, else affirming-consequent)."""
    fs = [f for f, _ in premises]
    links, facts = _links(premises), _facts(premises)
    if holds(fs, conclusion, n):
        if len(links) == 1 and len(facts) == 1 and len(fs) == 2:
            p, q, _ = links[0]
            if facts[0] == p and conclusion == q:
                return "valid_mp", "if"
            if facts[0] == neg(q) and conclusion == neg(p):
                return "valid_mt", "if"
        if len(links) == 2 and len(fs) == 2 and conclusion[0] == "imp":
            return "valid_chain", "if"
        return "valid_other", "if"
    if len(fs) == 2 and len(links) == 1 and len(facts) == 1:
        p, q, tag = links[0]
        if facts[0] == q and conclusion == p:
            return "converse", tag
        if facts[0] == neg(p) and conclusion == neg(q):
            return "inverse", "if"
    if len(fs) == 3 and len(links) == 2 and len(facts) == 1 and conclusion[0] == "lit":
        (p1, q1, t1), (p2, q2, t2) = links
        for (a, b, ta), (c, d, tb) in (((p1, q1, t1), (p2, q2, t2)), ((p2, q2, t2), (p1, q1, t1))):
            # chain a->b->c... written as a->b, b->d(=c's consequent), fact d, conclusion a
            if b == c and facts[0] == d and conclusion == a:
                return "chain_back", ta
            if b != c and facts[0] == a and conclusion == d:
                return "unlinked", "if"
    if len(fs) == 1 and fs[0][0] == "not" and fs[0][1][0] == "and" and stronger(conclusion, fs[0], n):
        return "illicit", "if"
    return "other_invalid", "if"


def fallacy_id(family: str, tag: str) -> str | None:
    if family == "converse":
        return SWAP if tag == "only_if" else AC
    return FALLACY_OF.get(family)


# ---------------------------------------------------------------------- generic assembly

def _letters_for(order: list[int]) -> dict[int, str]:
    return {a: chr(65 + k) for k, a in enumerate(order)}


def _finish(rng: random.Random, *, stem: str, prompt: str, options: list[tuple[str, str | None]],
            key_idx: int, logic: dict, solution: list[str], faster: str,
            option_logic: list[Any]) -> tuple[dict, list[tuple]]:
    """Shuffle the options, letter them, attach traps, run the self-check."""
    texts = [t for t, _ in options]
    if len(set(texts)) != len(texts):
        raise AssertionError("duplicate option text")
    order = list(range(len(options)))
    rng.shuffle(order)
    letters = "ABCDE"[:len(options)]
    choices = {letters[k]: options[i][0] for k, i in enumerate(order)}
    key = letters[order.index(key_idx)]
    traps = []
    labels: dict[str, str | None] = {}
    for k, i in enumerate(order):
        label = options[i][1]
        labels[letters[k]] = None if i == key_idx else label
        if i != key_idx and label:
            m = mc.LIBRARY[label]
            traps.append({"answer": letters[k], "error_type": m.error_type, "why": m.why,
                          "corrected_step": m.corrected_step, "trap_values": [],
                          "misconception": label})
    logic = dict(logic)
    logic["options"] = {letters[k]: option_logic[i] for k, i in enumerate(order)}
    logic["key"] = key
    logic["labels"] = labels
    item = {"question": f"{stem} {prompt}".strip(), "choices": choices, "answer": {"choice": key},
            "traps": traps, "solution": solution + [f"Answer: {key}"], "faster_method": faster,
            "verified_by": "truth table", "logic": logic}
    problems = reverify(item)
    if problems:
        raise AssertionError("; ".join(problems))
    cases = [("clean", [f"Answer: {key}"], None, None)]
    cases += [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in traps]
    return item, cases


MUST = "If the statements above are true, which one of the following must also be true?"
COULD = "If the statements above are true, which one of the following could be true?"


def _candidates(atoms: list[int]) -> list[tuple]:
    """Literals, pairs joined by 'and' / 'or' over distinct atoms (each pair once)."""
    out: list[tuple] = []
    for i in atoms:
        out += [L(i, True), L(i, False)]
    for i, j in itertools.combinations(atoms, 2):
        for pi in (True, False):
            for pj in (True, False):
                out.append(conj(L(i, pi), L(j, pj)))
                out.append(disj(L(i, pi), L(j, pj)))
    return out


def _choose_wrong(rng: random.Random, pool: list[tuple[tuple, str]], k: int = 4
                  ) -> list[tuple[tuple, str]] | None:
    """Round-robin over labels (named fallacies first, then 'contradicts', then 'possible'),
    literals before compounds, random inside each group."""
    groups: dict[str, list[tuple[tuple, str]]] = {}
    for f, label in pool:
        groups.setdefault(label, []).append((f, label))
    for g in groups.values():
        rng.shuffle(g)
        g.sort(key=lambda x: x[0][0] != "lit")
    fallacies = [lab for lab in groups if lab not in (CONTRADICTS, POSSIBLE)]
    rng.shuffle(fallacies)
    order = fallacies + [lab for lab in (CONTRADICTS, POSSIBLE) if lab in groups]
    chosen: list[tuple[tuple, str]] = []
    while len(chosen) < k and any(groups[lab] for lab in order):
        for lab in order:
            if groups[lab] and len(chosen) < k:
                chosen.append(groups[lab].pop(0))
    return chosen if len(chosen) == k else None


def _prem_text(w: World, premises: list[tuple[tuple, str]], surfaces: list[str | None],
               facts_intro: str = "In fact, ") -> str:
    parts = []
    for (f, _tag_), surf in zip(premises, surfaces):
        if f[0] == "imp":
            parts.append(w.cond(f[1], f[2], surf or "if_then"))
        else:
            parts.append(f"{facts_intro}{w.t(f)}.")
    return " ".join(parts)


def _must_item(rng, w: World, premises, surfaces, key: tuple, used: list[int],
               letters: dict[int, str], reason: list[str], faster: str, logic_extra: dict):
    """Build a must-be-true item: key chosen by the caller, wrong options classified by code."""
    n = N_ATOMS
    fs = [f for f, _ in premises]
    if not holds(fs, key, n):
        raise AssertionError("designed key is not entailed")
    pool = []
    for c in _candidates(used):
        if c == key:
            continue
        label = classify_inference(premises, c, n)
        if label in ("KEY", "AMBIGUOUS"):
            continue
        pool.append((c, label))
    wrong = _choose_wrong(rng, pool)
    if wrong is None:
        return None
    opts = [(w.sentence(key), None)] + [(w.sentence(f), lab) for f, lab in wrong]
    option_logic = [key] + [f for f, _ in wrong]
    stem = _prem_text(w, premises, surfaces)
    arrows = "; ".join(_arrow(f, letters) for f in fs)
    sol = [f"In symbols: {arrows}.", *reason]
    return _finish(rng, stem=stem, prompt=MUST, options=opts, key_idx=0,
                   logic={"mode": "inference", "kind": "must", "n": n,
                          "premises": [[f, t] for f, t in premises], **logic_extra},
                   solution=sol, faster=faster, option_logic=option_logic)


def _could_item(rng, w: World, premises, surfaces, used: list[int], letters, reason, faster,
                logic_extra):
    n = N_ATOMS
    fs = [f for f, _ in premises]
    sat, unsat = [], []
    for c in _candidates(used):
        if holds(fs, c, n):
            continue                              # entailed: not an interesting 'could'
        (sat if consistent(fs, c, n) else unsat).append(c)
    if not sat or len(unsat) < 4:
        return None
    key = rng.choice(sat)
    wrong = rng.sample(unsat, 4)
    opts = [(w.sentence(key), None)] + [(w.sentence(f), CONTRADICTS) for f in wrong]
    stem = _prem_text(w, premises, surfaces)
    arrows = "; ".join(_arrow(f, letters) for f in fs)
    sol = [f"In symbols: {arrows}.", *reason]
    return _finish(rng, stem=stem, prompt=COULD, options=opts, key_idx=0,
                   logic={"mode": "inference", "kind": "could", "n": n,
                          "premises": [[f, t] for f, t in premises], **logic_extra},
                   solution=sol, faster=faster, option_logic=[key] + wrong)


def _world(rng: random.Random) -> World:
    return World(rng.choice(SCENES))


def _link(rng: random.Random, p: tuple, q: tuple, surfaces: tuple[str, ...] = SURFACES):
    surface = rng.choice(surfaces)
    return (imp(p, q), _tag(surface)), surface


# ---------------------------------------------------------------------- cond

# Weighted so that every named error appears often enough for the learning loop's twin step
# (learning._choose draws up to 60 candidates and needs several that carry the trap).
_COND_SHAPES = ("modus_tollens", "affirm_chain", "affirm_chain", "affirm_chain", "deny_branch",
                "deny_branch", "deny_branch", "exclusion", "only_if_fact", "only_if_fact", "could")


def build_item(rng: random.Random) -> tuple[dict, list[tuple]]:
    """conditional_reasoning / cond: one or two conditionals plus a fact (or none, for could)."""
    for _ in range(200):
        shape = rng.choice(_COND_SHAPES)
        w = _world(rng)
        a = rng.sample(range(N_ATOMS), 4)
        p, q, r, s = (L(a[0]), L(a[1]), L(a[2]), L(a[3]))
        letters = _letters_for(a)
        built = None
        if shape == "modus_tollens":
            l1, s1 = _link(rng, p, q)
            premises, surf = [l1, (neg(q), "fact")], [s1, None]
            built = _must_item(
                rng, w, premises, surf, neg(p), a[:4], letters,
                ["Modus tollens: if A then B, and B is false, so A must be false.",
                 "The other statements are either ruled out or left open by the premises."],
                "Translate to arrows; the only safe moves are forward along an arrow or "
                "backward through negations.", {"shape": shape})
        elif shape == "affirm_chain":
            l1, s1 = _link(rng, p, q)
            l2, s2 = _link(rng, q, r)
            premises, surf = [l1, l2, (q, "fact")], [s1, s2, None]
            built = _must_item(
                rng, w, premises, surf, r, a[:4], letters,
                ["B is true and B → C, so C must be true.",
                 "A may or may not be true: B can hold without A (affirming the consequent "
                 "is a fallacy)."],
                "Start from the fact and follow arrows forward only.", {"shape": shape})
        elif shape == "deny_branch":
            l1, s1 = _link(rng, p, q)
            l2, s2 = _link(rng, neg(p), r)
            premises, surf = [l1, l2, (neg(p), "fact")], [s1, s2, None]
            built = _must_item(
                rng, w, premises, surf, r, a[:4], letters,
                ["A is false, and ¬A → C, so C must be true.",
                 "B stays open: A → B says nothing once A is false (denying the antecedent "
                 "is a fallacy)."],
                "Match the fact to the front of an arrow: ¬A is the front of ¬A → C.",
                {"shape": shape})
        elif shape == "exclusion":
            l1, s1 = _link(rng, p, q)
            l2, s2 = _link(rng, r, neg(q))
            premises, surf = [l1, l2, (r, "fact")], [s1, s2, None]
            built = _must_item(
                rng, w, premises, surf, neg(p), a[:4], letters,
                ["C is true and C → ¬B, so B is false.",
                 "A → B with B false gives ¬A (modus tollens), so A must be false."],
                "Chase the fact forward, then use the contrapositive of the other arrow.",
                {"shape": shape})
        elif shape == "only_if_fact":
            tag_surface = "only_if"
            l1 = (imp(p, q), "only_if")
            l2 = (imp(q, r), "only_if")
            premises, surf = [l1, l2, (q, "fact")], [tag_surface, tag_surface, None]
            built = _must_item(
                rng, w, premises, surf, r, a[:4], letters,
                ["'B only if C' means B → C, and B is true, so C must be true.",
                 "'A only if B' makes B necessary for A, not sufficient: A stays open."],
                "Rewrite every 'only if' as an arrow pointing away from the 'only if' clause "
                "side: X only if Y is X → Y.", {"shape": shape})
        else:
            l1, s1 = _link(rng, p, q)
            l2, s2 = _link(rng, q, neg(r))
            fact = rng.choice([p, r, neg(q)])
            premises, surf = [l1, l2, (fact, "fact")], [s1, s2, None]
            built = _could_item(
                rng, w, premises, surf, a[:4], letters,
                ["Only one option breaks none of the arrows: the other four each make an "
                 "arrow's front true and its end false (or contradict a chain of arrows)."],
                "Check each option against every arrow; the one that survives is the answer.",
                {"shape": shape})
        if built is not None:
            return built
    raise AssertionError("cond: no valid configuration")


# ---------------------------------------------------------------------- chain

def build_chain(rng: random.Random) -> tuple[dict, list[tuple]]:
    """conditional_reasoning / chain: 3 or 4 conditionals in a chain, with a fact."""
    for _ in range(300):
        k = rng.choice([3, 4])                         # number of conditionals
        w = _world(rng)
        atoms = rng.sample(range(N_ATOMS), k + 1)
        lits = [L(a, rng.random() < 0.7) for a in atoms]
        kind = rng.choices(["must", "could"], weights=[7, 3])[0]
        fact_type = rng.choice(["start", "end_neg", "mid", "mid", "mid"] if kind == "must"
                               else ["start", "end_neg", "mid", "end"])
        mid = rng.randint(2, k - 1)          # two links upstream: both AC and broken chain occur
        links, surfaces = [], []
        for idx, (x, y) in enumerate(zip(lits, lits[1:])):
            # the link INTO a middle fact is where 'A only if B' / 'A if B' wording matters
            into_fact = fact_type == "mid" and idx == mid - 1
            lk, sf = _link(rng, x, y, ("only_if",) if into_fact and rng.random() < 0.5
                           else SURFACES)
            links.append(lk)
            surfaces.append(sf)
        if fact_type == "start":
            fact, key = lits[0], lits[-1]
        elif fact_type == "end_neg":
            fact, key = neg(lits[-1]), neg(lits[0])
        elif fact_type == "end":
            fact, key = lits[-1], None
        else:
            fact, key = lits[mid], lits[-1]
        order = list(range(len(links)))
        rng.shuffle(order)
        premises = [links[i] for i in order] + [(fact, "fact")]
        surf = [surfaces[i] for i in order] + [None]
        letters = _letters_for(atoms)
        extra = {"shape": f"chain{k}_{fact_type}_{kind}", "links": k}
        if kind == "must":
            reason = [f"The chain is {' → '.join(_arrow(x, letters) for x in lits)}.",
                      "Follow the arrows forward from the fact (or negate and reverse from "
                      "the end): only statements downstream of a true fact, or upstream of a "
                      "false one, are forced.",
                      "Statements upstream of a true fact are not forced (that would run an "
                      "arrow backwards)."]
            built = _must_item(rng, w, premises, surf, key, atoms, letters, reason,
                               "Lay the chain out in a row; mark which end the fact sits at.",
                               extra)
        else:
            reason = [f"The chain is {' → '.join(_arrow(x, letters) for x in lits)}.",
                      "Four options each make some arrow's front true and its end false (or "
                      "contradict the fact); the remaining option breaks nothing."]
            built = _could_item(rng, w, premises, surf, atoms, letters, reason,
                                "Check each option against every arrow in the chain.", extra)
        if built is not None:
            return built
    raise AssertionError("chain: no valid configuration")


# ---------------------------------------------------------------------- trans / equiv

def _forms(p: tuple, q: tuple) -> dict[str, list[tuple]]:
    """Every standard rewrite of p -> q, by class. The first two classes are NOT equivalent to
    p -> q (checked by the caller); 'contra' is."""
    return {
        "contra": [imp(neg(q), neg(p))],
        "converse": [imp(q, p), imp(neg(p), neg(q))],
        "half": [imp(p, neg(q)), imp(q, neg(p)), imp(neg(q), p), imp(neg(p), q)],
    }


def _conditional_item(rng, w: World, stem_text: str, prompt: str, correct: tuple, key_forms,
                      wrong_forms: list[tuple[tuple, str]], surface: str, n: int,
                      error_defs: dict[str, list[tuple]], solution: list[str], faster: str,
                      mode: str, extra: dict):
    """Options are conditionals (or stronger/other statements) all in one surface."""
    key = rng.choice(key_forms)
    wrong = rng.sample(wrong_forms, 4)
    sent = (lambda f: w.cond(f[1], f[2], surface)) if all(f[0] == "imp" for f, _ in wrong) \
        and key[0] == "imp" else w.sentence
    opts = [(sent(key), None)] + [(sent(f), lab) for f, lab in wrong]
    return _finish(rng, stem=stem_text, prompt=prompt, options=opts, key_idx=0,
                   logic={"mode": mode, "n": n, "stem": stem_text, "correct": correct,
                          "error_defs": error_defs, **extra},
                   solution=solution, faster=faster,
                   option_logic=[key] + [f for f, _ in wrong])


TRANS_PROMPT = "Which one of the following most accurately expresses the statement above in " \
               "if-then form?"
EQUIV_PROMPT = "Which one of the following is logically equivalent to the statement above?"

_TRANS_SHAPES = ("only_if", "if_rev", "provided", "unless_before", "unless_before",
                 "unless_after", "unless_after", "all_class", "no_class", "no_class", "no_class",
                 "no_class", "only_class", "not_both", "not_both", "not_both", "not_both")


def build_trans(rng: random.Random) -> tuple[dict, list[tuple]]:
    """conditional_translation / trans: a statement in 'only if' / 'unless' / class / 'not both'
    wording, to be put in if-then form."""
    shape = rng.choice(_TRANS_SHAPES)
    n = N_ATOMS
    if shape in ("all_class", "no_class", "only_class"):
        c = rng.choice(CATEGORIES)
        w = World(c)
        X, Y = L(0), L(1)
        if shape == "all_class":
            p, q, text = X, Y, f"All {c.x_pl} are {c.y_pl}."
            half_label = HALF
        elif shape == "no_class":
            p, q, text = X, neg(Y), f"No {c.x_pl} are {c.y_pl}."
            half_label = NODROP
        else:
            p, q, text = Y, X, f"Only {c.x_pl} are {c.y_pl}."
            half_label = HALF
        f = _forms(p, q)
        correct = imp(p, q)
        wrong = [(x, SWAP) for x in f["converse"]] + [(x, half_label) for x in f["half"]]
        defs = {SWAP: f["converse"], half_label: f["half"]}
        keys = [imp(p, q), *f["contra"]]
        letters = {0: "X", 1: "Y"}
        sol = [f"Read the statement as a rule about one arbitrary individual: {_arrow(correct, letters)} "
               "(X = the first class, Y = the second).",
               {"all_class": "'All X are Y' means: if X, then Y (and, contrapositively, if not Y, "
                             "then not X).",
                "no_class": "'No X are Y' means: if X, then not Y (equivalently, if Y, then not X).",
                "only_class": "'Only X are Y' means: if Y, then X (being Y requires being X), "
                              "not the other way round."}[shape]]
        item, cases = _conditional_item(
            rng, w, text, TRANS_PROMPT, correct, keys, wrong, "if_then", n, defs, sol,
            "Pick a typical member of the first class and ask what the statement forces.",
            "translate", {"shape": shape, "equivalent_options": True})
        return item, cases
    w = _world(rng)
    a = rng.sample(range(N_ATOMS), 2)
    P, Q = L(a[0]), L(a[1])
    letters = _letters_for(a)
    if shape == "not_both":
        text = f"It is not the case that both {w.t(P)} and {w.t(Q)}."
        correct = neg(conj(P, Q))
        keys = [imp(P, neg(Q)), imp(Q, neg(P)), disj(neg(P), neg(Q))]
        strong = [conj(neg(P), neg(Q)), neg(P), neg(Q), conj(P, neg(Q)), conj(neg(P), Q)]
        wrong = [(x, ILLICIT) for x in strong]
        defs = {ILLICIT: ["stronger"]}
        sol = ["'Not both A and B' only rules out the combination: at least one of them is false.",
               "It is equivalent to 'if A, then not B' (and to 'if B, then not A'). Each wrong "
               "option claims more than that (for example 'neither')."]
        return _conditional_item(
            rng, w, text, TRANS_PROMPT, correct, keys, wrong, "if_then", n, defs, sol,
            "Ask: what does the statement still allow? Anything an option forbids that the "
            "statement allows is too strong.", "translate", {"shape": shape,
                                                            "equivalent_options": True})
    if shape == "unless_before":
        # Unless Q, not P   ==   P -> Q
        p, q = P, Q
        text = w.cond(p, q, "unless")
        label_c = label_h = UNLESS
    elif shape == "unless_after":
        # P unless Q  ==  not Q -> P
        p, q = neg(Q), P
        text = w.cond(p, q, "unless_after")
        label_c = label_h = UNLESS
    elif shape == "only_if":
        p, q = P, Q
        text = w.cond(p, q, "only_if")
        label_c, label_h = SWAP, HALF
    elif shape == "if_rev":
        p, q = Q, P                                   # "P if Q"  ==  Q -> P
        text = w.cond(p, q, "if_rev")
        label_c, label_h = SWAP, HALF
    else:
        p, q = Q, P                                   # "P, provided that Q"  ==  Q -> P
        text = w.cond(p, q, "provided")
        label_c, label_h = SWAP, HALF
    f = _forms(p, q)
    correct = imp(p, q)
    wrong = [(x, label_c) for x in f["converse"]] + [(x, label_h) for x in f["half"]]
    defs = {label_c: f["converse"] + (f["half"] if label_c == label_h else [])}
    if label_c != label_h:
        defs[label_h] = f["half"]
    keys = [imp(p, q), *f["contra"]]
    sol = [f"In symbols the statement is {_arrow(correct, letters)}.",
           {"only_if": "'A only if B' means: if A, then B (B is necessary for A, not sufficient).",
            "if_rev": "'A if B' means: if B, then A. The 'if' clause is the sufficient condition.",
            "provided": "'A, provided that B' means: if B, then A.",
            "unless_before": "'Unless B, not A' means: if B fails, A fails; that is, if A, then B.",
            "unless_after": "'A unless B' means: if B does not happen, A does."}[shape],
           "The options that reverse the arrow, or negate only one side, say something different."]
    return _conditional_item(
        rng, w, text, TRANS_PROMPT, correct, keys, wrong, "if_then", n, defs, sol,
        "Find the sufficient condition (what comes after 'if' / 'provided that', or "
        "'not' + the 'unless' clause) and put it in front of the arrow.", "translate",
        {"shape": shape, "equivalent_options": True})


def build_equiv(rng: random.Random) -> tuple[dict, list[tuple]]:
    """conditional_translation / equiv: which statement is logically equivalent (contrapositive)."""
    n = N_ATOMS
    if rng.random() < 0.5:
        c = rng.choice(CATEGORIES)
        w = World(c)
        X, Y = L(0), L(1)
        kind = rng.choice(["all_class", "no_class"])
        p, q, text = (X, Y, f"All {c.x_pl} are {c.y_pl}.") if kind == "all_class" else \
                     (X, neg(Y), f"No {c.x_pl} are {c.y_pl}.")
        surf_stem, shape = None, kind
        surface = "if_then"
        half_label = HALF if kind == "all_class" else NODROP
    else:
        w = _world(rng)
        a = rng.sample(range(N_ATOMS), 2)
        p = L(a[0], rng.random() < 0.75)
        q = L(a[1], rng.random() < 0.75)
        surf_stem = rng.choice(SURFACES)
        text = w.cond(p, q, surf_stem)
        surface = rng.choice(["if_then", "only_if", "whenever", "unless", "provided"])
        shape, half_label = f"cond_{surf_stem}", HALF
    f = _forms(p, q)
    correct = imp(p, q)
    wrong = [(x, CONVERSE_EQ) for x in f["converse"]] + [(x, half_label) for x in f["half"]]
    defs = {CONVERSE_EQ: f["converse"], half_label: f["half"]}
    letters = {p[1]: "A", q[1]: "B"}
    if p[1] == q[1]:
        raise AssertionError("atoms must differ")
    sol = [f"In symbols the statement is {_arrow(correct, letters)}.",
           "A conditional is equivalent only to its contrapositive: negate both parts and swap "
           f"them, {_arrow(f['contra'][0], letters)}.",
           "Reversing the arrow (the converse), or negating just one part, gives a different "
           "statement."]
    return _conditional_item(
        rng, w, text, EQUIV_PROMPT, correct, f["contra"], wrong, surface, n, defs, sol,
        "Contrapositive = negate both parts and swap them.", "equiv",
        {"shape": shape, "equivalent_options": True})


# ---------------------------------------------------------------------- necessary / sufficient

def _stmt(kind: str, target: tuple, x: tuple) -> tuple:
    """'x is necessary for target' = target -> x ; 'x is sufficient for target' = x -> target."""
    return imp(target, x) if kind == "nec" else imp(x, target)


def build_nsid(rng: random.Random) -> tuple[dict, list[tuple]]:
    """necessary_sufficient / nsid: identify the necessary (or sufficient) condition."""
    n = N_ATOMS
    for _ in range(100):
        w = _world(rng)
        a = rng.sample(range(N_ATOMS), 5)
        R, P, Qq, S, T = (L(a[0], rng.random() < 0.8), L(a[1]), L(a[2], rng.random() < 0.8),
                          L(a[3]), L(a[4]))
        kind = rng.choice(["nec", "suf"])
        l1, s1 = _link(rng, R, P)
        l2, s2 = _link(rng, P, Qq)
        premises = [l1, l2]
        order = [0, 1]
        rng.shuffle(order)
        text = " ".join([w.cond(*(([R, P], [P, Qq])[i]), [s1, s2][i]) for i in order])
        if kind == "nec":
            key = Qq
            others = [(R, "swap"), (S, None), (T, None), (neg(Qq), None)]
            prompt = f"Which one of the following is a necessary condition for the claim that {w.t(P)}?"
        else:
            key = R
            others = [(Qq, "swap"), (S, None), (T, None), (neg(R), None)]
            prompt = f"Which one of the following is a sufficient condition for the claim that {w.t(P)}?"
        fs = [f for f, _ in premises]
        if not holds(fs, _stmt(kind, P, key), n):
            continue
        ok = True
        for x, lab in others:
            if holds(fs, _stmt(kind, P, x), n):
                ok = False
        if not ok:
            continue
        opts = [(_cap(w.t(key)) + ".", None)] + [
            (_cap(w.t(x)) + ".", SWAP if lab else None) for x, lab in others]
        letters = _letters_for(a)
        kl = _arrow(key, letters)
        sol = [f"In symbols: {_arrow(l1[0], letters)}; {_arrow(l2[0], letters)}.",
               (f"A necessary condition for {_arrow(P, letters)} is something it requires: "
                f"whatever follows it along the arrows. Here that is {kl}." if kind == "nec" else
                f"A sufficient condition for {_arrow(P, letters)} is something that guarantees "
                f"it: whatever leads to it along the arrows. Here that is {kl}."),
               ("The condition that LEADS to it is sufficient, not necessary." if kind == "nec"
                else "The condition that FOLLOWS from it is necessary for it, not sufficient.")]
        return _finish(rng, stem=text, prompt=prompt, options=opts, key_idx=0,
                       logic={"mode": "necsuf", "n": n, "kind": kind, "target": P,
                              "premises": [[f, t] for f, t in premises], "shape": f"nsid_{kind}"},
                       solution=sol,
                       faster="Draw the arrows: necessary = further along the arrow from the "
                              "target; sufficient = further back.",
                       option_logic=[key] + [x for x, _ in others])
    raise AssertionError("nsid: no valid configuration")


def _claim(w: World, kind: str, x: tuple, y: tuple) -> str:
    tx, ty = w.t(x), w.t(y)
    if kind == "suf":     # x sufficient for y
        return f"The fact that {tx} is sufficient to guarantee that {ty}."
    if kind == "nec":     # x necessary for y
        return f"For it to be true that {ty}, it is necessary that {tx}."
    if kind == "both":
        return f"It is true that {tx} if and only if it is true that {ty}."
    return f"The fact that {tx} does not guarantee that {ty}, and the fact that {ty} does not " \
           f"guarantee that {tx}."


def _claim_formula(kind: str, x: tuple, y: tuple) -> tuple:
    if kind == "suf":
        return imp(x, y)
    if kind == "nec":
        return imp(y, x)
    if kind == "both":
        return iff(x, y)
    return conj(neg(imp(x, y)), neg(imp(y, x)))


def build_nsrel(rng: random.Random) -> tuple[dict, list[tuple]]:
    """necessary_sufficient / nsrel: how is one condition related to the other?"""
    n = N_ATOMS
    w = _world(rng)
    a = rng.sample(range(N_ATOMS), 2)
    P, Q = L(a[0], rng.random() < 0.8), L(a[1], rng.random() < 0.8)
    l1, s1 = _link(rng, P, Q)
    key_kind = rng.choice(["suf", "nec"])
    if key_kind == "suf":
        key = ("suf", P, Q)
        wrong = [("nec", P, Q, SWAP), ("suf", Q, P, SWAP), ("both", P, Q, BICOND),
                 ("neither", P, Q, CONTRADICTS)]
    else:
        key = ("nec", Q, P)
        wrong = [("nec", P, Q, SWAP), ("suf", Q, P, SWAP), ("both", P, Q, BICOND),
                 ("neither", P, Q, CONTRADICTS)]
    prompt = "Which one of the following is most accurately supported by the statement above?"
    opts = [(_claim(w, *key), None)] + [(_claim(w, k, x, y), lab) for k, x, y, lab in wrong]
    option_logic = [_claim_formula(*key)] + [_claim_formula(k, x, y) for k, x, y, _l in wrong]
    letters = _letters_for(a)
    sol = [f"In symbols the statement is {_arrow(l1[0], letters)}.",
           "A → B means A is sufficient for B, and B is necessary for A. It does not make B "
           "sufficient for A, and it does not make the two equivalent.",
           "'Neither' is ruled out: the statement itself makes A sufficient for B."]
    return _finish(rng, stem=w.cond(P, Q, s1), prompt=prompt, options=opts,
                   key_idx=0,
                   logic={"mode": "relation", "n": n, "pair": [P, Q],
                          "premises": [[l1[0], l1[1]]], "shape": f"nsrel_{key_kind}"},
                   solution=sol,
                   faster="Sufficient = guarantees; necessary = required. 'If A then B': A "
                          "sufficient, B necessary.",
                   option_logic=option_logic)


# ---------------------------------------------------------------------- flaw / parallel

FLAW_TEXT = {
    "converse_if": "treats the result having occurred as proof that its condition occurred",
    "converse_only_if": "treats a condition that is merely necessary as if it were enough to "
                        "guarantee the outcome",
    "inverse": "assumes that because the condition did not occur, the result cannot occur either",
    "chain_back": "reads a chain of conditionals backward, inferring the first event from the last",
    "unlinked": "joins two conditionals as if the result of the first were the condition of the "
                "second",
    "illicit": "takes the denial that two things both hold to mean that neither holds",
}
FLAW_FAMILIES = ("converse", "inverse", "chain_back", "unlinked", "illicit")


def _flaw_key(family: str, tag: str) -> str:
    return FLAW_TEXT["converse_only_if" if (family == "converse" and tag == "only_if")
                     else "converse_if" if family == "converse" else family]


def make_argument(rng: random.Random, w: World, family: str, tag_hint: str | None = None
                  ) -> dict:
    """An argument of the given family over fresh atoms of w: premises (formula, tag) + conclusion."""
    a = rng.sample(range(N_ATOMS), 4)
    P, Q, R, S = (L(a[0], rng.random() < 0.8), L(a[1], rng.random() < 0.8),
                  L(a[2], rng.random() < 0.8), L(a[3]))
    if tag_hint is None:
        tag_hint = "only_if" if rng.random() < 0.5 else "if"     # both wordings of the converse
    surfaces = ("only_if",) if tag_hint == "only_if" else tuple(s for s in SURFACES
                                                               if s != "only_if")
    if family == "valid_mp":
        l, s = _link(rng, P, Q)
        return {"premises": [l, (P, "fact")], "surfaces": [s, None], "conclusion": Q}
    if family == "valid_mt":
        l, s = _link(rng, P, Q)
        return {"premises": [l, (neg(Q), "fact")], "surfaces": [s, None], "conclusion": neg(P)}
    if family == "valid_chain":
        l1, s1 = _link(rng, P, Q)
        l2, s2 = _link(rng, Q, R)
        return {"premises": [l1, l2], "surfaces": [s1, s2], "conclusion": imp(P, R)}
    if family == "converse":
        l, s = _link(rng, P, Q, surfaces)
        return {"premises": [l, (Q, "fact")], "surfaces": [s, None], "conclusion": P}
    if family == "inverse":
        l, s = _link(rng, P, Q)
        return {"premises": [l, (neg(P), "fact")], "surfaces": [s, None], "conclusion": neg(Q)}
    if family == "chain_back":
        l1, s1 = _link(rng, P, Q, surfaces)
        l2, s2 = _link(rng, Q, R)
        return {"premises": [l1, l2, (R, "fact")], "surfaces": [s1, s2, None], "conclusion": P}
    if family == "unlinked":
        l1, s1 = _link(rng, P, Q)
        l2, s2 = _link(rng, R, S)
        return {"premises": [l1, l2, (P, "fact")], "surfaces": [s1, s2, None], "conclusion": S}
    if family == "illicit":
        return {"premises": [(neg(conj(P, Q)), "fact")], "surfaces": [None], "conclusion":
                conj(neg(P), neg(Q))}
    raise ValueError(family)


def _argument_text(w: World, arg: dict) -> str:
    parts = []
    for (f, _t_), surf in zip(arg["premises"], arg["surfaces"]):
        if f[0] == "imp":
            parts.append(w.cond(f[1], f[2], surf))
        elif f[0] == "lit":
            parts.append(f"{_cap(w.t(f))}.")
        else:
            parts.append(w.sentence(f))
    concl = arg["conclusion"]
    if concl[0] == "imp":
        tail = f"if {w.t(concl[1])}, then {w.t(concl[2], ref=True)}"
    elif concl[0] == "and":
        tail = f"{w.t(concl[1])}, and {w.t(concl[2])}"
    else:
        tail = w.t(concl)
    return " ".join(parts) + f" Therefore, {tail}."


def build_flaw(rng: random.Random) -> tuple[dict, list[tuple]]:
    """argument_form / flaw: name the formal fallacy."""
    n = N_ATOMS
    family = rng.choice(FLAW_FAMILIES)
    w = _world(rng)
    arg = make_argument(rng, w, family)
    prem = [(f, t) for f, t in arg["premises"]]
    fam, tag = argument_family(prem, arg["conclusion"], n)
    if fam != family:
        raise AssertionError(f"argument built as {family} classified {fam}")
    texts = {f: _flaw_key(f, tag if f == "converse" else "if") for f in FLAW_FAMILIES}
    opts = [(texts[family], None)]
    option_logic = [{"family": family, "tag": tag}]
    for f in FLAW_FAMILIES:
        if f != family:
            opts.append((texts[f], MISNAMED))
            option_logic.append({"family": f, "tag": tag if f == "converse" else "if"})
    sol = ["Write the premises as arrows and compare the conclusion with what the arrows allow.",
           {"converse": "The conclusion runs an arrow backwards: from 'B' it infers 'A' although "
                        "only 'A → B' was given. B could be true without A.",
            "inverse": "The argument negates the front of an arrow and concludes the back is "
                       "false too. A → B says nothing when A is false.",
            "chain_back": "The argument starts at the end of the chain and concludes the "
                          "beginning. Chains only run forward (or backward through negations).",
            "unlinked": "The two conditionals do not connect: the result of the first is not "
                        "the condition of the second, so no chain is formed.",
            "illicit": "'Not both' rules out only the combination. Concluding 'neither' "
                       "claims more than the premise says."}[family],
           "A counterexample exists (every premise true, the conclusion false), so the argument "
           "is invalid."]
    return _finish(rng, stem=_argument_text(w, arg),
                   prompt="The reasoning in the argument above is flawed because it",
                   options=opts, key_idx=0,
                   logic={"mode": "flaw", "n": n,
                          "argument": {"premises": [[f, t] for f, t in prem],
                                       "conclusion": arg["conclusion"]},
                          "shape": f"flaw_{family}"},
                   solution=sol,
                   faster="Reduce it to arrows: which way does the conclusion point relative to "
                          "the given arrow?",
                   option_logic=option_logic)


PARALLEL_FAMILIES = ("valid_mp", "valid_mt", "valid_chain", "converse", "inverse", "chain_back",
                     "unlinked", "illicit")


def build_parallel(rng: random.Random) -> tuple[dict, list[tuple]]:
    """argument_form / parallel: which argument has the same logical form?"""
    n = N_ATOMS
    family = rng.choice(PARALLEL_FAMILIES)
    others = rng.sample([f for f in PARALLEL_FAMILIES if f != family], 4)
    scenes = rng.sample(list(SCENES), 6)
    stem_w, opt_ws = World(scenes[0]), [World(s) for s in scenes[1:]]
    stem_arg = make_argument(rng, stem_w, family)
    args = [make_argument(rng, opt_ws[0], family)] + [
        make_argument(rng, opt_ws[i + 1], f) for i, f in enumerate(others)]
    fams = [family] + others
    stem_fam, stem_tag = argument_family([(f, t) for f, t in stem_arg["premises"]],
                                         stem_arg["conclusion"], n)
    opts, option_logic = [], []
    for k, (arg, f) in enumerate(zip(args, fams)):
        prem = [(x, t) for x, t in arg["premises"]]
        got, tag = argument_family(prem, arg["conclusion"], n)
        if got != f:
            raise AssertionError(f"argument built as {f} classified {got}")
        label = None if k == 0 else fallacy_id(got, tag)
        opts.append((_argument_text(opt_ws[k], arg), label))
        option_logic.append({"premises": [[x, t] for x, t in prem], "conclusion": arg["conclusion"]})
    sol = ["Reduce each argument to its skeleton and compare it with the skeleton of the "
           "argument above.",
           {"valid_mp": "Skeleton: if A then B; A; so B (affirming the antecedent, valid).",
            "valid_mt": "Skeleton: if A then B; not B; so not A (modus tollens, valid).",
            "valid_chain": "Skeleton: if A then B; if B then C; so if A then C (valid chain).",
            "converse": "Skeleton: if A then B; B; so A (the converse is assumed, invalid).",
            "inverse": "Skeleton: if A then B; not A; so not B (denying the antecedent, invalid).",
            "chain_back": "Skeleton: if A then B; if B then C; C; so A (chain run backwards, "
                          "invalid).",
            "unlinked": "Skeleton: if A then B; if C then D; A; so D (the links do not connect, "
                        "invalid).",
            "illicit": "Skeleton: not both A and B; so neither (the negation is over-strong, "
                       "invalid)."}[family],
           "Each wrong option has a different skeleton."]
    return _finish(rng, stem=_argument_text(stem_w, stem_arg),
                   prompt="Which one of the following arguments is most similar in its pattern "
                          "of reasoning to the argument above?",
                   options=opts, key_idx=0,
                   logic={"mode": "parallel", "n": n,
                          "stem": {"premises": [[f, t] for f, t in stem_arg["premises"]],
                                   "conclusion": stem_arg["conclusion"]},
                          "shape": f"parallel_{family}"},
                   solution=sol,
                   faster="Strip the content, keep the logical skeleton, and match skeletons.",
                   option_logic=option_logic)


# ---------------------------------------------------------------------- independent re-proof

def reverify(item: dict) -> list[str]:
    """Re-prove an item from its stored formulas alone. Returns the problems found (empty list
    means: key proven, every other option proven wrong, every label proven)."""
    problems: list[str] = []
    lg = item.get("logic")
    if not lg:
        return ["no logic block"]
    n, key, labels = lg["n"], lg["key"], lg["labels"]
    opts = lg["options"]
    mode = lg["mode"]
    if set(opts) != set(item["choices"]) or key not in opts:
        return ["options and choices differ"]
    if item["answer"] != {"choice": key}:
        problems.append("stored answer differs from the proven key")
    trap_by_letter = {t["answer"]: t["misconception"] for t in item.get("traps", [])}
    if trap_by_letter != {k: v for k, v in labels.items() if v}:
        problems.append("traps differ from the labels")

    def mark(letter: str, msg: str) -> None:
        problems.append(f"{letter}: {msg}")

    if mode == "inference":
        prem = [(_t(f), t) for f, t in lg["premises"]]
        fs = [f for f, _ in prem]
        for letter, f in opts.items():
            f = _t(f)
            if lg["kind"] == "must":
                cls = classify_inference(prem, f, n)
                if letter == key:
                    if cls != "KEY":
                        mark(letter, "key is not entailed")
                else:
                    if cls == "KEY":
                        mark(letter, "a second option is entailed")
                    if labels[letter] and cls != labels[letter]:
                        mark(letter, f"labelled {labels[letter]} but classified {cls}")
            else:
                if letter == key:
                    if not consistent(fs, f, n):
                        mark(letter, "key is not consistent with the premises")
                else:
                    if consistent(fs, f, n):
                        mark(letter, "a second option could be true")
                    if labels[letter] != CONTRADICTS:
                        mark(letter, "distractor of a could-be-true item must be CONTRADICTS")
    elif mode in ("translate", "equiv"):
        correct = _t(lg["correct"])
        defs = {k: [_t(x) if x != "stronger" else x for x in v]
                for k, v in lg["error_defs"].items()}
        for letter, f in opts.items():
            f = _t(f)
            eq = equivalent(f, correct, n)
            if letter == key:
                if not eq:
                    mark(letter, "key is not equivalent to the statement")
                continue
            if eq:
                mark(letter, "a wrong option is equivalent to the statement")
            lab = labels[letter]
            if lab:
                matched = [e for e, forms in defs.items()
                           if any((stronger(f, correct, n) if x == "stronger"
                                   else equivalent(f, x, n)) for x in forms)]
                if matched != [lab]:
                    mark(letter, f"labelled {lab} but matches {matched}")
            elif any(any((stronger(f, correct, n) if x == "stronger" else equivalent(f, x, n))
                         for x in forms) for forms in defs.values()):
                mark(letter, "matches an error definition but carries no label")
    elif mode == "necsuf":
        prem = [(_t(f), t) for f, t in lg["premises"]]
        fs = [f for f, _ in prem]
        target = _t(lg["target"])
        for letter, x in opts.items():
            x = _t(x)
            here = holds(fs, _stmt(lg["kind"], target, x), n)
            other = "suf" if lg["kind"] == "nec" else "nec"
            reversed_ = holds(fs, _stmt(other, target, x), n)
            if letter == key:
                if not here:
                    mark(letter, "key condition is not entailed")
            else:
                if here:
                    mark(letter, "a wrong option is entailed")
                is_swap = reversed_ and not here
                if bool(labels[letter]) != is_swap:
                    mark(letter, "swap label does not match the swapped relation")
    elif mode == "relation":
        prem = [(_t(f), t) for f, t in lg["premises"]]
        fs = [f for f, _ in prem]
        P, Q = _t(lg["pair"][0]), _t(lg["pair"][1])
        conv, bi = imp(Q, P), iff(P, Q)
        for letter, f in opts.items():
            f = _t(f)
            ent = holds(fs, f, n)
            if letter == key:
                if not ent:
                    mark(letter, "key claim is not entailed")
                continue
            if ent:
                mark(letter, "a wrong claim is entailed")
            lab = labels[letter]
            if lab == SWAP and not equivalent(f, conv, n):
                mark(letter, "swap label but claim is not the converse")
            if lab == BICOND and not equivalent(f, bi, n):
                mark(letter, "biconditional label but claim is not P iff Q")
            if lab == CONTRADICTS and consistent(fs, f, n):
                mark(letter, "contradiction label but claim is consistent")
            if lab is None:
                mark(letter, "every wrong claim of this item must be labelled")
    elif mode == "flaw":
        a = lg["argument"]
        prem = [(_t(f), t) for f, t in a["premises"]]
        concl = _t(a["conclusion"])
        if holds([f for f, _ in prem], concl, n):
            mark(key, "the argument is valid, so it has no flaw to name")
        fam, tag = argument_family(prem, concl, n)
        for letter, o in opts.items():
            if letter == key:
                if o["family"] != fam:
                    mark(letter, f"key names {o['family']} but the argument is {fam}")
            else:
                if o["family"] == fam:
                    mark(letter, "a wrong option names the argument's real flaw")
                if labels[letter] != MISNAMED:
                    mark(letter, "wrong flaw options must carry the misnamed-flaw label")
    elif mode == "parallel":
        s = lg["stem"]
        s_fam, _ = argument_family([(_t(f), t) for f, t in s["premises"]], _t(s["conclusion"]), n)
        for letter, o in opts.items():
            prem = [(_t(f), t) for f, t in o["premises"]]
            fam, tag = argument_family(prem, _t(o["conclusion"]), n)
            if letter == key:
                if fam != s_fam:
                    mark(letter, f"key has form {fam}, the stem has form {s_fam}")
            else:
                if fam == s_fam:
                    mark(letter, "a wrong option has the stem's form")
                want = fallacy_id(fam, tag) if not fam.startswith("valid") else None
                if labels[letter] != want:
                    mark(letter, f"labelled {labels[letter]} but the argument commits {want}")
    else:
        problems.append(f"unknown mode {mode}")
    return problems
