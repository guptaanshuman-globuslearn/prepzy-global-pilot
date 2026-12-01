"""LSAT prose Logical Reasoning, third batch (original, v0.17): parallel reasoning and evaluate.

Two question families that the v0.15 and v0.16 batches did not cover:

* **Parallel reasoning** ("Which one of the following arguments is most similar in its pattern of
  reasoning to the argument above?"), where the stimulus argument is *sound* (the flawed-reasoning
  variant is ``lsat.lr.parallel_flaw`` in lsat_v16_lr). Thirteen items, ids ``lsat-lr-17-pNN``.
* **Evaluate** ("Which one of the following would be most useful to know in order to evaluate the
  argument?"). Seven items, ids ``lsat-lr-17-eNN``.

How a parallel-reasoning key is decided (code, not assertion)
-------------------------------------------------------------
Every argument (the stimulus and each of the five options) is written as sentences, each tied to a
propositional formula from ``logic`` (atoms, ``imp``, ``disj``, ``conj``, ``neg``). Then:

* ``text_matches_formula`` checks that each sentence really uses the stated wording for every
  proposition and its polarity (so the prose cannot drift from the formula);
* ``form_signature`` canonicalises an argument over every renaming of its atoms, so two arguments
  have the same signature exactly when one is the other with the propositions renamed;
* the key is the one option whose signature equals the stimulus's (a proposition and its negation
  are not interchangeable, so modus tollens and modus ponens are different patterns);
* every other option must fail even a more lenient test (``logically_parallel``): no renaming of
  its propositions turns its premises and conclusion into truth-table equivalents of the
  stimulus's. This is what rules out a second defensible answer written in different words, such
  as "if A then not B; A; so not B" offered against a "not both A and B; A; so not B" argument;
* each wrong option is classified by ``logic.argument_family`` and truth table: it is either an
  *invalid look-alike* (named fallacy: converse, inverse, chain run backwards, unlinked
  conditionals, illicit negation) or a *valid argument of a different pattern*; the label the
  author wrote must equal the computed one. The key and the stimulus must be valid.

``reverify_parallel(item)`` re-proves all of it from the stored ``evidence["form"]`` alone.

How an evaluate item is checked
-------------------------------
Evaluate items store, for the key and for each distractor, the effect of each possible answer on
the conclusion (``strengthens`` / ``weakens`` / ``neutral``). The defining property is enforced in
code: the key's two answers push the conclusion in opposite directions, and no distractor's answers
do (each distractor is idle in at least one direction). The stimulus's premises and conclusion are
exact spans, as in lsat_v16_lr. This is a structural check; whether an answer really strengthens or
weakens is a human review judgement recorded in ``evidence["evaluate"]``.

All people, places and organisations are fictional and written for this bank.
"""
from __future__ import annotations

import itertools
from typing import Any

from prepzy_check import logic
from prepzy_check import misconceptions as mc
from prepzy_check.english_reading import reading_item
from prepzy_check.logic import L, conj, disj, holds, imp, neg

LR = "Logical Reasoning"
SKILL_PARALLEL = "lsat.lr.parallel"
SKILL_EVALUATE = "lsat.lr.evaluate"
LR17_SKILLS = {SKILL_PARALLEL: "LR: Parallel reasoning", SKILL_EVALUATE: "LR: Evaluate"}


# ====================================================================== form engine
def _atoms(f: tuple) -> set[int]:
    if f[0] == "lit":
        return {f[1]}
    if f[0] == "not":
        return _atoms(f[1])
    return _atoms(f[1]) | _atoms(f[2])


def _rename(f: tuple, mapping: dict[int, int]) -> tuple:
    t = f[0]
    if t == "lit":
        return ("lit", mapping[f[1]], f[2])
    if t == "not":
        return ("not", _rename(f[1], mapping))
    return (t, _rename(f[1], mapping), _rename(f[2], mapping))


def _norm(f: tuple) -> tuple:
    """Order the operands of the commutative connectives so that equal formulas compare equal."""
    t = f[0]
    if t == "lit":
        return f
    if t == "not":
        return ("not", _norm(f[1]))
    a, b = _norm(f[1]), _norm(f[2])
    if t in {"and", "or"} and repr(b) < repr(a):
        a, b = b, a
    return (t, a, b)


Argument = tuple  # (premises: list[formula], conclusion: formula)


def _atoms_of(arg: Argument) -> list[int]:
    prem, concl = arg
    out: set[int] = set(_atoms(concl))
    for p in prem:
        out |= _atoms(p)
    return sorted(out)


def form_signature(arg: Argument) -> tuple:
    """Canonical form of an argument under renaming of its propositions: premises as a set,
    commutative connectives unordered. Equal signatures mean the same pattern of reasoning (a
    proposition and its negation are NOT interchangeable, so "if A then B; not B; so not A" and
    "if A then B; A; so B" differ)."""
    prem, concl = arg
    atoms = _atoms_of(arg)
    best = None
    for perm in itertools.permutations(range(len(atoms))):
        mapping = {a: perm[i] for i, a in enumerate(atoms)}
        sig = (tuple(sorted(repr(_norm(_rename(p, mapping))) for p in prem)),
               repr(_norm(_rename(concl, mapping))))
        if best is None or sig < best:
            best = sig
    return best  # type: ignore[return-value]


def is_valid(arg: Argument) -> bool:
    prem, concl = arg
    return holds(list(prem), concl, max(_atoms_of(arg)) + 1)


def logically_parallel(stem: Argument, other: Argument) -> bool:
    """A lenient test of "the same pattern": some renaming of the other's propositions makes its
    premises (as a set) and its conclusion truth-table equivalent to the stem's. Written
    differently but equivalent, e.g. "not both A and B; A; so not B" and "if A then not B; A; so
    not B", counts as parallel. Any wrong option must fail even this test."""
    sa, oa = _atoms_of(stem), _atoms_of(other)
    if len(sa) != len(oa) or len(stem[0]) != len(other[0]):
        return False
    n = max(sa + oa) + 1
    for perm in itertools.permutations(sa):
        mapping = dict(zip(oa, perm))
        prem = [_rename(p, mapping) for p in other[0]]
        concl = _rename(other[1], mapping)
        if not logic.equivalent(concl, stem[1], n):
            continue
        for order in itertools.permutations(prem):
            if all(logic.equivalent(a, b, n) for a, b in zip(order, stem[0])):
                return True
    return False


# ---------------------------------------------------------------------- prose <-> formula
def _leaves(f: tuple, flip: bool = False) -> list[tuple[int, bool, bool]]:
    """(atom, effective polarity, under_not) for every literal of f."""
    if f[0] == "lit":
        return [(f[1], f[2] != flip, flip)]
    if f[0] == "not":
        return _leaves(f[1], not flip)
    return _leaves(f[1], flip) + _leaves(f[2], flip)


def text_matches_formula(text: str, formula: tuple, atoms: list[tuple[tuple[str, ...], tuple[str, ...]]],
                         loose: bool = False) -> bool:
    """Every proposition of the formula appears in the sentence in its stated polarity.
    ``loose`` (for "unless" and "not both" wordings) accepts either polarity's phrase."""
    t = text.casefold()
    for a, pos, under_not in _leaves(formula):
        pos_p, neg_p = (tuple(x.casefold() for x in s) for s in atoms[a])
        want = pos_p if pos else neg_p
        if loose or under_not:
            want = pos_p + neg_p
        if not any(p in t for p in want):
            return False
    return True


class Arg:
    """An argument written as sentences, each tied to a formula; the last is the conclusion."""

    def __init__(self, atoms: list, premises: list[tuple], conclusion: tuple) -> None:
        self.atoms = [(((p,) if isinstance(p, str) else tuple(p)), ((n,) if isinstance(n, str) else tuple(n)))
                      for p, n in atoms]
        self.premises = premises          # [(text, formula) | (text, formula, "loose") | (text, formula, "only_if")]
        self.conclusion = conclusion      # (text, formula)

    @property
    def text(self) -> str:
        return " ".join([p[0] for p in self.premises] + [self.conclusion[0]])

    @property
    def formal(self) -> Argument:
        return ([p[1] for p in self.premises], self.conclusion[1])

    def check_prose(self, who: str) -> None:
        for s in [*self.premises, self.conclusion]:
            loose = len(s) > 2 and s[2] == "loose"
            if not text_matches_formula(s[0], s[1], self.atoms, loose):
                raise ValueError(f"{who}: sentence does not state its formula: {s[0]!r}")
        if not self.conclusion[0].startswith(("Therefore", "So,", "Thus")):
            raise ValueError(f"{who}: the conclusion must be marked (Therefore / So, / Thus)")

    def tagged(self) -> list[tuple[tuple, str]]:
        out = []
        for s in self.premises:
            tag = "only_if" if len(s) > 2 and s[2] == "only_if" else ("fact" if s[1][0] == "lit" else "if")
            out.append((s[1], tag))
        return out


def classify(arg: Arg) -> str:
    """The family of an argument: valid_mp / valid_mt / valid_chain / valid_other, or the named
    fallacy (converse, inverse, chain_back, unlinked, illicit) or other_invalid."""
    n = max(_atoms_of(arg.formal)) + 1
    fam, _tag = logic.argument_family(arg.tagged(), arg.conclusion[1], n)
    return fam


def _fallacy_misconception(arg: Arg, family: str) -> str | None:
    tags = {t for _f, t in arg.tagged()}
    if family == "converse":
        return logic.SWAP if "only_if" in tags else logic.AC
    return logic.FALLACY_OF.get(family)


FAMILY_NAME = {"converse": "affirming the consequent", "inverse": "denying the antecedent",
               "chain_back": "a chain of conditionals run backwards", "unlinked": "unlinked conditionals",
               "illicit": "an over-strong reading of a 'not both' premise",
               "other_invalid": "an invalid pattern"}


# ====================================================================== parallel items
P = list[dict[str, Any]]
_PAR: P = []


def S(text: str, f: tuple, flag: str | None = None) -> tuple:
    return (text, f) if flag is None else (text, f, flag)


def PAR(title: str, stem: Arg, key: Arg, wrongs: list[tuple[Arg, str, str]], diff: str, why: str) -> None:
    """``wrongs`` = [(argument, expected family, note)]; the family is verified by code."""
    _PAR.append({"title": title, "stem": stem, "key": key, "wrongs": wrongs, "diff": diff, "why": why})


A0, A1, A2, A3 = L(0), L(1), L(2), L(3)
nA0, nA1, nA2, nA3 = neg(A0), neg(A1), neg(A2), neg(A3)

# ---- 1. modus tollens
PAR("Ferry and market",
    Arg([("the ferry is running", "the ferry is not running"), ("the island market is open", "the island market is closed")],
        [S("Whenever the ferry is running, the island market is open.", imp(A0, A1)),
         S("The island market is closed.", nA1)],
        S("Therefore, the ferry is not running.", nA0)),
    Arg([("the oven is hot enough", ("the oven was not hot enough", "the oven is not hot enough")),
         ("the loaves rise properly", ("the loaves did not rise properly", "the loaves do not rise properly"))],
        [S("Whenever the oven is hot enough, the loaves rise properly.", imp(A0, A1)),
         S("The loaves did not rise properly.", nA1)],
        S("Therefore, the oven was not hot enough.", nA0)),
    [(Arg([("the generator is working", "the generator is not working"), ("the freezer stays cold", "the freezer does not stay cold")],
          [S("When the generator is working, the freezer stays cold.", imp(A0, A1)),
           S("The generator is not working.", nA0)],
          S("Thus the freezer does not stay cold.", nA1)),
      "inverse",
      "This denies the generator's working and concludes the freezer will not stay cold, whereas the stimulus reasons from the missing result back to the missing condition."),
     (Arg([("the committee approves the budget", "the committee does not approve the budget"), ("the library stays open", "the library does not stay open")],
          [S("If the committee approves the budget, the library stays open.", imp(A0, A1)),
           S("The library stays open.", A1)],
          S("Therefore, the committee approves the budget.", A0)),
      "converse",
      "This reasons from the library's staying open back to the committee's approval, which is the converse of the conditional and not the move the stimulus makes."),
     (Arg([("the river rises", "the river does not rise"), ("the footbridge is closed", "the footbridge is open")],
          [S("If the river rises, the footbridge is closed.", imp(A0, A1)),
           S("The river rises.", A0)],
          S("Therefore, the footbridge is closed.", A1)),
      "valid_mp",
      "This is a sound argument, but it affirms the condition to reach the result, whereas the stimulus denies the result to reach the denial of the condition."),
     (Arg([("the lecturer arrives", "the lecturer does not arrive"), ("the room fills", "the room does not fill"), ("the doors are opened", "the doors are not opened")],
          [S("If the lecturer arrives, the room fills.", imp(A0, A1)),
           S("If the room fills, the doors are opened.", imp(A1, A2))],
          S("Therefore, if the lecturer arrives, the doors are opened.", imp(A0, A2))),
      "valid_chain",
      "This links two conditionals into a third, which is valid but has three propositions and no denied result, unlike the two-proposition stimulus.")],
    "easy", "Both reason from one conditional and the denial of its result to the denial of its condition.")

# ---- 2. hypothetical syllogism (chain)
PAR("Pool and drownings",
    Arg([("the council funds the pool", "the council does not fund the pool"), ("more children learn to swim", "fewer children learn to swim"),
         ("fewer drownings occur", "more drownings occur")],
        [S("If the council funds the pool, more children learn to swim.", imp(A0, A1)),
         S("If more children learn to swim, fewer drownings occur.", imp(A1, A2))],
        S("Therefore, whenever the council funds the pool, fewer drownings occur.", imp(A0, A2))),
    Arg([("the choir rehearses twice a week", "the choir does not rehearse twice a week"), ("its sound tightens", "its sound does not tighten"),
         ("the judges notice", "the judges do not notice")],
        [S("If the choir rehearses twice a week, its sound tightens.", imp(A0, A1)),
         S("If its sound tightens, the judges notice.", imp(A1, A2))],
        S("Therefore, whenever the choir rehearses twice a week, the judges notice.", imp(A0, A2))),
    [(Arg([("the stall opens early", "the stall does not open early"), ("shoppers arrive early", "shoppers do not arrive early"),
           ("the baker sells out", "the baker does not sell out")],
          [S("If the stall opens early, shoppers arrive early.", imp(A0, A1)),
           S("If shoppers arrive early, the baker sells out.", imp(A1, A2))],
          S("Therefore, if the baker sells out, the stall opens early.", imp(A2, A0))),
      "other_invalid",
      "This turns the chain around and concludes that selling out implies opening early, which is the converse of the stimulus's conclusion."),
     (Arg([("the dam is repaired", "the dam is not repaired"), ("the valley floods", "the valley does not flood"),
           ("the farms are lost", "the farms are not lost"), ("the town moves", "the town does not move")],
          [S("If the dam is repaired, the valley does not flood.", imp(A0, nA1)),
           S("If the farms are lost, the town moves.", imp(A2, A3))],
          S("Therefore, if the dam is repaired, the town moves.", imp(A0, A3))),
      "other_invalid",
      "The result of the first conditional here is never the condition of the second, so the two do not chain and the conclusion does not follow."),
     (Arg([("the trail is closed", "the trail is open"), ("the rangers patrol", "the rangers do not patrol")],
          [S("If the trail is closed, the rangers patrol.", imp(A0, A1)),
           S("The rangers do not patrol.", nA1)],
          S("Therefore, the trail is open.", nA0)),
      "valid_mt",
      "This is valid, but it denies a result to deny a condition and contains no second conditional to link, unlike the stimulus."),
     (Arg([("the ice is thick", "the ice is thin"), ("the skaters arrive", "the skaters do not arrive"), ("the cafe is crowded", "the cafe is quiet")],
          [S("If the ice is thick, the skaters arrive.", imp(A0, A1)),
           S("If the skaters arrive, the cafe is crowded.", imp(A1, A2)),
           S("The ice is thick.", A0)],
          S("Therefore, the cafe is crowded.", A2)),
      "valid_other",
      "This runs a chain forward from a stated fact to a plain conclusion, which is valid but ends in a fact and not in a new conditional.")],
    "medium", "Both link two conditionals whose middle term is shared and conclude a conditional from the first term to the last.")

# ---- 3. disjunctive syllogism
PAR("Late shipment",
    Arg([("the shipment arrived on Monday", "the shipment did not arrive on Monday"),
         ("the manager misreported the schedule", "the manager did not misreport the schedule")],
        [S("Either the shipment arrived on Monday or the manager misreported the schedule.", disj(A0, A1)),
         S("The shipment did not arrive on Monday.", nA0)],
        S("Therefore, the manager misreported the schedule.", A1)),
    Arg([("the heater is broken", "the heater is not broken"), ("the thermostat is set too low", "the thermostat is not set too low")],
        [S("Either the heater is broken or the thermostat is set too low.", disj(A0, A1)),
         S("The heater is not broken.", nA0)],
        S("Therefore, the thermostat is set too low.", A1)),
    [(Arg([("the battery needs replacing", "the battery does not need replacing"), ("the starter is faulty", "the starter is not faulty")],
          [S("Either the battery needs replacing or the starter is faulty.", disj(A0, A1)),
           S("The battery needs replacing.", A0)],
          S("Thus the starter is not faulty.", nA1)),
      "other_invalid",
      "This affirms one alternative and rules out the other, which assumes that only one of them can be true; the stimulus instead eliminates one alternative to establish the other."),
     (Arg([("the trail is flooded", "the trail is not flooded"), ("the bridge is out", "the bridge is not out")],
          [S("Either the trail is flooded or the bridge is out.", disj(A0, A1)),
           S("The trail is not flooded.", nA0)],
          S("Therefore, the bridge is not out.", nA1)),
      "other_invalid",
      "This eliminates one alternative and then denies the other too, so it contradicts the point of an either-or premise; the stimulus keeps the remaining alternative."),
     (Arg([("the kiln is lit", "the kiln is not lit"), ("the glaze sets", "the glaze does not set")],
          [S("If the kiln is lit, the glaze sets.", imp(A0, A1)),
           S("The kiln is lit.", A0)],
          S("Therefore, the glaze sets.", A1)),
      "valid_mp",
      "This is a sound conditional argument, but it has no either-or premise and instead affirms a condition to reach its result."),
     (Arg([("the court sits", ("the court does not sit", "the court did not sit")), ("the clerk posts a notice", ("the clerk does not post a notice", "the clerk did not post a notice"))],
          [S("If the court sits, the clerk posts a notice.", imp(A0, A1)),
           S("The clerk did not post a notice.", nA1)],
          S("Therefore, the court did not sit.", nA0)),
      "valid_mt",
      "This is sound, but it begins from a conditional and denies its result, so its pattern differs from eliminating one side of an either-or premise.")],
    "easy", "Both begin with an either-or statement, rule out one alternative and conclude the other.")

# ---- 4. conjunctive condition
PAR("Interview rule",
    Arg([("has a degree", "lacks a degree"), ("has two years of experience", "lacks two years of experience"),
         ("will interview her", "will not interview her")],
        [S("If Priya has a degree and has two years of experience, the firm will interview her.", imp(conj(A0, A1), A2)),
         S("Priya has a degree.", A0),
         S("Priya has two years of experience.", A1)],
        S("Therefore, the firm will interview her.", A2)),
    Arg([("has an essay", "lacks an essay"), ("has a reference letter", "lacks a reference letter"),
         ("will interview him", "will not interview him")],
        [S("If the entrant has an essay and has a reference letter, the panel will interview him.", imp(conj(A0, A1), A2)),
         S("Tomas has an essay.", A0),
         S("Tomas has a reference letter.", A1)],
        S("Therefore, the panel will interview him.", A2)),
    [(Arg([("has a permit", "lacks a permit"), ("has a guide", "lacks a guide"),
           ("lets her pass", "stops her")],
          [S("If the climber has a permit and has a guide, the ranger lets her pass.", imp(conj(A0, A1), A2)),
           S("The climber has a permit.", A0)],
          S("Therefore, the ranger lets her pass.", A2)),
      "other_invalid",
      "This meets only one of the two required conditions and still concludes the result, so a premise is missing that the stimulus supplies."),
     (Arg([("is stamped", "is not stamped"), ("is dated", "is not dated"),
           ("admits the holder", "refuses the holder")],
          [S("If the ticket is stamped and is dated, the guard admits the holder.", imp(conj(A0, A1), A2)),
           S("The guard admits the holder.", A2)],
          S("Therefore, the ticket is stamped and is dated.", conj(A0, A1))),
      "other_invalid",
      "This reasons from the admitted holder back to both conditions, the converse of the conditional, instead of forward from the conditions."),
     (Arg([("pays the deposit", "does not pay the deposit"), ("signs the form", "does not sign the form"),
           ("hands over the key", "withholds the key")],
          [S("If the tenant pays the deposit or signs the form, the landlord hands over the key.", imp(disj(A0, A1), A2)),
           S("The tenant pays the deposit.", A0)],
          S("Therefore, the landlord hands over the key.", A2)),
      "valid_other",
      "This is sound but one of two alternative conditions is enough here, while the stimulus requires both conditions together."),
     (Arg([("the contest is open", "the contest is closed"), ("the entry is late", "the entry is on time"),
           ("the judge accepts the entry", "the judge rejects the entry")],
          [S("If the contest is open and the entry is on time, the judge accepts the entry.", imp(conj(A0, nA1), A2)),
           S("The judge rejects the entry.", nA2),
           S("The contest is open.", A0)],
          S("Therefore, the entry is late.", A1)),
      "valid_other",
      "This is sound but works backward from a rejected entry to deny one of the conditions, a different pattern from reaching the result.")],
    "medium", "Both state that two conditions together suffice, confirm both conditions, and conclude the result.")

# ---- 5. contrapositive
PAR("Frozen pipe",
    Arg([("the pipe is frozen", "the pipe is not frozen"), ("the tap runs dry", "the tap does not run dry")],
        [S("If the pipe is frozen, the tap runs dry.", imp(A0, A1))],
        S("Therefore, if the tap does not run dry, the pipe is not frozen.", imp(nA1, nA0))),
    Arg([("the soil is waterlogged", "the soil is not waterlogged"), ("the seedlings rot", "the seedlings do not rot")],
        [S("If the soil is waterlogged, the seedlings rot.", imp(A0, A1))],
        S("Therefore, if the seedlings do not rot, the soil is not waterlogged.", imp(nA1, nA0))),
    [(Arg([("the lamp is lit", "the lamp is not lit"), ("the hall is warm", "the hall is not warm")],
          [S("If the lamp is lit, the hall is warm.", imp(A0, A1))],
          S("Therefore, if the hall is warm, the lamp is lit.", imp(A1, A0))),
      "other_invalid",
      "This reverses the conditional so that the hall's warmth implies the lamp is lit, which is the converse and not the contrapositive."),
     (Arg([("the gate is locked", "the gate is not locked"), ("the dog stays in", "the dog does not stay in")],
          [S("If the gate is locked, the dog stays in.", imp(A0, A1))],
          S("Therefore, if the gate is not locked, the dog does not stay in.", imp(nA0, nA1))),
      "other_invalid",
      "This negates both parts without reversing them, which is the inverse and does not follow from the premise."),
     (Arg([("the club votes", "the club does not vote"), ("the motion passes", "the motion fails"), ("the hall is booked", "the hall is not booked")],
          [S("If the club votes, the motion passes.", imp(A0, A1))],
          S("Therefore, if the club votes and the hall is booked, the motion passes.", imp(conj(A0, A2), A1))),
      "valid_other",
      "This is valid because adding a condition keeps the result, but it extends the premise instead of turning it around."),
     (Arg([("the printer jams", "the printer does not jam"), ("the page tears", "the page does not tear"), ("the alarm sounds", "the alarm does not sound")],
          [S("If the printer jams, the page tears and the alarm sounds.", imp(A0, conj(A1, A2)))],
          S("Therefore, if the printer jams, the page tears.", imp(A0, A1))),
      "valid_other",
      "This keeps only part of the result of the conditional, which is valid but does not reverse or negate anything as the stimulus does.")],
    "medium", "Both turn a single conditional into its contrapositive: the denied result implies the denied condition.")

# ---- 6. dilemma
PAR("Delayed or canceled",
    Arg([("the flight is delayed", "the flight is not delayed"), ("the flight is canceled", "the flight is not canceled"),
         ("the group misses the opening session", "the group makes the opening session")],
        [S("Either the flight is delayed or the flight is canceled.", disj(A0, A1)),
         S("If the flight is delayed, the group misses the opening session.", imp(A0, A2)),
         S("If the flight is canceled, the group misses the opening session.", imp(A1, A2))],
        S("Therefore, the group misses the opening session.", A2)),
    Arg([("the farm is flooded", "the farm is not flooded"), ("the farm is hit by drought", "the farm is not hit by drought"),
         ("the harvest is lost", "the harvest is saved")],
        [S("Either the farm is flooded or the farm is hit by drought.", disj(A0, A1)),
         S("If the farm is flooded, the harvest is lost.", imp(A0, A2)),
         S("If the farm is hit by drought, the harvest is lost.", imp(A1, A2))],
        S("Therefore, the harvest is lost.", A2)),
    [(Arg([("the road is closed", "the road is open"), ("the tunnel is blocked", "the tunnel is clear"), ("the convoy is late", "the convoy is on time")],
          [S("Either the road is closed or the tunnel is blocked.", disj(A0, A1)),
           S("If the road is closed, the convoy is late.", imp(A0, A2))],
          S("Therefore, the convoy is late.", A2)),
      "other_invalid",
      "This covers only the first alternative with a conditional, so the second alternative could leave the convoy on time; the stimulus covers both."),
     (Arg([("the soup is salted", "the soup is not salted"), ("the stew is salted", "the stew is not salted"), ("the cook is praised", "the cook is not praised")],
          [S("If the soup is salted, the cook is praised.", imp(A0, A2)),
           S("If the stew is salted, the cook is praised.", imp(A1, A2)),
           S("The cook is praised.", A2)],
          S("Therefore, either the soup is salted or the stew is salted.", disj(A0, A1))),
      "other_invalid",
      "This reads the result back to the two conditions, but the cook could be praised for some other reason, so the conclusion is the converse of the dilemma."),
     (Arg([("the sensor is reset", "the sensor is not reset"), ("the alarm sounds", "the alarm does not sound")],
          [S("Either the sensor is reset or the alarm sounds.", disj(A0, A1)),
           S("The sensor is not reset.", nA0)],
          S("Therefore, the alarm sounds.", A1)),
      "valid_other",
      "This eliminates one alternative to establish the other, which is valid but uses no conditional that both alternatives lead to the same result."),
     (Arg([("the senate meets", "the senate does not meet"), ("the vote is held", "the vote is not held"), ("the bill is law", "the bill is not law")],
          [S("If the senate meets, the vote is held.", imp(A0, A1)),
           S("If the vote is held, the bill is law.", imp(A1, A2)),
           S("The senate meets.", A0)],
          S("Therefore, the bill is law.", A2)),
      "valid_other",
      "This follows a chain forward from one fact, valid but without an either-or premise whose two sides both lead to the conclusion.")],
    "hard", "Both start from two exhaustive alternatives that each lead to the same result and conclude that result.")

# ---- 7. not both
PAR("Friday programme",
    Arg([("a keynote", "no keynote"),
         ("a banquet", "no banquet")],
        [S("The conference will not have both a keynote and a banquet on Friday.", neg(conj(A0, A1)), "loose"),
         S("The conference has a keynote on Friday.", A0)],
        S("Therefore, the conference has no banquet on Friday.", nA1)),
    Arg([("a concert", "no concert"),
         ("a fair", "no fair")],
        [S("The school will not hold both a concert and a fair in May.", neg(conj(A0, A1)), "loose"),
         S("The school holds a fair in May.", A1)],
        S("Therefore, the school holds no concert in May.", nA0)),
    [(Arg([("the east wing", "keeps the east wing closed"), ("the west wing", "keeps the west wing closed")],
          [S("The museum will not open both the east wing and the west wing.", neg(conj(A0, A1)), "loose"),
           S("The museum keeps the east wing closed.", nA0)],
          S("Therefore, the museum opens the west wing.", A1)),
      "other_invalid",
      "This treats a 'not both' statement as 'at least one', so closing one wing seems to force the other open; the premise only rules out both being open."),
     (Arg([("roses", "no roses"), ("tulips", "no tulips")],
          [S("The garden will not have both roses and tulips this year.", neg(conj(A0, A1)), "loose")],
          S("Therefore, the garden has no roses this year and has no tulips this year.", conj(nA0, nA1))),
      "illicit",
      "This takes 'not both' to mean 'neither', which claims far more than the single premise says."),
     (Arg([("the singer arrives", "the singer stays away"), ("the band plays", "the band stays silent"), ("the crowd cheers", "the crowd is quiet")],
          [S("If the singer arrives, the band plays.", imp(A0, A1)),
           S("If the band plays, the crowd cheers.", imp(A1, A2))],
          S("Therefore, if the singer arrives, the crowd cheers.", imp(A0, A2))),
      "valid_chain",
      "This links two conditionals into a third, which is valid but has three propositions and no 'not both' premise."),
     (Arg([("the printer is on", "the printer is off"), ("the scanner is warm", "the scanner is cold")],
          [S("If the printer is on, the scanner is warm.", imp(A0, A1)),
           S("The scanner is cold.", nA1)],
          S("Therefore, the printer is off.", nA0)),
      "valid_mt",
      "This denies the result of a conditional to deny its condition, which is valid but does not start from a 'not both' premise.")],
    "hard", "Both start from a 'not both' premise, affirm one of the two, and conclude that the other is false.")

# ---- 8. chain with modus tollens
PAR("Trail chain",
    Arg([("the creek rises", ("the creek stays low", "the creek does not rise")), ("the ford is covered", "the ford is clear"), ("the hikers turn back", ("the hikers press on", "the hikers do not turn back"))],
        [S("Whenever the creek rises, the ford is covered.", imp(A0, A1)),
         S("If the ford is covered, the hikers turn back.", imp(A1, A2)),
         S("The hikers do not turn back.", nA2)],
        S("Therefore, the creek does not rise.", nA0)),
    Arg([("the mill runs", ("the mill stands idle", "the mill does not run")), ("the weir is opened", "the weir stays shut"), ("the pond drains", ("the pond stays full", "the pond does not drain"))],
        [S("Whenever the mill runs, the weir is opened.", imp(A0, A1)),
         S("If the weir is opened, the pond drains.", imp(A1, A2)),
         S("The pond does not drain.", nA2)],
        S("Therefore, the mill does not run.", nA0)),
    [(Arg([("the bell rings", "the bell stays silent"), ("the dog barks", "the dog stays quiet"), ("the neighbor wakes", "the neighbor sleeps")],
          [S("If the bell rings, the dog barks.", imp(A0, A1)),
           S("If the dog barks, the neighbor wakes.", imp(A1, A2)),
           S("The neighbor wakes.", A2)],
          S("Therefore, the bell rings.", A0)),
      "chain_back",
      "This starts from the end of the chain and concludes its beginning, but a neighbor could wake for other reasons."),
     (Arg([("the pump starts", "the pump stays off"), ("the tank fills", "the tank stays empty"), ("the inspector signs", "the inspector refuses"), ("the plant reopens", "the plant stays closed")],
          [S("If the pump starts, the tank fills.", imp(A0, A1)),
           S("If the inspector signs, the plant reopens.", imp(A2, A3)),
           S("The pump starts.", A0)],
          S("Therefore, the plant reopens.", A3)),
      "unlinked",
      "These two conditionals share no proposition, so starting the first does not lead to the plant's result in the second."),
     (Arg([("the clerk files the claim", "the clerk does not file the claim"), ("the claim is logged", "the claim is not logged"), ("the payment is sent", "the payment is withheld")],
          [S("If the clerk files the claim, the claim is logged.", imp(A0, A1)),
           S("If the claim is logged, the payment is sent.", imp(A1, A2)),
           S("The clerk files the claim.", A0)],
          S("Therefore, the payment is sent.", A2)),
      "valid_other",
      "This moves forward along the same kind of chain from a fact to a result, which is valid but affirms the first term and does not deny the last."),
     (Arg([("the drill starts", "the drill stays off"), ("the dust rises", "the dust stays down"), ("the filter clogs", "the filter stays clear")],
          [S("If the drill starts, the dust rises.", imp(A0, A1)),
           S("If the dust rises, the filter clogs.", imp(A1, A2))],
          S("Therefore, if the drill starts, the filter clogs.", imp(A0, A2))),
      "valid_chain",
      "This joins the two conditionals into one, valid but lacking the denied final result that the stimulus uses to deny the first condition.")],
    "medium", "Both link two conditionals, deny the last result, and conclude the denial of the first condition.")

# ---- 9. biconditional
PAR("Stamped coupon",
    Arg([("is valid", "is not valid"), ("carries the store stamp", "does not carry the store stamp")],
        [S("A coupon is valid exactly when it carries the store stamp.", logic.iff(A0, A1), "loose"),
         S("This coupon does not carry the store stamp.", nA1)],
        S("Therefore, this coupon is not valid.", nA0)),
    Arg([("is eligible", "is not eligible"), ("has paid the annual fee", "has not paid the annual fee")],
        [S("A member is eligible exactly when the member has paid the annual fee.", logic.iff(A0, A1), "loose"),
         S("This member has not paid the annual fee.", nA1)],
        S("Therefore, this member is not eligible.", nA0)),
    [(Arg([("is accepted", "is not accepted"), ("is signed", "is not signed")],
          [S("If a pass is accepted, it is signed.", imp(A0, A1)),
           S("This pass is not accepted.", nA0)],
          S("Therefore, this pass is not signed.", nA1)),
      "inverse",
      "This treats a one-way conditional as if it held both ways, so being unaccepted would seem to prove it is unsigned."),
     (Arg([("is open", "is not open"), ("is sealed", "is not sealed")],
          [S("If a bid is open, it is sealed.", imp(A0, A1)),
           S("This bid is sealed.", A1)],
          S("Therefore, this bid is open.", A0)),
      "converse",
      "This reasons from the sealed bid back to its being open, using a conditional that holds in only one direction."),
     (Arg([("is complete", "is not complete"), ("is checked", "is not checked"), ("is filed", "is not filed")],
          [S("A form is complete exactly when it is checked.", logic.iff(A0, A1), "loose"),
           S("A form is checked exactly when it is filed.", logic.iff(A1, A2), "loose")],
          S("Therefore, a form is complete exactly when it is filed.", logic.iff(A0, A2), "loose")),
      "valid_other",
      "This chains two exactly-when statements into a third, valid but without any fact about a single item being denied."),
     (Arg([("is granted", "is not granted"), ("is stamped", "is not stamped")],
          [S("A visa is granted exactly when it is stamped.", logic.iff(A0, A1), "loose")],
          S("Therefore, if a visa is granted, it is stamped.", imp(A0, A1))),
      "valid_other",
      "This weakens an exactly-when statement into one direction, valid but without any individual case being denied.")],
    "hard", "Both read a two-way ('exactly when') statement, deny one side for a particular case, and deny the other side.")

# ---- 10. "only if" wording
PAR("Permit and festival",
    Arg([("the festival goes ahead", "the festival is called off"), ("the permit is approved", "the permit is refused")],
        [S("The festival goes ahead only if the permit is approved.", imp(A0, A1), "only_if"),
         S("The festival goes ahead.", A0)],
        S("Therefore, the permit is approved.", A1)),
    Arg([("the team advances", "the team is eliminated"), ("the travel budget is approved", "the travel budget is refused")],
        [S("If the team advances, the travel budget is approved.", imp(A0, A1)),
         S("The team advances.", A0)],
        S("Therefore, the travel budget is approved.", A1)),
    [(Arg([("the climb proceeds", "the climb is postponed"), ("the weather clears", "the weather stays bad")],
          [S("The climb proceeds only if the weather clears.", imp(A0, A1), "only_if"),
           S("The weather clears.", A1)],
          S("Therefore, the climb proceeds.", A0)),
      "converse",
      "This takes a necessary condition (clear weather) to be enough for the climb, the swap of 'only if' with 'if'."),
     (Arg([("the grant is awarded", "the grant is denied"), ("the lab publishes", "the lab does not publish")],
          [S("If the grant is awarded, the lab publishes.", imp(A0, A1)),
           S("The grant is denied.", nA0)],
          S("Therefore, the lab does not publish.", nA1)),
      "inverse",
      "This denies the condition and then denies the result, although the lab might publish for other reasons."),
     (Arg([("the tide is out", "the tide is in"), ("the causeway is open", "the causeway is shut")],
          [S("If the tide is out, the causeway is open.", imp(A0, A1)),
           S("The causeway is shut.", nA1)],
          S("Therefore, the tide is in.", nA0)),
      "valid_mt",
      "This is sound, but it denies a result to deny its condition and so differs from affirming a condition."),
     (Arg([("the choir sings", "the choir is silent"), ("the hall is full", "the hall is empty"), ("the ushers are busy", "the ushers are idle")],
          [S("If the choir sings, the hall is full.", imp(A0, A1)),
           S("If the hall is full, the ushers are busy.", imp(A1, A2))],
          S("Therefore, if the choir sings, the ushers are busy.", imp(A0, A2))),
      "valid_chain",
      "This links two conditionals into a third, valid but without a stated fact and with three propositions.")],
    "medium", "Both affirm the condition of a single conditional to conclude its result, one worded 'only if' and the other 'if'.")

# ---- 11. chain forward from a fact
PAR("Snow and school",
    Arg([("snow falls overnight", "no snow falls overnight"), ("the roads are icy", "the roads are clear"), ("the school opens late", "the school opens on time")],
        [S("Whenever snow falls overnight, the roads are icy.", imp(A0, A1)),
         S("If the roads are icy, the school opens late.", imp(A1, A2)),
         S("Snow falls overnight.", A0)],
        S("Therefore, the school opens late.", A2)),
    Arg([("the harvest is early", "the harvest is late"), ("the press is busy", "the press is idle"), ("the cider sells out", "the cider is left over")],
        [S("Whenever the harvest is early, the press is busy.", imp(A0, A1)),
         S("If the press is busy, the cider sells out.", imp(A1, A2)),
         S("The harvest is early.", A0)],
        S("Therefore, the cider sells out.", A2)),
    [(Arg([("the sale is announced", "the sale is not announced"), ("the shop is crowded", "the shop is quiet"), ("the stock runs low", "the stock lasts")],
          [S("If the sale is announced, the shop is crowded.", imp(A0, A1)),
           S("If the shop is crowded, the stock runs low.", imp(A1, A2)),
           S("The stock runs low.", A2)],
          S("Therefore, the sale is announced.", A0)),
      "chain_back",
      "This reads the chain from its last link back to its first, but the stock could run low for other reasons."),
     (Arg([("the lock is picked", "the lock holds"), ("the alarm trips", "the alarm stays quiet"), ("the vault is sealed", "the vault is open"), ("the guard is called", "the guard stays away")],
          [S("If the lock is picked, the alarm trips.", imp(A0, A1)),
           S("If the vault is sealed, the guard is called.", imp(A2, A3)),
           S("The lock is picked.", A0)],
          S("Therefore, the guard is called.", A3)),
      "unlinked",
      "The alarm in the first conditional never leads to the sealed vault in the second, so the chain is broken."),
     (Arg([("the dam bursts", ("the dam holds", "the dam does not burst")), ("the river floods", "the river stays in its banks"), ("the town evacuates", ("the town stays put", "the town does not evacuate"))],
          [S("If the dam bursts, the river floods.", imp(A0, A1)),
           S("If the river floods, the town evacuates.", imp(A1, A2)),
           S("The town does not evacuate.", nA2)],
          S("Therefore, the dam does not burst.", nA0)),
      "valid_other",
      "This is sound, but it denies the last result and concludes a denial, running the chain backward through negations instead of forward."),
     (Arg([("the drum is struck", "the drum is still"), ("the hall echoes", "the hall is dead")],
          [S("If the drum is struck, the hall echoes.", imp(A0, A1)),
           S("The drum is struck.", A0)],
          S("Therefore, the hall echoes.", A1)),
      "valid_mp",
      "This is sound but has only a single conditional and no second link, unlike the two-link chain of the stimulus.")],
    "medium", "Both follow two linked conditionals forward from a stated fact to a final result.")

# ---- 12. "unless"
PAR("Sensor reset",
    Arg([(("the sensor is reset", "the sensor was reset"), "the sensor is not reset"), ("the alarm sounds", ("the alarm does not sound", "the alarm did not sound"))],
        [S("Unless the sensor is reset, the alarm sounds.", imp(nA0, A1), "loose"),
         S("The alarm did not sound.", nA1)],
        S("Therefore, the sensor was reset.", A0)),
    Arg([(("the gate is locked", "the gate was locked"), "the gate is not locked"), ("the dog runs out", ("the dog stays in", "the dog did not run out"))],
        [S("Unless the gate is locked, the dog runs out.", imp(nA0, A1), "loose"),
         S("The dog did not run out.", nA1)],
        S("Therefore, the gate was locked.", A0)),
    [(Arg([("the lamp is unplugged", ("the lamp is plugged in", "the lamp was not unplugged")), ("the room is lit", "the room is dark")],
          [S("Unless the lamp is unplugged, the room is lit.", imp(nA0, A1), "loose"),
           S("The room is lit.", A1)],
          S("Therefore, the lamp was not unplugged.", nA0)),
      "converse",
      "This reasons from the lit room back to the lamp's being plugged in, but the room could be lit by other means."),
     (Arg([("the valve is closed", "the valve is open"), ("the tank overflows", ("the tank holds", "the tank does not overflow"))],
          [S("Unless the valve is closed, the tank overflows.", imp(nA0, A1), "loose"),
           S("The valve is closed.", A0)],
          S("Therefore, the tank does not overflow.", nA1)),
      "inverse",
      "This treats the exception as if it guaranteed the opposite result, but 'unless' says nothing once the exception holds."),
     (Arg([("the bridge is repaired", "the bridge is not repaired"), ("the ferry stops", "the ferry keeps running"), ("the fare rises", "the fare holds")],
          [S("If the bridge is repaired, the ferry stops.", imp(A0, A1)),
           S("If the ferry stops, the fare rises.", imp(A1, A2))],
          S("Therefore, if the bridge is repaired, the fare rises.", imp(A0, A2))),
      "valid_chain",
      "This chains two ordinary conditionals, valid but with no 'unless' exception and no denied result."),
     (Arg([("the oven is on", "the oven is off"), ("the kitchen is hot", "the kitchen is cool")],
          [S("If the oven is on, the kitchen is hot.", imp(A0, A1)),
           S("The oven is on.", A0)],
          S("Therefore, the kitchen is hot.", A1)),
      "valid_mp",
      "This is sound, but it affirms a condition rather than using a denied result to establish the exception.")],
    "hard", "Both read an 'unless' statement as a conditional, deny its result, and conclude that the exception held.")

# ---- 13. conditional with a negative result
PAR("Choir and lights",
    Arg([("the choir sings the finale", "the choir does not sing the finale"), ("the lights are dimmed", "the lights stay bright")],
        [S("Whenever the choir sings the finale, the lights stay bright.", imp(A0, nA1)),
         S("The lights are dimmed.", A1)],
        S("Therefore, the choir does not sing the finale.", nA0)),
    Arg([("the tenor misses rehearsal", ("the tenor attends rehearsal", "the tenor does not miss rehearsal")), ("the director gives him the solo", "the director withholds the solo")],
        [S("Whenever the tenor misses rehearsal, the director withholds the solo.", imp(A0, nA1)),
         S("The director gives him the solo.", A1)],
        S("Therefore, the tenor does not miss rehearsal.", nA0)),
    [(Arg([("the stove is lit", "the stove is out"), ("the kettle is cold", "the kettle is hot")],
          [S("If the stove is lit, the kettle is hot.", imp(A0, nA1)),
           S("The stove is out.", nA0)],
          S("Therefore, the kettle is cold.", A1)),
      "inverse",
      "This denies the condition and then asserts the opposite of the result, although the kettle could be hot for other reasons."),
     (Arg([("the rain stops", "the rain continues"), ("the picnic is cancelled", ("the picnic goes ahead", "the picnic is not cancelled"))],
          [S("If the rain stops, the picnic is not cancelled.", imp(A0, nA1)),
           S("The picnic is not cancelled.", nA1)],
          S("Therefore, the rain stops.", A0)),
      "converse",
      "This reasons from the uncancelled picnic back to the rain's stopping, but the picnic could go ahead in the rain."),
     (Arg([("the bus is late", "the bus is not late"), ("the train is delayed", "the train is not delayed")],
          [S("Either the bus is late or the train is delayed.", disj(A0, A1)),
           S("The bus is not late.", nA0)],
          S("Therefore, the train is delayed.", A1)),
      "valid_other",
      "This eliminates one alternative of an either-or premise, which is valid but has no conditional with a negative result to turn around."),
     (Arg([("the road is tolled", "the road is free"), ("the traffic thins", "the traffic stays thick"), ("the shops lose trade", "the shops keep trade")],
          [S("If the road is tolled, the traffic thins.", imp(A0, A1)),
           S("If the traffic thins, the shops lose trade.", imp(A1, A2))],
          S("Therefore, if the road is tolled, the shops lose trade.", imp(A0, A2))),
      "valid_chain",
      "This joins two conditionals into a third, valid but without a fact that rules out a condition.")],
    "hard", "Both pair a conditional that has a negative result with the occurrence of that result's opposite, and deny the condition.")


# ====================================================================== building the parallel items
_QUESTION_PARALLEL = "Which one of the following arguments is most similar in its pattern of reasoning to the argument above?"


def _formal_record(arg: Arg) -> dict[str, Any]:
    prem, concl = arg.formal
    return {"premises": [list(p) for p in prem], "conclusion": list(concl),
            "atoms": [[list(a[0]), list(a[1])] for a in arg.atoms]}


def _parallel_item(i: int, d: dict[str, Any]) -> dict[str, Any]:
    who = f"parallel '{d['title']}'"
    stem, key, wrongs = d["stem"], d["key"], d["wrongs"]
    for name, a in [("stimulus", stem), ("key", key)] + [(f"wrong {k}", w[0]) for k, w in enumerate(wrongs, 1)]:
        a.check_prose(f"{who} {name}")
    if len(wrongs) != 4:
        raise ValueError(f"{who}: needs four wrong options")
    if not is_valid(stem.formal):
        raise ValueError(f"{who}: the stimulus argument must be valid (this family is non-flaw)")
    if not is_valid(key.formal):
        raise ValueError(f"{who}: the key argument must be valid")
    if form_signature(key.formal) != form_signature(stem.formal):
        raise ValueError(f"{who}: the key does not have the stimulus's form")
    kinds = []
    for k, (w, expected, _note) in enumerate(wrongs, 1):
        if form_signature(w.formal) == form_signature(stem.formal) or logically_parallel(stem.formal, w.formal):
            raise ValueError(f"{who}: wrong option {k} has the stimulus's pattern, so there would be two answers")
        fam = classify(w)
        if fam != expected:
            raise ValueError(f"{who}: wrong option {k} is {fam!r}, written as {expected!r}")
        if is_valid(w.formal) != fam.startswith("valid"):
            raise ValueError(f"{who}: wrong option {k}: validity disagrees with its family {fam!r}")
        kinds.append("valid" if fam.startswith("valid") else "invalid")
    if "valid" not in kinds or "invalid" not in kinds:
        raise ValueError(f"{who}: wrong options must include both an invalid look-alike and a valid argument of another pattern")
    texts = [key.text] + [w[0].text for w in wrongs]
    if len(set(texts)) != 5:
        raise ValueError(f"{who}: duplicate option")
    stem_conclusion = stem.conclusion[0]
    spans = [p[0] for p in stem.premises] + [stem_conclusion]
    rw = []
    for w, fam, note in wrongs:
        if fam.startswith("valid"):
            rw.append((w.text, "unsupported", None, note))
        else:
            misc = _fallacy_misconception(w, fam)
            rw.append((w.text, "wrong_scope", stem_conclusion, note) + ((misc,) if misc else ()))
    item = reading_item(f"lsat-lr-17-p{i:02d}", "LSAT", LR, SKILL_PARALLEL, "lsat_logical_reasoning", "cr_method",
                        f"Argument: {d['title']}", stem.text, _QUESTION_PARALLEL, key.text, spans, d["why"], rw,
                        difficulty=d["diff"], template="lsat.lr.original.v17")
    by_text = {v: k for k, v in item["choices"].items()}
    options = {by_text[key.text]: {**_formal_record(key), "family": classify(key), "valid": True, "same_form": True}}
    for w, fam, _n in wrongs:
        options[by_text[w.text]] = {**_formal_record(w), "family": fam, "valid": is_valid(w.formal), "same_form": False}
    item["evidence"]["form"] = {
        "mode": "parallel", "verified_by": "form signature + truth table",
        "stem": {**_formal_record(stem), "family": classify(stem), "valid": True},
        "options": options, "key": by_text[key.text]}
    item["evidence"]["argument"] = {
        "type": "parallel reasoning",
        "premises": [p[0] for p in stem.premises], "conclusion": stem_conclusion,
        "gap": "The key is the one option whose premises and conclusion have the stimulus's logical form with the propositions renamed."}
    item["faster_method"] = "Strip the content, write each argument as letters and arrows, and match the skeleton."
    reverify_parallel(item)
    return item


def reverify_parallel(item: dict[str, Any]) -> None:
    """Re-prove a stored parallel item from ``evidence['form']`` alone (raises ValueError)."""
    f = item["evidence"]["form"]

    def arg(rec: dict[str, Any]) -> Argument:
        return ([logic._t(p) for p in rec["premises"]], logic._t(rec["conclusion"]))

    stem = arg(f["stem"])
    if not is_valid(stem):
        raise ValueError(f"{item['id']}: the stimulus argument is not valid")
    key = item["answer"]["choice"]
    if f["key"] != key:
        raise ValueError(f"{item['id']}: stored key differs from the answer")
    same = [k for k, rec in f["options"].items() if form_signature(arg(rec)) == form_signature(stem)]
    if same != [key]:
        raise ValueError(f"{item['id']}: options with the stimulus's form are {same}, the key is {key}")
    for k, rec in f["options"].items():
        a = arg(rec)
        if rec["valid"] != is_valid(a):
            raise ValueError(f"{item['id']}: option {k} validity is stored wrongly")
        if k != key and logically_parallel(stem, a):
            raise ValueError(f"{item['id']}: option {k} is logically parallel to the stimulus")
        if k != key and rec["valid"] != rec["family"].startswith("valid"):
            raise ValueError(f"{item['id']}: option {k} family disagrees with validity")


def lsat_parallel_v17() -> list[dict[str, Any]]:
    return [_parallel_item(i, d) for i, d in enumerate(_PAR, 1)]


# ====================================================================== evaluate items
STR, WEAK, NEUT = "strengthens", "weakens", "neutral"
_QUESTION_EVALUATE = "Which one of the following would be most useful to know in order to evaluate the argument?"
_EVAL: list[dict[str, Any]] = []


def EV(title: str, stim: str, premises: list[str], conclusion: str, gap: str, key: tuple[str, tuple[str, str], list[str], str],
       wrongs: list[tuple], diff: str) -> None:
    """``key`` = (question, (effect if yes, effect if no), spans, rationale);
    ``wrongs`` = [(question, flaw, span or None, note, (effect if yes, effect if no))]."""
    _EVAL.append({"title": title, "stim": stim, "premises": premises, "conclusion": conclusion, "gap": gap,
                  "key": key, "wrongs": wrongs, "diff": diff})


EV("Later school start",
   "Last year the Fenwick school district moved the start of the school day at Halvard High School from 7:45 to "
   "8:30 in the morning. By the end of the year, the average grade at Halvard had risen by a third of a letter grade. "
   "The superintendent concludes that the later start improved the students' learning, and she proposes the same "
   "change for every high school in the district.",
   ["the average grade at Halvard had risen by a third of a letter grade"],
   "the later start improved the students' learning",
   "A rise in grades after the change is taken to be an effect of the change, which would not hold if grades rose just as much without it.",
   ("Whether grades also rose that year at district high schools that kept the earlier start.", (WEAK, STR),
    ["the average grade at Halvard had risen by a third of a letter grade", "moved the start of the school day at Halvard High School"],
    "If grades rose equally at schools with no change, the rise at Halvard needs no explanation from the start time; if they did not, the later start is the likelier cause."),
   [("Whether teachers at Halvard High School were consulted about the new start time before it was announced to families.", "unsupported", None,
     "Consultation with teachers has no bearing on whether the later start raised grades, whatever the answer.", (NEUT, NEUT)),
    ("Whether the district's high schools buy their textbooks from the same publisher.", "wrong_scope",
     "she proposes the same change for every high school in the district",
     "The publisher of textbooks is unrelated to the effect of the start time at Halvard or at other schools.", (NEUT, NEUT)),
    ("Whether the superintendent worked as a teacher before she became an administrator.", "unsupported", None,
     "The superintendent's earlier career says nothing about whether the grade rise came from the later start.", (NEUT, NEUT)),
    ("Whether Halvard has more students than any other school in the district.", "wrong_scope", "Halvard High School",
     "The school's size, whether large or small, does not show whether the later start or something else raised grades.", (NEUT, NEUT))],
   "medium")

EV("Vegetarian dishes",
   "The owner of the Copper Kettle restaurant added six vegetarian dishes to the menu in March. In the following "
   "quarter, the restaurant's revenue was 10 percent higher than in the quarter before. The owner concludes that "
   "the vegetarian dishes attracted new customers to the restaurant.",
   ["the restaurant's revenue was 10 percent higher than in the quarter before"],
   "the vegetarian dishes attracted new customers to the restaurant",
   "Higher revenue is taken to show new customers, but it could come from the same customers or from other causes.",
   ("Whether most of the people who ordered the vegetarian dishes had never dined there before.", (STR, WEAK),
    ["the vegetarian dishes attracted new customers to the restaurant"],
    "If most vegetarian orders came from first-time diners the dishes plainly brought in new customers; if they came from regulars, the revenue gain is not evidence of new customers."),
   [("Whether the vegetarian dishes cost more to prepare than the restaurant's meat dishes do, once ingredients are counted.", "wrong_scope",
     "attracted new customers to the restaurant",
     "Preparation cost bears on profit, not on whether the dishes brought in new customers.", (NEUT, NEUT)),
    ("Whether the person who owns the restaurant is a strict vegetarian herself.", "unsupported", None,
     "The owner's own diet does not show who the dishes attracted, whichever way it is answered.", (NEUT, NEUT)),
    ("Whether the vegetarian dishes are printed on the first page of the menu or the last.", "unsupported", None,
     "The page on which the dishes are printed does not bear on whether they drew customers who had not come before.", (NEUT, NEUT)),
    ("Whether the owner's other restaurants also added vegetarian dishes to their menus.", "wrong_scope",
     "The owner of the Copper Kettle restaurant",
     "What the owner's other restaurants did does not show who the dishes brought to this restaurant.", (NEUT, NEUT))],
   "easy")

EV("Mentoring and turnover",
   "Orlan Logistics hired 80 employees last year. Any new employee who asked for a mentor was given one: 45 asked "
   "and were paired. Of the 45 mentored employees, 4 left the company within the year, while 12 of the 35 who had no "
   "mentor left. A human-resources manager concludes that having a mentor makes new employees less likely to leave "
   "in their first year.",
   ["Of the 45 mentored employees, 4 left the company within the year, while 12 of the 35 who had no mentor left"],
   "having a mentor makes new employees less likely to leave in their first year",
   "A difference between employees who asked for mentors and those who did not is read as an effect of mentoring, which assumes that the two groups were alike in their wish to stay.",
   ("Whether employees who ask for mentors are more determined to stay than those who do not.", (WEAK, STR),
    ["Any new employee who asked for a mentor was given one", "having a mentor makes new employees less likely to leave in their first year"],
    "If those who asked were already the more committed, their lower departure rate may not come from mentoring; if not, the difference is more plausibly an effect of mentoring."),
   [("Whether the company's offices are located in more than one city.", "unsupported", None,
     "The number of cities in which the company has offices does not bear on whether mentoring kept employees.", (NEUT, NEUT)),
    ("Whether most of the employees hired last year work in the company's warehouses.", "wrong_scope", "Orlan Logistics hired 80 employees last year",
     "Where the new employees work is not what the conclusion about mentoring and departures depends on.", (NEUT, NEUT)),
    ("Whether the company plans to hire more employees this year than it hired in the previous year or the year before.", "unsupported", None,
     "The size of next year's hiring has no effect on whether mentoring made last year's hires stay.", (NEUT, NEUT)),
    ("Whether the mentors were paid for their time or served as volunteers.", "wrong_scope", "Any new employee who asked for a mentor was given one",
     "How the mentors were rewarded does not show whether the mentored group differed from the others before mentoring.", (NEUT, NEUT))],
   "medium")

EV("Bridge toll prediction",
   "The city of Westmarch plans to charge a toll of two dollars on its Harbor Bridge during weekday rush hours, and "
   "its transport office predicts that rush-hour crossings will fall by about 15 percent. The office bases the "
   "prediction on the neighboring city of Eastgate, where a two-dollar toll introduced on a similar bridge was "
   "followed by a 15 percent fall in rush-hour crossings.",
   ["Eastgate, where a two-dollar toll introduced on a similar bridge was followed by a 15 percent fall in rush-hour crossings"],
   "rush-hour crossings will fall by about 15 percent",
   "The prediction treats Eastgate as a guide to Westmarch, which holds only if drivers in the two cities respond to a toll in similar ways.",
   ("Whether Westmarch drivers have about as many alternatives to the bridge as Eastgate drivers had.", (STR, WEAK),
    ["The city of Westmarch plans to charge a toll of two dollars", "the neighboring city of Eastgate", "a similar bridge"],
    "If drivers have similar alternatives, Eastgate is a fair guide; if they have far fewer, a toll would deter fewer of them and the predicted fall would be too large."),
   [("Whether the toll revenue in Westmarch will exceed the cost of collecting it.", "wrong_scope",
     "rush-hour crossings will fall by about 15 percent",
     "Revenue and collection costs concern the toll's finances, not how many crossings will fall.", (NEUT, NEUT)),
    ("Whether the Harbor Bridge carries more vehicles on weekends than on weekdays.", "wrong_scope", "during weekday rush hours",
     "Weekend traffic is outside the weekday rush-hour crossings that the prediction concerns.", (NEUT, NEUT)),
    ("Whether the transport office's report on Eastgate was written by the staff who drew up the Westmarch plan.", "unsupported", None,
     "Who wrote the report does not bear on whether Westmarch drivers would respond to the toll as Eastgate drivers did.", (NEUT, NEUT)),
    ("Whether the Harbor Bridge is painted the same color as the bridge in Eastgate.", "unsupported", None,
     "The paint color of the two bridges has no bearing on how drivers would respond to a toll.", (NEUT, NEUT))],
   "medium")

EV("Magazine poll",
   "The editors of Pellmore Quarterly, a magazine sold in print and online, posted a poll on the magazine's website "
   "asking readers whether they prefer print or digital issues. Of the 2,400 readers who responded, 85 percent said "
   "they prefer print. The editors conclude that most of the magazine's readers prefer print, and they decide to cut "
   "the number of digital issues.",
   ["Of the 2,400 readers who responded, 85 percent said they prefer print"],
   "most of the magazine's readers prefer print",
   "The conclusion about all readers rests on a poll answered only by readers who chose to respond on the website, who may differ from other readers.",
   ("Whether readers who answer the website poll prefer print about as often as other readers do.", (STR, WEAK),
    ["posted a poll on the magazine's website", "most of the magazine's readers prefer print"],
    "The poll speaks for all readers only if its respondents resemble the rest in their preference; if they differ, the 85 percent may mislead."),
   [("Whether the magazine's print issues cost more to produce than its digital issues, counting paper and postage.", "wrong_scope",
     "they decide to cut the number of digital issues",
     "Production cost bears on whether cutting digital issues saves money, not on what most readers prefer.", (NEUT, NEUT)),
    ("Whether the editors have run readers' polls on other topics in earlier years, and how many people answered them.", "unsupported", None,
     "Earlier polls on other topics say nothing about whether this poll's respondents resemble the other readers.", (NEUT, NEUT)),
    ("Whether the magazine's website was redesigned during the past year.", "unsupported", None,
     "A redesign of the website does not show whether the poll's respondents prefer print more than other readers do.", (NEUT, NEUT)),
    ("Whether the print issues of the magazine run to more pages than the digital issues.", "unsupported", None,
     "The page count of the print issues does not show what proportion of all readers prefer print.", (NEUT, NEUT))],
   "hard")

EV("Gym and mood",
   "A survey of 900 adults in Marden found that those who exercise at least three times a week rate their daily mood "
   "as \"good\" or \"very good\" far more often than those who exercise less. The owner of a Marden gym concludes "
   "that regular exercise improves people's mood, and she advertises memberships on that basis.",
   ["those who exercise at least three times a week rate their daily mood as \"good\" or \"very good\" far more often than those who exercise less"],
   "regular exercise improves people's mood",
   "A link between exercise and mood is read as exercise causing the better mood, although a good mood might lead people to exercise.",
   ("Whether cheerful people are more likely to take up exercise and keep at it.", (WEAK, STR),
    ["regular exercise improves people's mood", "far more often than those who exercise less"],
    "If cheerful people exercise more, the link may run from mood to exercise; if not, the explanation that exercise improves mood gains weight."),
   [("Whether the gym's memberships cost less than those of the other gyms that operate in Marden.", "wrong_scope",
     "she advertises memberships on that basis",
     "The price of memberships relates to the advertising, not to whether exercise improves mood.", (NEUT, NEUT)),
    ("Whether the gym offers classes in swimming as well as in running.", "unsupported", None,
     "The range of classes at the gym says nothing about whether exercise improves the mood of those who take it.", (NEUT, NEUT)),
    ("Whether adults in Marden exercise more often than adults in neighboring towns.", "wrong_scope",
     "A survey of 900 adults in Marden",
     "How Marden compares with other towns in exercise does not bear on the link between exercise and mood in Marden.", (NEUT, NEUT)),
    ("Whether the gym owner herself exercises on most days.", "unsupported", None,
     "The owner's own habits do not show whether regular exercise improves the mood of those who exercise.", (NEUT, NEUT))],
   "hard")

EV("School solar panels",
   "The Larkfield school board plans to put solar panels on the roofs of all of its schools. Over a full year, the "
   "panels are expected to generate as much electricity as the schools use. The board's finance officer concludes "
   "that, once the panels are installed, the schools will no longer have to pay for electricity from the power company.",
   ["Over a full year, the panels are expected to generate as much electricity as the schools use"],
   "the schools will no longer have to pay for electricity from the power company",
   "Matching the yearly total is taken to cover the bills, which overlooks that the schools may need power when the panels are not producing it.",
   ("Whether surplus power can be credited or stored for use when the panels produce too little.", (STR, WEAK),
    ["the panels are expected to generate as much electricity as the schools use", "the schools will no longer have to pay for electricity from the power company"],
    "If surplus can be credited or stored the yearly match covers the bills; if not, the schools must buy power whenever the panels fall short."),
   [("Whether the panels will be installed during the summer holiday while the schools are empty.", "wrong_scope", "once the panels are installed",
     "The time of installation does not affect whether the schools will need to buy power afterwards.", (NEUT, NEUT)),
    ("Whether other school boards in the region have installed solar panels on their own buildings.", "unsupported", None,
     "What other school boards have done does not show whether Larkfield's schools will still need to buy power.", (NEUT, NEUT)),
    ("Whether the school board's meetings are open to the public and reported in the local paper.", "unsupported", None,
     "Public access to the board's meetings has no bearing on the schools' electricity bills.", (NEUT, NEUT)),
    ("Whether the panels are made by a company that is based somewhere in the region.", "unsupported", None,
     "The maker's location says nothing about whether the schools will still have to pay for electricity.", (NEUT, NEUT))],
   "hard")


def _evaluate_item(i: int, d: dict[str, Any]) -> dict[str, Any]:
    who = f"evaluate '{d['title']}'"
    stim = d["stim"]
    if not d["premises"] or any(p not in stim for p in d["premises"]) or d["conclusion"] not in stim:
        raise ValueError(f"{who}: premises and conclusion must be exact spans of the stimulus")
    if len(d["gap"].split()) < 8:
        raise ValueError(f"{who}: the gap needs a one-sentence description")
    qkey, (yes, no), spans, why = d["key"]
    if {yes, no} != {STR, WEAK}:
        raise ValueError(f"{who}: the key's two answers must push the conclusion in opposite directions")
    for w in d["wrongs"]:
        if len(w[4]) != 2 or set(w[4]) - {STR, WEAK, NEUT}:
            raise ValueError(f"{who}: bad effects on a distractor")
        if {STR, WEAK} <= set(w[4]):
            raise ValueError(f"{who}: a distractor whose answers push both ways would also be a key")
        if w[4] != (NEUT, NEUT):
            raise ValueError(f"{who}: every distractor in this bank must be idle either way (a one-sided one is a judgement call)")
    if not qkey.startswith("Whether ") or any(not w[0].startswith("Whether ") for w in d["wrongs"]):
        raise ValueError(f"{who}: evaluate options are 'Whether ...' questions")
    rw = [(w[0], w[1], w[2], w[3]) for w in d["wrongs"]]
    item = reading_item(f"lsat-lr-17-e{i:02d}", "LSAT", LR, SKILL_EVALUATE, "lsat_logical_reasoning", "cr_evaluate",
                        f"Argument: {d['title']}", stim, _QUESTION_EVALUATE, qkey, spans, why, rw,
                        difficulty=d["diff"], template="lsat.lr.original.v17")
    by_text = {v: k for k, v in item["choices"].items()}
    item["evidence"]["argument"] = {"type": "evaluate", "premises": list(d["premises"]),
                                    "conclusion": d["conclusion"], "gap": d["gap"]}
    item["evidence"]["evaluate"] = {
        "key": {"if_yes": yes, "if_no": no},
        "distractors": {by_text[w[0]]: {"if_yes": w[4][0], "if_no": w[4][1]} for w in d["wrongs"]}}
    return item


def lsat_evaluate_v17() -> list[dict[str, Any]]:
    return [_evaluate_item(i, d) for i, d in enumerate(_EVAL, 1)]


def lsat_prose_lr_v17() -> list[dict[str, Any]]:
    """Thirteen parallel-reasoning and seven evaluate items (ids lsat-lr-17-pNN / lsat-lr-17-eNN)."""
    return lsat_parallel_v17() + lsat_evaluate_v17()
