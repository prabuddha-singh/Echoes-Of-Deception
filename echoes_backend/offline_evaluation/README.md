# Offline mystery evaluation

Run from `echoes_backend` in PowerShell. Each input is one UTF-8 file with the full generator object, including solution. A GET response lacks the answer. A raw database row has a different layout. Keep any real answer files outside version control.

```powershell
.\env\Scripts\python.exe -B -m offline_evaluation.evaluator offline_evaluation/fixtures/solvable.json
.\env\Scripts\python.exe -B -m offline_evaluation.evaluator (Get-ChildItem offline_evaluation/fixtures/*.json).FullName
.\env\Scripts\python.exe -B -m offline_evaluation.evaluator --blind offline_evaluation/fixtures/solvable.json
.\env\Scripts\python.exe -B manage.py test
```

The standard library and detective.caseConstraints suffice for the CLI. Tests also exercise the Django validator. No settings, database, model client or API key are needed by the CLI. The Python entry points are `evaluate(data)` and `blind_input(data)` in `offline_evaluation.evaluator`.

Batch mode returns a JSON array in argument order. Each report contains file, structural_status and findings with severity, code, path and detail. Exit 0 means all passed, 1 means at least one failed, 2 means CLI usage or blind export error. The fixture batch intentionally exits 1. Reports are for the coordinator only.

The checks include the generator contract plus stricter offline rules. Extra fields, word overruns and identical evidence prose fail even if production accepts them. Words are whitespace-separated. Duplicate content means the same name, location, description, observation and relevance, exactly, ignoring both IDs. Uniqueness is scoped to each collection. Modern terms produce warnings only, including in private prose. Keyword matches need context and miss paraphrases. Standard JSON decoding collapses repeated object keys. These checks cannot establish truth, a unique answer, image fit or historical accuracy. Keep the offline rules aligned with the prompt as it changes.

## Blind protocol

1. A coordinator checks the full file first. Hold structural failures for correction. Run --blind on one eligible case. Give the reviewer only the resulting JSON under a neutral random label, in a fresh context without file access. Exclude the command, filename, fixture descriptions, audit, diagnostics, answer key and previous reviews. The exporter builds new objects from named public string fields and ignores the solution entirely. It rejects malformed required public text. The coordinator must check free text for direct spoilers before distribution. Record those as defects and withhold spoiled packets. Never give the same reviewer related variants of one story.
2. The reviewer uses only the packet. Record a preferred suspect or insufficient evidence, cited clue IDs and public passages, a time sequence with source and certainty, the strongest alternative and evidence for or against each other suspect, missing facts, confidence from 0 to 100%, and whether exactly one answer follows. Explain any gap between confidence and uniqueness. Treat alibis as claims. No interviews, future comparisons or unseen records are available. Freeze this assessment before unlocking the key.
3. In stage two the coordinator reveals the original solution. Compare each decisive assertion with the frozen assessment and cite its public source. Record unsupported deductions, missing comparisons, contradictions, discrepancies in culprit or clue IDs, and whether each innocent explanation was available. A correct guess can still fail. A reviewer mismatch calls for checking both arguments. Score below and retain the blind verdict alongside the final review. A future assisted review should use separate contexts with the same disclosure order. This utility runs neither review automatically.

## Scoring

Give each dimension one integer. Use the highest anchor fully justified by the case and cite the field or clue for every deduction. Sum out of 60. Report the score, critical flags and structural result separately.

| Dimension | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Timeline | Impossible order | No usable window | Major gap in sequence | Feasible order with minor gaps | Sourced window and feasible travel | Independent anchors reconcile all key events and uncertainty |
| Motive | Contradicted | Generic label | Personal stake weakly inferred | Specific credible stake | Public facts connect stake to act | Independent facts explain stake, urgency and timing |
| Means and opportunity | Access impossible | Merely asserted | Means or access missing | Both plausible | Both supported during window | Access, time and constraints corroborated against alternatives |
| Evidence reasoning | Decisive inference false | Speculation presented as fact | Several missing premises | Main chain sound with minor overreach | Observations and inferences separated | Every inference sourced and alternatives tested |
| Evidence interconnectedness | No useful clues | One isolated lead | Links repeat one fact | Two independent clues combine | Most clues cross-check or resolve leads | All five have distinct roles in connected deductions |
| Suspect plausibility | Roles impossible | Interchangeable names | One developed suspect | All have plausible relationships | Individual stakes explain behavior | Each is credible initially and fairly distinguishable later |
| Alibi consistency | Verified facts collide | Claims lack timing | Key claim untestable | Claims fit window and can be compared | Public checks resolve key claims | All material claims reconciled including mistakes and lies |
| Red herring fairness | False premise required | Arbitrary suspicion | Innocent explanation hidden | Publicly resolvable misdirection | Natural lead with fair rebuttal | Resolution also advances a separate deduction |
| Discoverability | Answer depends entirely on hidden facts | Decisive premise private | Required check pending | Public premises present but obscure | Every decisive premise traceable | Player can reconstruct full proof with clear sources |
| Culprit uniqueness | No viable answer | Equal alternatives | Favorite requires guessing | Unique by defensible elimination | Positive support plus exclusions | Strongest rival fails on independent public constraints |
| Historical plausibility | Plot depends on impossible technology | Major period conflict | Important local detail doubtful | Broadly plausible decade | Year and locale support methods | Key institutions and practices verified for time and place |
| Narrative quality | Incoherent | Hard to follow | Repetitive or confusing | Readable with distinct roles | Concise, atmospheric and clear | Memorable voice, economical clues and satisfying resolution |

**Critical override.** Mark the case failed at any score if a decisive fact is private-only, two culprits are equally defensible, confirmed crime timings conflict, a decisive forensic claim lacks support, or identifying the culprit requires guessing. Record the competing account or missing premise. A suspect's deliberate lie alone is not a timeline conflict. If the case fails structure, hold semantic scoring. Without a critical flag, use the score for comparisons and note weak dimensions. No automatic release threshold is assumed.

## Coordinator fixture key

All six files use the same theatre setting for controlled comparisons. Only invalid.json should fail deterministic checks.

- **solvable.json** combines the closed roster, witnessed push during the chorus, continuous observation of both performers and financial motive. The missing door resolves the spare key.
- **ambiguous.json** leaves the pit unseen during the chorus. Both the pianist and treasurer could act. A false alibi cannot decide between them.
- **hidden_fact.json** has the same public packet as ambiguous. Only the answer supplies the conductor's statement.
- **unsupported_forensics.json** infers identity and contact time from an unexamined partial impression.
- **timeline.json** places the living victim after the confirmed fatal fall.
- **invalid.json** lacks a victim profile and fifth clue, repeats a suspect ID and leaves two dangling references.

For a first real batch, use independent blind reviewers on eligible existing cases. Record eligible counts, ambiguity, agreement, critical failures and score distributions by known prompt version. Keep unknown versions separate. The related fixtures measure review behavior, not live generation rates.
