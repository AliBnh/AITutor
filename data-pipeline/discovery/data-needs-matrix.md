# Whole-application data needs and source boundaries

This is a coverage plan, not a claim that Alloschool supplies every field or that discovered material is publishable.

| Application need | Alloschool evidence/source | Processing or additional source required | Readiness gate |
|---|---|---|---|
| Full-year chapter navigation | 15 chapter sections and 15 premium document rows | Preserve observed labels; map to agreed chapter IDs and semesters | All chapters represented; no invented categories |
| Official permitted concepts and methods | Course structure is evidence of organization, not official authority | Versioned ministry syllabus/orientations and explicit skill/method boundary decisions | Official reference provenance verified before claiming strict curriculum compliance |
| Skill taxonomy | Course headings and exercise tasks can seed candidates | Curate granular skills; stable codes; map many-to-many to chapters | Nonempty valid membership and scope rationale |
| Prerequisite graph | Revision section and mathematical dependencies suggest candidates | Explicit pedagogical curation; distinguish prerequisites from co-practice; SCC rules | Cycles and external prerequisite tests; no invented dependencies presented as official |
| Definitions, theorems and summaries | Courses, summary PDFs and HTML slides | Preserve assumptions, figures and examples; synthesize only with derived provenance | Mathematical fidelity and curriculum checks |
| Practice statements | Corrected/uncorrected sheets, mixed courses and semester tests | Split pages into exercises/questions without losing givens or figures | Complete statements, source locators, skills |
| Worked solutions | Corrected sheets, separate correction resources, worked examples | Verify statement-correction matching; uncorrected sheets need separately authored solutions | Source or derived provenance + correctness validation |
| Scoring criteria and partial credit | Some test papers may show item marks; not equivalent to a full criterion rubric | Independently authored/reviewed criteria, allowed alternatives and error-follow-through policy | Exact totals, criterion evidence rules, validation; do not invent official barèmes |
| Three progressive hints | Solutions/examples are inputs; no explicit standard 3-level hint bank observed in the index | Author/derive concept clue, method hint and first-step starter; prevent answer leakage | Validate each level; static first, AI fallback per approved contract |
| Symbolic verification specifications | Source equations and solutions | Safe declarative rules with domains/assumptions and applicability | Equivalent, wrong, unsupported and domain-edge cases |
| Geometry/proof evaluation | Geometry documents and figures | Narrative rubric, required logical evidence and evaluated proof checks | No automatic pass merely because SymPy is not applicable |
| Glossary and notation | `element/98475` (Ar-Fr lexicon), `element/98792` (symbols) | Preserve Arabic/French mapping, directionality and symbol semantics | Verify original pages and extracted terms |
| Remediation | 14 3AC revision entries | Map only justified prerequisites; retain original level labels | Explicit scope decision; no blanket TC tagging |
| Multi-chapter practice | Semester test sections and six premium test documents | Question-level chapter/skill mapping; correction pairs and marks | Avoid chapter-based duplicate storage |
| Videos | YouTube entries and premium video links | Optional metadata/link catalogue; inspect access, language and pedagogical fit | No assumption of transcripts or permission to download/reuse |
| National/regional examinations | No dedicated such category in the observed target-course index | Do not import Bac-level material to fill a target quota; verify relevance independently | Verified TC relevance or explicit exclusion |
| Figures, graphs, tables | HTML image links, PDF graphics and tables | Preserve immutable assets and locators; retain tabular structure | Exercise remains interpretable without guessing omitted visuals |
| Golden evaluation set | Sources can supply prompts/corrections only | Independently marked ordered learner submissions, alternative methods, partial/wrong/inconclusive cases | Held-out split by exercise/source family; no RAG leakage; representative counts and uncertainty |
| Accounts, consent/privacy policy | Not source acquisition data | Product/security contracts and runtime user actions | No scraped student data |
| Submissions, feedback and mastery | Not supplied by website | Application-generated records; pinned versions, final-only updates | Ownership, revision, outbox and replay tests |
| Recommendations | Published bank and runtime mastery | Existing-first selection, then validated generation | All linked skills and prerequisite eligibility checked |
| Publication and operational audit | Not supplied by website | Validation history, model/parser/schema versions, checksums, receipts, retry/recovery state | Every published record traceable; failures excluded |

## Candidate source priority

1. Native HTML/MathML documents for recoverable structure, together with original figures and PDF counterparts.
2. Text-based corrected PDFs and matched exercise/correction pairs.
3. Summary/course PDFs and cross-chapter tests, preserving geometry diagrams and tables.
4. Uncorrected sheets as unpublished statement candidates until separately validated solutions/rubrics exist.
5. Prerequisite revision and glossary as separately tagged supporting corpora.
6. Video metadata as optional enrichment; not a dependency for the first polynomial PoC.

This priority is extraction-oriented. It does not imply HTML content is more correct, a correction is complete, or an advertised free document has unrestricted redistribution rights.

## Evaluation data that acquisition cannot produce automatically

For each held-out case retain exercise/scoring version, ordered working, criterion reference scores, supporting line references, symbolic expected outcomes, error categories, reviewer/provenance and adjudication notes. Include alternative valid methods, correct answers with invalid reasoning, partial work, omitted steps, domain exclusions, malformed notation, unsupported proofs and out-of-program methods. Keep synthetic cases identifiable. Split duplicates/variants together across train/tuning/held-out partitions.

Measure exact total-and-criterion agreement, false acceptance among reference-incorrect symbolic steps, provisional rate and coverage by chapter/problem type. A source solution, model confidence or a small passing fixture set cannot establish the <1% false-positive requirement.
