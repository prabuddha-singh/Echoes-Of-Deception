# Echoes of Deception | Production backend handoff

## Status

Targeted rollback and experimental cleanup are complete. Complete AI generation, structural validation, separate semantic review, one bounded correction, secure persistence and gameplay are implemented and tested offline. Live provider testing, narrative assessment and Unity end-to-end acceptance remain pending.

## Cleanup and recovery

The working tree already contained modified provider, canonical and test files and untracked generators, tests, tools and results. HEAD was a3ab8b3. The active route was detective.views.generate_case, with a single inline prompt. The three experimental directories were untracked. A repository search found no production dependency on them.

A local Git-ignored recovery archive at `C:\Users\poona\Echoes-Of-Deception\.backend-recovery\before-mvp.zip` contains 142 files including all three experimental trees, ignored runs, untracked work in detective, and check scripts. ZIP integrity and file contents were verified before removal. It excludes .env, the environment directory and the database. It contains spoilers and should stay private. To inspect a recovery copy without overwriting current work, run this from the repository root.

```powershell
Expand-Archive -LiteralPath .\.backend-recovery\before-mvp.zip -DestinationPath .\.backend-recovery\inspect
```

Removed only these subtrees of echoes_backend/experiments, including their dedicated scripts, tests, fixtures, caches, reports and generated runs.

- deduction_prototype contained the fixed theft framework and its solver.
- murder_deduction_prototype contained the fixed murder construction, solver and verification machinery.
- narrative_realization_prototype depended on that murder framework and constrained AI to a creative overlay.

Retained offline_evaluation, canonical_generation_results, canonical and staged code, utilities and regression tests. These are separate from the three abandoned prototypes. They contain useful validators, metrics or history and were not exclusively dependencies of the abandoned designs. They do not drive the production endpoint. No reset, restoration, dependency installation, model change, database migration, Unity edit, staging, commit or push.

## File map under detective

| Path | Action and responsibility |
|---|---|
| generation/case_validation.py | New home of the original case validator, plus complete private data, references, chronology, text limits, artwork, privacy and interview checks. |
| generation/mystery_prompt.py | New production configuration and generation, reviewer and correction prompts. |
| generation/pipeline.py | New provider orchestration, per-call metrics, strict reviewer acceptance and exact field patches. |
| views.py | Replaced inline generation with the verified pipeline. Retained public projections and the validate_case import. Added session-bound play and safe metrics. |
| urls.py | Added investigation, interrogate and accuse routes. |
| mystery_fixture.py | New test-only complete response and reviewer fixtures. |
| test_mystery_pipeline.py | New production tests using mocked providers. |
| tests.py, test_ai_provider.py, test_generation_regressions.py | Updated endpoint fixtures to provide complete cases and separate reviews. Single-call requirements now assert two calls and a reviewer. The prompt test checks membership and exclusion across the full catalogues against the chosen pool. Original failure, public shape, storage, retrieval, logging and provider checks remain. |

## Flow and boundaries

1. Python selects 3–5 portraits, production demographics and the existing two-per-category pool. The AI chooses the story, year in 1940–49, culprit, motive, timeline, evidence significance and every dialogue option. The private solution JSON holds truth, timeline, links and a keyed roster. Storing this in the existing column keeps legacy retrieval intact.
2. Shared text normalization handles string and structured responses. Generation retains legacy fence handling. Invalid JSON, duplicate keys, truncation, unknown identifiers, incompatible assignments, bad counts, invalid private schema, conflicting simultaneous confirmed positions or inconsistent death references fail closed. Suspect claims are distinct from confirmed timeline entries. The five physical descriptions must match catalogue text. The reviewer checks contextual fit, environment, prose chronology, motive, witness knowledge, interrogation coherence, deduction and quality.
3. A separate review must PASS with no blockers. The server checks cited public exhibits, all required evidence IDs, the actual ordered selections, one per suspect per round, and question and clue references in the support statement. Minor issues can pass. Private review text is neither stored nor returned.
4. Repairable field failures allow one string patch against exact reported dot paths. A patch may change several connected reported fields. An invalid clue image assignment can be corrected within the designated pool. Python fills catalogue descriptions before validation and after a patch. Identity, counts and event structure remain protected. Unrepairable structure, malformed review, failed correction or unresolved blockers cause controlled failure. A repaired case always re-enters validation and review. Provider or generation failures use HTTP 502. Setup and persistence failures use 500.
5. Only accepted cases are created. Public storage and retrieval independently allowlist nested strings. The existing public case JSON remains unchanged. The creating Django session authorizes play. Selected IDs and final accusation are saved inside private solution JSON with a conditional update to reject stale writes. The journal projects only selected replies, questions and emotions. No runtime model calls. Post-accusation disclosure uses a separate explicit subset. Legacy records remain readable without synthetic interviews.

Only health, generate and get routes were present before this work. No existing gameplay session, emotion enum, journal endpoint or Unity gameplay transport was found. The new API therefore uses six per-answer expression labels (neutral, nervous, confident, angry, sad, surprised), one owning session, chronological selected IDs, and an irreversible accusation at any time. Exhausted suspects stay in the case and remain eligible for accusation. Losing the session cookie or session expiry prevents resuming the private game. Public retrieval by UUID does not grant play access.

### Final audit corrections

The production timeline accepts 3–12 confirmed events. The semantic reviewer assesses whether those events provide enough information to support the mystery.

Python checks the death event reference, victim participation, timestamp, chronology and nonempty locations. The semantic reviewer compares the death event location with `solution.location`. A building and one of its rooms can be compatible. The reviewer must flag unresolved contradictions as blocking. Mocked tests verify the instructions and rejection path. Only live testing can assess how reliably the reviewer recognizes contradictions.

Review uses the same victim, suspect and clue allowlists as public serialization. The full solution and interview bank remain available for consistency and path checks. Only the chosen replies count as interview evidence. Literal disclosure checks cover embedded short explanations, crime sequences and distinctive multiword replies. They cannot detect all paraphrases. A correction must still change the case after catalogue descriptions are restored.

## Offline verification

After the four audit corrections, nine new pipeline tests brought the suite from 328 to 337 passing tests. All 46 pipeline tests passed independently. The Django system check reported zero issues.

The stabilization baseline was 310 passing tests. All 12 retry tests and six endpoint acceptance tests passed. The full suite passed 328/328 in 1.669 seconds with zero system check issues. The tests use scripted providers, simulated waits and Django's test database. An existing status-code fixture now supplies an excessive Retry-After and asserts no sleep to preserve its single-attempt check. Missing-header recovery has separate coverage. No live request was made.

Coverage includes complete 3/4/5 suspect responses, invalid counts, references, duplicate IDs, artwork and demographics, chronology, confirmed location conflicts versus intentional lies, missing rounds or answers, literal leaks, legacy generation rejection, review citations, malformed output, provider failures, structural and semantic repairs, failed reverification, call limits, persistence, session isolation, CSRF, choice locking, journal, accusation and reveal. These are orchestration tests. Model quality and actual case fairness have not been measured.

From echoes_backend:

```powershell
.\env\Scripts\python.exe manage.py check
.\env\Scripts\python.exe manage.py test detective.test_rate_limit detective.test_backend_acceptance -v 2
.\env\Scripts\python.exe manage.py test
```

## Semantic verification and request size

Verification and reverification receive the full allowlisted case and private solution, including the timeline, clue links, all interview options and emotions. Each selected clue already carries its catalogue description. Review adds five environments keyed by image ID and the assigned portrait descriptions and age groups. Suspect IDs connect portraits to demographic assignments in solution.people. Generation and correction retain the candidate pool. Only initial public facts and answers on a legal path count as evidence.

The reviewer sees illustrative PASS and FAIL objects and must check its own citations. A PASS still requires all supporting evidence, a complete legal path, and literal selected clue and question IDs in support. Python rejects missing or invalid citations and truncated output. It does not fill in missing references. One targeted correction remains available for eligible blocking issues.

`AI_VERIFICATION_MAX_TOKENS` sets the per-call output cap for verification and reverification, including their retries. The default is 1,500. Use a positive integer up to the configured provider cap. Invalid values fall back to 1,500. Generation and correction keep 12,000 on Groq and 8,196 on Gemini. Each review override applies only to that call. If a detailed review is truncated, inspect the finish reason and usage before adjusting this setting.

On HTTP 413, check the stage in the server's generation metrics. Look for provider, model, error type, status, attempt number, prompt_characters, output_token_budget, requested_tokens, token_limit and limit_category. A preceding 429 retains its status, type, wait and retry counts. Token diagnostics use explicitly labelled counts or unambiguous token quota messages. Unknown values remain null. HTTP 413 ends the request. A preceding 429 alone cannot establish why it failed. Prompt characters and configured output caps do not establish provider token accounting.

### Reviewer paths, selections and alibis

Review paths use zero-based indices. Python accepts `suspects.0.profile`, `suspects[0].profile`, `suspects.suspect_1.profile` and corresponding clue forms. Entity IDs must match exactly one record. Nested indices such as `solution.people.suspect_1.rounds[0][0].answer` resolve to dot notation. Correction still requires the exact authorized canonical paths.

A PASS may supply the original flat question ID list or a `question_ids` object keyed by every suspect ID. Each value contains three one-based option numbers in round order. For example, `[2,1,3]` selects the second, first and third options from the respective rounds. Python looks up the actual IDs before validating citations. A FAIL can report no path with `[]` and must identify a blocking issue.

An alibi copying its own suspect's complete answer can use the single correction attempt to reword the public claim. Unresolved copies still fail validation. Other suspects' copied replies and literal leaks of solution reasoning, culprit ID, crime sequence, concealed information or private explanations remain disallowed. Semantic review remains mandatory.

### Earlier offline verification benchmark

The pre-change baseline was 357 passing tests. The 15 new tests in `detective.test_semantic_verification` passed, as did the full 372-test suite and Django system check. To run just the new tests from echoes_backend, use `.\env\Scripts\python.exe manage.py test detective.test_semantic_verification`.

The same validated `complete(create_test_case_data(), size)` fixtures produced identical case JSON before and after the review changes. The full review prompt includes instructions and artwork. Word counts use Python whitespace splitting. No compatible local tokenizer was available. These figures do not measure live tokens, review quality, throughput or reliability.

| Suspects | Characters before → after | Reduction | Words before → after | Reduction | Evidence records before → after | Q&A pairs retained | Groq review output cap before → after |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3 | 15,864 → 12,332 | 22.26% | 1,588 → 1,040 | 34.51% | 28 → 5 | 27/27 | 12,000 → 1,500 |
| 4 | 18,022 → 14,460 | 19.76% | 1,789 → 1,230 | 31.25% | 28 → 5 | 36/36 | 12,000 → 1,500 |
| 5 | 20,180 → 16,592 | 17.78% | 1,994 → 1,424 | 28.59% | 28 → 5 | 45/45 | 12,000 → 1,500 |

### Groq stage temperatures

Groq uses `AI_GENERATION_TEMPERATURE` (0.8) for generation, `AI_VERIFICATION_TEMPERATURE` (0.2) for both reviews and `AI_CORRECTION_TEMPERATURE` (0.3) for correction. Each optional value accepts finite numbers from 0 through 2 inclusive. Missing, empty, malformed or out-of-range values use the stage default. Set all three to `0.2` in the server terminal before starting Django to restore the previous behavior for that session.

The stage metrics record the requested `temperature`. Retries reuse it. Gemini and the shared provider defaults remain at 0.2.

For the next controlled benchmark, set `$env:AI_GENERATION_TEMPERATURE = '0.6'`, `$env:AI_VERIFICATION_TEMPERATURE = '0.2'` and `$env:AI_CORRECTION_TEMPERATURE = '0.3'` in window A before starting Django. This session override leaves the 0.8 generation default intact. Its effect is unverified.

## Manual acceptance | Requires owner authorization for one live generation

Use two PowerShell windows. Window A starts Django with the existing GROQ_API_KEY in the environment or backend .env. Keep credentials and cookies private. These process-local settings show the default retry budgets.

```powershell
Set-Location 'C:\Users\poona\Echoes-Of-Deception\echoes_backend'
$env:AI_PROVIDER = 'groq'
$env:AI_VERIFICATION_MAX_TOKENS = '1500'
$env:AI_MAX_RETRY_WAIT_SECONDS = '65'
$env:AI_MAX_TOTAL_WAIT_SECONDS = '120'
$env:AI_REQUEST_TIMEOUT_SECONDS = '420'
.\env\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
```

In window B keep the same WebSession for the whole case. Generation accepts `{}` and is CSRF-exempt. It creates the play session on success. Run this block once only after approval for live provider usage. A single POST can cause multiple billed attempts. Stop on failure and review the server metrics.

```powershell
$ErrorActionPreference = 'Stop'
$api = 'http://127.0.0.1:8000/api'
Invoke-RestMethod "$api/health/"
$web = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$timer = [Diagnostics.Stopwatch]::StartNew()
try {
    $case = Invoke-RestMethod "$api/cases/generate/" -Method Post -WebSession $web -ContentType 'application/json' -Body '{}' -TimeoutSec 960
} finally {
    $timer.Stop()
    Write-Host "Generation round trip in seconds" $timer.Elapsed.TotalSeconds
}
$url = "$api/cases/$($case.id)"
$public = Invoke-RestMethod "$url/" -WebSession $web
if (($public | ConvertTo-Json -Depth 8 -Compress) -ne ($case | ConvertTo-Json -Depth 8 -Compress)) {
    throw 'Public retrieval differs from generation'
}
$public | ConvertTo-Json -Depth 8
$state = Invoke-RestMethod "$url/investigation/" -WebSession $web
$headers = @{'X-CSRFToken' = $web.Cookies.GetCookies([uri]"$api/")['csrftoken'].Value}
$state | ConvertTo-Json -Depth 8
```

Expect a 201 on generation, then 200 on retrieval. Compare IDs and public fields. Expect 3–5 suspects, five clues, an empty journal and three questions per suspect for the first round. Neither initial response should contain answers or a solution. The investigation endpoint sets the CSRF cookie. Unity must retain cookies and send the same CSRF header on the two new state-changing endpoints.

Continue in window B. An interrogation body looks like `{"question_id":"s1r1q1"}`. Use an ID currently offered by the server. Enter IDs as printed. Check that only the selected reply and emotion appear, the same suspect advances a round and the other suspects keep their choices. This walkthrough exercises all rounds, producing 9–15 journal entries. An earlier accusation is allowed.

```powershell
while ($state.journal.Count -lt (3 * $case.suspects.Count)) {
    $state.available | ConvertTo-Json -Depth 6
    $id = Read-Host 'Question ID from an available round'
    $body = @{question_id=$id} | ConvertTo-Json -Compress
    $answer = Invoke-RestMethod "$url/interrogate/" -Method Post -WebSession $web -Headers $headers -ContentType 'application/json' -Body $body
    $answer | Format-List
    $state = Invoke-RestMethod "$url/investigation/" -WebSession $web
    $state.journal | Format-List suspect_id,round,id,question,answer,emotion
}
```

Review the journal again and choose a suspect in window B. An accusation body looks like `{"suspect_id":"suspect_1"}`. The accusation is final. Its response and the subsequent investigation GET provide the solution.

```powershell
$state = Invoke-RestMethod "$url/investigation/" -WebSession $web
$state.journal | Format-List suspect_id,round,id,question,answer,emotion
$case.suspects | Format-Table id,name
$accused = Read-Host 'Final suspect ID, irreversible'
$body = @{suspect_id=$accused} | ConvertTo-Json -Compress
$result = Invoke-RestMethod "$url/accuse/" -Method Post -WebSession $web -Headers $headers -ContentType 'application/json' -Body $body
$result | Format-List
$closed = Invoke-RestMethod "$url/investigation/" -WebSession $web
$closed.solution | Format-List
Invoke-RestMethod "$url/" -WebSession $web | ConvertTo-Json -Depth 8
```

Expect correct, culprit_id, explanation, evidence_ids and actual_sequence after accusation. No full answer bank or review data. The public case must remain sanitized. Stale questions and repeated accusations should return 409. A separate session cannot play the case. Read the explanation against the evidence and actual journal, and check character voice, artwork, witness access, period details and whether another legal path was needed.

## Performance and remaining risk

Window A logs `calls` for logical stages (normally two, three with structural repair, four with semantic repair). `provider_attempts` counts model invocations including `rate_limit_retries`, at most eight attempts. Groq has SDK retries disabled. The installed Gemini adapter receives one total SDK attempt per production invocation. Recheck this mapping after SDK upgrades. These counters measure calls to the provider client, not network packets.

Only HTTP 429 can trigger one retry per stage, using the same client and prompt. Known daily or oversized requests fail immediately. Retry-After accepts seconds or HTTP dates. Fractional seconds round up. Missing or invalid headers use 60 seconds. Excessive waits fail without sleeping. The following environment variables accept whole seconds from zero through the listed ceiling. Invalid settings revert to defaults.

| Variable | Default | Ceiling | Scope |
|---|---:|---:|---|
| AI_MAX_RETRY_WAIT_SECONDS | 65 | 300 | One wait |
| AI_MAX_TOTAL_WAIT_SECONDS | 120 | 600 | All waits in the request |
| AI_REQUEST_TIMEOUT_SECONDS | 420 | 900 | Generation deadline from view entry |

Each SDK timeout is capped at 180 seconds or the remaining budget, whichever is shorter. Late provider results are rejected. Synchronous SDK operations, scheduling and database writes can extend wall time beyond the deadline. Set deployment timeouts accordingly. `wait_seconds` records scheduled sleep, `provider_seconds` measures invocation time excluding sleep, and `total_seconds` includes validation and persistence. Stage entries include attempts, finish reason, available token usage and failure metadata. Window B measures elapsed HTTP time.

The latest stabilization changes have only been tested offline. The malformed live paths and overlapping text were unavailable. The reviewer can still miss a contradiction, cite weak support or exceed the output cap. Literal checks cannot detect all paraphrased spoilers. A second HTTP 429 ends the stage. The existing quota classifier can also suppress a retry when a temporary limit message mentions available daily quota. This was reproduced with synthetic wording and has not been established as the cause of a live failure.
