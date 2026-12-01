"""GRE Verbal reading: dense, argument-driven passages (distinct from the SAT short texts), a select-all
item and Text Completion items with real blanks. Original text; entailment_v2 / blanks_v2 contracts."""
from __future__ import annotations

from typing import Any

from prepzy_check.english_reading import blank_item, reading_item, reading_multi_item, uniquify_questions

_A = "Reading Comprehension"
_TC = "Text Completion"
_SK = "gre.verbal.reading_comprehension"
_TB, _TN, _CT, _UN, _WS = "too_broad", "too_narrow", "contradicted", "unsupported", "wrong_scope"
_DIFF = ("medium", "hard", "medium", "hard")

_PASSAGES: dict[str, str] = {
    "ledgers": (
        "Economic historians have long treated medieval merchant ledgers as neutral records of transactions, "
        "mining them for price series and trade volumes. That practice assumes the ledgers were kept to describe "
        "what happened. A careful reading of several Genoese account books, however, suggests a different purpose: "
        "entries were frequently revised after the fact, and debts that remained unpaid for years were sometimes "
        "recorded under the name of a third party who had never traded with the firm. The pattern is hard to "
        "reconcile with simple bookkeeping. It is more consistent with accounts maintained to persuade a future "
        "reader, perhaps a magistrate or a business partner, that the firm's dealings had been orderly. If so, "
        "historians must ask not only what a ledger records but for whom it was written."),
    "seeds": (
        "Ecologists studying forest regeneration have often credited large fruit-eating mammals with spreading the "
        "seeds of canopy trees, and the loss of such animals through hunting has therefore been predicted to "
        "weaken forests. Yet in one long study, plots from which the mammals had vanished showed regeneration "
        "nearly as vigorous as intact plots. The authors do not conclude that the mammals were unimportant. "
        "Rather, they note that rodents and wind had taken over much of the dispersal, and that the dominant "
        "seedlings in the emptied plots belonged to species with small seeds. The composition of the future canopy, "
        "they warn, may differ even where its density does not, a change that a census of seedling numbers alone "
        "would miss."),
    "translation": (
        "Critics of literal translation often argue that fidelity to a text's words betrays fidelity to its "
        "effect, since idioms and rhythms rarely survive transfer between languages. Defenders reply that a "
        "translator who prizes effect over wording substitutes his own judgment for the author's and so "
        "presents the reader with a different work. The dispute is usually framed as a choice between two "
        "loyalties, but this framing hides a shared premise: that a text has a single effect that a translator "
        "can either preserve or lose. Readers differ in what they notice, and a poem read in its original "
        "language produces no one effect either. The quarrel might be more productively conducted by asking "
        "which readers a particular translation serves."),
    "auctions": (
        "Economists who study auctions note that bidders who win a sealed-bid contest frequently regret their "
        "price, a pattern often attributed to irrationality. A competing account holds that the regret is "
        "built into the format. Each bidder holds a private estimate of an item's worth, and since estimates "
        "scatter around the true value, the highest estimate is likely to exceed it. A bidder who bids her "
        "estimate therefore tends to win exactly when she has overestimated. On this view the remedy is not "
        "better psychology but shading bids below one's estimate, and experienced bidders who do so are not "
        "being timid; they are correcting for the winner's position."),
    "monuments": (
        "Defenders of removing a controversial monument often present the issue as a contest between memory "
        "and forgetting, and so portray their opponents as preferring comfort to history. This description "
        "misleads. A monument is not a record of the past; it is a judgment about whom the present wishes to "
        "honor, erected usually generations after the events it commemorates. To take one down is therefore "
        "not to erase the history but to revise an honor. The harder question, which both camps tend to "
        "avoid, is what ought to occupy the place that is left, since an empty plinth also makes a statement, "
        "and not always the one its advocates intend."),
    "microbes": (
        "Studies of the gut have repeatedly found that the diversity of intestinal microbes is lower in people "
        "with certain chronic illnesses, and the finding has inspired the claim that restoring diversity "
        "could treat those illnesses. The inference is premature. Illness changes diet, medication and activity, "
        "any of which could reduce microbial diversity, so the observed association may run from disease to "
        "microbes instead of the reverse. Only trials that alter the microbes first and then follow patients "
        "can distinguish the two directions. Such trials exist, but so far they are small, and their results, "
        "while suggestive, have not agreed with one another."),
}

# (passage key, task_type, focus, question, key, spans, rationale, wrongs)
_ROWS: list[tuple] = [
    ("ledgers", "gre_rc_main_idea", "central_idea", "Which of the following best states the main point of the passage?",
     "Reading a medieval account book requires asking for whom it was kept as well as what it records.",
     ["Economic historians have long treated medieval merchant ledgers as neutral records of transactions",
      "It is more consistent with accounts maintained to persuade a future reader",
      "If so, historians must ask not only what a ledger records but for whom it was written."],
     "The passage's closing sentence concludes that readers of ledgers must consider the audience for whom they were written.",
     [("Genoese merchants regularly falsified their accounts to avoid paying taxes.", _UN, None, "Tax avoidance is never mentioned; the text only says entries were revised and debts misattributed."),
      ("Historians should abandon ledgers as a source for studying trade.", _TB, None, "The passage asks for a different reading of ledgers and does not suggest discarding them."),
      ("Some Genoese account books record unpaid debts under the names of third parties.", _TN, "recorded under the name of a third party who had never traded with the firm", "Misattributed debts are one piece of evidence and omit the passage's conclusion about audience."),
      ("Price series drawn from ledgers have proved to be accurate in every case.", _CT, "entries were frequently revised after the fact", "The passage says entries were frequently revised, which undercuts accuracy in every case.")]),
    ("ledgers", "gre_rc_inference", "inference", "The passage suggests that the author would most likely agree with which of the following?",
     "Mining ledgers for price series rests on an assumption the evidence may not support.",
     ["That practice assumes the ledgers were kept to describe what happened.",
      "entries were frequently revised after the fact"],
     "The author says the practice assumes ledgers describe events, then offers evidence of revision that strains the assumption.",
     [("Magistrates in Genoa regularly demanded to inspect merchants' accounts.", _UN, "perhaps a magistrate or a business partner", "The passage only offers a magistrate as one possible reader and reports no demands to inspect."),
      ("Revised entries make a ledger entirely worthless to historians.", _TB, "historians must ask not only what a ledger records", "The author wants a more careful reading, not the conclusion that revised ledgers are worthless."),
      ("Ledgers kept by firms in other cities were reliable records of trade.", _WS, "several Genoese account books", "The passage concerns Genoese account books and says nothing about firms in other cities."),
      ("Unpaid debts were rare in medieval commerce, whatever a firm's size.", _CT, "debts that remained unpaid for years", "The passage describes debts that stayed unpaid for years, which sits badly with their being rare.")]),
    ("seeds", "gre_rc_main_idea", "central_idea", "Which of the following best describes the primary purpose of the passage?",
     "To show that the loss of large seed-dispersing mammals may alter forests in ways a seedling count would miss.",
     ["the loss of such animals through hunting has therefore been predicted to weaken forests",
      "Yet in one long study, plots from which the mammals had vanished showed regeneration nearly as vigorous as intact plots.",
      "The composition of the future canopy, they warn, may differ even where its density does not"],
     "The passage reports a surprising study and then warns that composition may change even when density does not.",
     [("To prove that large mammals have no role in forest regeneration in any kind of forest.", _CT, "The authors do not conclude that the mammals were unimportant.", "The authors explicitly decline to conclude that the mammals were unimportant."),
      ("To argue that hunting should be permitted in protected forests under strict quotas.", _UN, None, "Nothing in the passage discusses whether hunting should be permitted."),
      ("To describe how rodents and wind come to disperse seeds in the emptied plots.", _TN, "rodents and wind had taken over much of the dispersal", "Rodent dispersal is one detail within a passage whose point is the effect on the future canopy."),
      ("To summarize the causes of forest decline around the world over the past century.", _TB, None, "The passage concerns one long study of regeneration, not forest decline worldwide.")]),
    ("seeds", "gre_rc_inference", "inference", "It can be inferred from the passage that a census of seedling numbers alone would fail to detect which of the following?",
     "A shift toward small-seeded species in the young trees of the emptied plots.",
     ["the dominant seedlings in the emptied plots belonged to species with small seeds",
      "a change that a census of seedling numbers alone would miss"],
     "Counting seedlings gives no information about which species they belong to, so a shift to small-seeded species goes unseen.",
     [("A drop in the overall count of seedlings across the emptied plots.", _CT, "plots from which the mammals had vanished showed regeneration nearly as vigorous", "A drop in the count of seedlings would be detected by a census, and the study found vigorous regeneration."),
      ("An increase in hunting pressure on the large mammals.", _WS, "the loss of such animals through hunting", "Hunting is the cause of the mammals' loss, not something seedling counts would measure."),
      ("The identity of the animals that dispersed the seeds.", _UN, None, "The passage does not say that a seedling census was meant to identify dispersers."),
      ("A rise in the number of rodents living in the plots.", _UN, "rodents and wind had taken over much of the dispersal", "Rodent numbers are not discussed, and seedling counts would not measure them.")]),
    ("translation", "gre_rc_main_idea", "central_idea", "Which of the following best expresses the author's view of the dispute described in the passage?",
     "It rests on a doubtful premise about texts and might be reframed around the readers a translation serves.",
     ["this framing hides a shared premise: that a text has a single effect",
      "which readers a particular translation serves"],
     "The author says both sides share a premise about a single effect and proposes reframing the quarrel around readers.",
     [("It is unresolvable because the two loyalties are fundamentally opposed to each other.", _CT, "this framing hides a shared premise", "The author says the sides share a premise, so they are not simply opposed."),
      ("It shows that literal translation is always superior to any freer rendering.", _TB, None, "The author sides with neither literal nor effect-based translation."),
      ("It shows that idioms cannot be translated at all, whatever the target language.", _TN, "idioms and rhythms rarely survive transfer", "The passage says idioms rarely survive transfer, which is a critics' claim and not the author's overall view."),
      ("It is mainly a quarrel among poets rather than translators, who rarely take part.", _WS, "a poem read in its original language", "Poets appear only in an example; the dispute is between critics and defenders of literal translation.")]),
    ("translation", "gre_rc_purpose", "purpose_structure", "The reference to a poem read in its original language serves primarily to",
     "undermine the assumption that an original text has one effect translation could preserve or lose.",
     ["a poem read in its original language produces no one effect either"],
     "The poem example shows that even an original text lacks a single effect, which challenges the premise both sides share.",
     [("show that translators are poorer readers than native speakers of the language.", _UN, None, "The passage does not compare translators with native speakers."),
      ("illustrate the kind of idiom that cannot be translated into another language.", _WS, "idioms and rhythms rarely survive transfer", "Idioms are mentioned earlier, in the critics' argument, and not in this example."),
      ("support the view that effect should outweigh wording in any translation.", _CT, "this framing hides a shared premise", "The author questions the premise behind the effect-over-wording view as well."),
      ("illustrate the translator's judgment replacing the author's in a new work.", _TN, "substitutes his own judgment for the author's", "Judgment replacing the author's is the defenders' worry about effect-minded translators, not the point of this example.")]),
    ("auctions", "gre_rc_inference", "inference", "According to the competing account, which of the following explains why winning bidders often regret their price?",
     "The winner's estimate is likely to be among the highest, and so tends to overstate the item's worth.",
     ["the highest estimate is likely to exceed it", "tends to win exactly when she has overestimated"],
     "Because the highest estimate tends to exceed the true value, whoever wins is likely to have overestimated.",
     [("Bidders in sealed-bid contests are generally careless about estimating value.", _CT, "Each bidder holds a private estimate of an item's worth", "The account says each bidder holds a private estimate, and it traces regret to the format and not to carelessness."),
      ("Experienced bidders deliberately overpay to discourage rivals.", _UN, None, "No such strategy is described; experienced bidders are said to shade their bids."),
      ("Items sold at auction usually turn out to be worth less than expected.", _TB, "the highest estimate is likely to exceed it", "The account is about the winning bid in particular and not about every item sold."),
      ("Bidders feel regret because other bidders offered prices close to their own.", _WS, "estimates scatter around the true value", "The account concerns estimates that scatter around the true value, not closeness between bids.")]),
    ("auctions", "gre_rc_purpose", "purpose_structure", "The author mentions experienced bidders who shade their bids primarily in order to",
     "show that a behavior that looks timid can be a rational correction.",
     ["experienced bidders who do so are not being timid; they are correcting for the winner's position"],
     "The sentence says shading is a correction, not timidity, which supports the format-based account.",
     [("argue that experience eliminates the regret of winning bidders.", _TB, None, "The passage does not claim experience eliminates regret."),
      ("criticize bidders who fail to maximize their winnings.", _UN, None, "The author does not criticize any bidders."),
      ("illustrate the irrationality that the first account describes.", _CT, "not being timid", "The author presents shading as rational, the reverse of the first account's irrationality."),
      ("describe how sealed-bid contests are organized.", _WS, "Economists who study auctions", "The passage's focus is why winners regret their bids, not how contests are organized.")]),
    ("monuments", "gre_rc_main_idea", "central_idea", "The passage is primarily concerned with",
     "challenging a common description of the removal debate and raising a neglected question.",
     ["Defenders of removing a controversial monument often present the issue as a contest between memory and forgetting",
      "This description misleads.", "what ought to occupy the place that is left"],
     "The author rejects the memory-versus-forgetting framing and then raises the question of what should replace a monument.",
     [("defending the preservation of controversial monuments against removal.", _CT, "To take one down is therefore not to erase the history", "The author treats removal as a revision of an honor and does not defend preservation."),
      ("tracing how monuments have been erected over generations in public squares.", _TN, "erected usually generations after the events it commemorates", "The timing of monument building is one supporting detail, not the passage's main concern."),
      ("arguing that all public art should be removed from city centers.", _TB, None, "The passage concerns controversial monuments and does not argue for removing all public art."),
      ("comparing monuments in several countries and the debates they have provoked.", _WS, "Defenders of removing a controversial monument", "No countries or comparisons appear in the passage.")]),
    ("monuments", "gre_rc_inference", "inference", "The author's remark about an empty plinth most strongly suggests that",
     "taking down a monument leaves open what statement the empty site will make.",
     ["an empty plinth also makes a statement, and not always the one its advocates intend"],
     "The author says an empty plinth also conveys a message, so removal alone does not control the meaning of the space.",
     [("advocates of removal have not considered the history behind a monument.", _UN, None, "The passage does not say advocates ignored history; it says they avoid the question of replacement."),
      ("a monument is more valuable than the space it occupies.", _UN, None, "No ranking of monument versus space appears in the passage."),
      ("an empty plinth honors the people who once stood on it.", _CT, "a judgment about whom the present wishes to honor", "The passage says honoring is what a monument does, not the vacant plinth."),
      ("monuments are usually erected soon after the events they commemorate.", _CT, "erected usually generations after the events it commemorates", "The passage says monuments usually go up generations after the events.")]),
    ("microbes", "gre_rc_inference", "inference", "The author's argument would be most weakened by which of the following findings?",
     "Patients given a treatment that raised microbial diversity improved more than similar untreated patients.",
     ["the claim that restoring diversity could treat those illnesses",
      "Only trials that alter the microbes first and then follow patients can distinguish the two directions."],
     "A trial that changes microbes first and then tracks patients is the kind the author says can settle the direction of the link.",
     [("Healthy people who take medication also show reduced microbial diversity, whatever their diet.", _CT, "Illness changes diet, medication and activity", "This would actually support the author's point that medication can lower diversity independent of illness."),
      ("Microbial diversity differs between people living in different countries and with different traditional diets.", _WS, "intestinal microbes is lower in people with certain chronic illnesses", "Differences between countries do not address whether disease or microbes comes first."),
      ("Chronic illness is more common among older people than among younger people.", _UN, None, "Age and illness prevalence do not bear on the direction of the link between microbes and disease."),
      ("Intestinal microbes are affected by diet, medication and the amount of activity.", _TN, "any of which could reduce microbial diversity", "Diet affecting intestinal microbes repeats the author's own point about confounding and does not weaken it.")]),
    ("microbes", "gre_rc_purpose", "purpose_structure", "Which of the following best describes the function of the last sentence of the passage?",
     "It concedes that suitable trials exist but calls them small and mutually inconsistent.",
     ["Such trials exist, but so far they are small, and their results, while suggestive, have not agreed with one another."],
     "The sentence grants that suitable trials exist and then limits their weight by size and disagreement.",
     [("It presents a decisive counterexample to the author's own argument about diversity.", _CT, "so far they are small", "The sentence calls the trials small and inconsistent, so they are not decisive."),
      ("It introduces an entirely new line of reasoning about microbes and diet.", _UN, None, "The sentence returns to the trials already mentioned and adds no new line of reasoning."),
      ("It restates the claim that the author rejects in the opening sentence.", _WS, "The inference is premature.", "The claim the author rejects appears in the opening sentences, not here."),
      ("It recommends discontinuing research on gut microbes until trials improve.", _TB, None, "The author calls for better trials and never recommends stopping research.")]),
    ("seeds", "gre_rc_application", "application", "Which of the following situations is most analogous to the one the authors warn about?",
     "A school whose head count stays steady while the composition of its student body changes.",
     ["The composition of the future canopy, they warn, may differ even where its density does not",
      "a change that a census of seedling numbers alone would miss"],
     "The warning is that the makeup of a population can change while its total size stays the same, as in the school example.",
     [("A shop's sales fall after a competitor opens nearby, and its owner counts the lost customers.", _CT, "its density does not", "A shop selling fewer goods changes the total, whereas the warning concerns a case where the total stays the same."),
      ("A river's flow doubles after a wet season, so its total volume is easy to measure.", _UN, None, "A river's flow doubling is a change in volume alone, with no parallel to a change in composition under constant density."),
      ("A town builds a new road that shortens commutes for drivers on its eastern side.", _WS, "composition of the future canopy", "A new road involves travel time and not a change in the makeup of a population."),
      ("A farmer replaces a broken tractor with a newer model that does the same work.", _UN, None, "Replacing equipment has no counterpart to a population keeping its size while its makeup shifts.")]),
]

_MULTI = (
    "ledgers", "gre_rc_select_all", "inference",
    "Consider each of the choices separately and select all that apply. According to the passage, which of the following is a feature of the Genoese account books that the author considers hard to explain as simple bookkeeping?",
    [("Entries that were altered after they were first written.", ["entries were frequently revised after the fact"],
      "The passage lists after-the-fact revision as an oddity that simple bookkeeping does not explain."),
     ("Debts attributed to a person who had no dealings with the firm.", ["recorded under the name of a third party who had never traded with the firm"],
      "The passage lists debts recorded under an outsider's name as the second oddity.")],
    [("Prices that were rounded to the nearest whole coin.", _UN, None, "Rounding of prices is never mentioned among the features of the account books."),
     ])

# blank items: (id, task, question, title, passage, [ (clue, [(option, flaw, note) ... key first], rationale) ])
_BLANKS = [
    ("gre-tc-multi-01", "gre_text_completion_multi_blank", "Select one entry for each blank that best completes the text.", "Provisional findings",
     "The first measurements seemed to favor the proposal, yet the researchers remained (1) ______ : with only a small sample, they declined to describe the results as anything more than (2) ______ until a larger study could be completed.",
     [("with only a small sample, they declined to describe the results as anything more than",
       [("guarded", None, None), ("jubilant", "contradicted", "'Jubilant' is the opposite of remaining cautious about a small sample."),
        ("indifferent", "unsupported", "'Indifferent' is not suggested; the researchers took care over the results.")],
       "A small sample and a refusal to claim more explain why the researchers stayed careful about the early results."),
      ("until a larger study could be completed",
       [("preliminary", None, None), ("definitive", "contradicted", "'Definitive' conflicts with waiting for a larger study to be completed."),
        ("embellished", "wrong_scope", "'Embellished' concerns decoration of results, not their status pending a larger study.")],
       "Waiting for a larger study means the researchers treat the current results as early and open to revision.")]),
    ("gre-tc-multi-02", "gre_text_completion_multi_blank", "Select one entry for each blank that best completes the text.", "A manuscript's date",
     "The curator hesitated to date the manuscript because its watermark was too faint to read, but a second document gave independent evidence that made the proposed date seem (1) ______ ; the earlier doubt, in retrospect, now looks (2) ______ .",
     [("a second document gave independent evidence that made the proposed date seem",
       [("plausible", None, None), ("dubious", "contradicted", "'Dubious' contradicts the idea that independent evidence strengthened the date."),
        ("trivial", "wrong_scope", "'Trivial' describes importance, not the believability that the new evidence affects.")],
       "Independent evidence that supports the date makes it more believable rather than doubtful or unimportant."),
      ("the earlier doubt, in retrospect, now looks",
       [("overcautious", None, None), ("prescient", "contradicted", "'Prescient' would mean the doubt had foreseen a problem, but the new evidence removed it."),
        ("hasty", "unsupported", "'Hasty' implies the curator acted quickly, yet the curator was said to hesitate.")],
       "Once the new evidence supports the date, the earlier hesitation seems more careful than the situation required.")]),
    ("gre-tc-three-blank-01", "text_completion.three_blanks", "Select one entry for each blank so that the paragraph is coherent.", "Replication",
     "Because the initial sample was small, the team treated its conclusion as (1) ______ . An independent replication that found a similar pattern made the effect look (2) ______ , although the committee, wary of drawing the line too soon, still called the evidence (3) ______ until a larger trial reported.",
     [("Because the initial sample was small, the team treated its conclusion as",
       [("tentative", None, None), ("settled", "contradicted", "'Settled' is the opposite of how a team treats a conclusion from a small sample."),
        ("irrelevant", "unsupported", "'Irrelevant' is too strong, since the conclusion was still reported and later replicated.")],
       "A small initial sample means the team would not treat the conclusion as final."),
      ("An independent replication that found a similar pattern made the effect look",
       [("robust", None, None), ("illusory", "contradicted", "'Illusory' contradicts a replication that found a similar pattern."),
        ("random", "contradicted", "'Random' conflicts with a second study finding the same pattern.")],
       "A second study finding the same pattern makes the effect look sturdy rather than imagined."),
      ("although the committee, wary of drawing the line too soon, still called the evidence",
       [("provisional", None, None), ("conclusive", "contradicted", "'Conclusive' clashes with a committee that is wary of drawing the line too soon."),
        ("fabricated", "unsupported", "'Fabricated' accuses the team behind the evidence of dishonesty, which nothing in the paragraph suggests.")],
       "A wary committee that waits for a larger trial treats the evidence as not yet final.")]),
    ("gre-tc-multi-03", "gre_text_completion_multi_blank", "Select one entry for each blank that best completes the text.", "A reformer's reputation",
     "Though she was widely (1) ______ in her own lifetime for pushing through sweeping changes, later historians, reading the budgets, concluded that most of her reforms had been (2) ______ by officials who quietly declined to apply them.",
     [("Though she was widely",
       [("praised", None, None), ("overlooked", "contradicted", "'Overlooked' conflicts with a reformer known for pushing through sweeping changes."),
        ("pitied", "unsupported", "'Pitied' has no basis in the text, which describes a celebrated reformer.")],
       "The 'though' contrast implies she was well regarded, even though the reforms were later found hollow."),
      ("most of her reforms had been", [("undermined", None, None), ("accelerated", "contradicted", "'Accelerated' conflicts with officials who quietly declined to apply the reforms."),
                                        ("publicized", "wrong_scope", "'Publicized' is about publicity, whereas the clue concerns officials failing to apply the reforms.")],
       "Officials declining to apply the reforms means the reforms were weakened in practice.")]),
    ("gre-tc-multi-04", "gre_text_completion_multi_blank", "Select one entry for each blank that best completes the text.", "A cautious critic",
     "The critic's praise was so (1) ______ that readers could not tell whether she liked the novel; every compliment arrived with a reservation that (2) ______ it.",
     [("readers could not tell whether she liked the novel",
       [("qualified", None, None), ("effusive", "contradicted", "'Effusive' praise would leave no doubt that she liked the novel."),
        ("brief", "unsupported", "'Brief' describes length, but the clue is about uncertainty over her opinion.")],
       "Readers being unable to tell her opinion implies the praise was hedged and qualified."),
      ("every compliment arrived with a reservation that",
       [("tempered", None, None), ("amplified", "contradicted", "'Amplified' conflicts with a reservation that leaves readers unsure of her opinion."),
        ("replaced", "wrong_scope", "'Replaced' would remove the compliment entirely, but each compliment still arrived.")],
       "A reservation attached to each compliment softens it, which fits the readers' uncertainty.")]),
]

_SELECT_SEGMENTS = [
    {"id": "S1", "text": "The first paragraph introduces a long-standing debate about the source of the unusual readings."},
    {"id": "S2", "text": "The researchers repeated the measurements using an independent instrument and obtained the same pattern."},
    {"id": "S3", "text": "The final paragraph lists several questions that remain unresolved."},
    {"id": "S4", "text": "An earlier team repeated the experiment once with the same instrument and reported a different pattern."},
    {"id": "S5", "text": "Some readers wonder whether the instrument itself produced the unusual readings."},
]


def gre_reading() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for i, (pk, task, focus, question, key, spans, why, wrongs) in enumerate(_ROWS, 1):
        items.append(reading_item(
            f"gre-rc-{i:02d}", "GRE", _A, _SK, task, focus, f"GRE passage: {pk}", _PASSAGES[pk], question, key, spans,
            why, wrongs, difficulty=_DIFF[i % 4]))
    pk, task, focus, q, keys, wr = _MULTI[0], _MULTI[1], _MULTI[2], _MULTI[3], _MULTI[4], _MULTI[5]
    items.append(reading_multi_item("gre-rc-multi-01", "GRE", _A, _SK, "reading_comprehension.multiple_select", focus,
                                    f"GRE passage: {pk}", _PASSAGES[pk], q,
                                    [(t, sp, r) for t, sp, r in keys], wr, difficulty="hard"))
    for qid, task, question, title, passage, blanks in _BLANKS:
        question = f"{question[:-1]} in the text titled \u201c{title}\u201d."
        items.append(blank_item(qid, "GRE", _TC, "gre.verbal.text_completion", task, question, title, passage,
                                [(clue, opts, why, "") for clue, opts, why in blanks], difficulty="medium"))
    return uniquify_questions(items)
