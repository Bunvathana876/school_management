# 10 | Thesis research methodology and evaluation plan
**Proposed academic design — requires university/supervisor approval. No participants recruited or results collected.**

## 1. Working title and abstract outline
Design and Implementation of a Secure Web-Based School Management System for Private Schools in Cambodia.

Proposed abstract structure (write actual results after evaluation): problem/context; objective; method (requirements elicitation, iterative design/implementation, scenario-based verification and usability evaluation); key system functions; actual measured results; limitations and conclusion. Avoid calling the prototype production-ready or claiming full NIST Zero Trust certification. Use “Zero Trust-inspired resource authorization” where appropriate.

## 2. Research questions, objectives and hypotheses
| RQ | Research question | Objective | Evidence |
|---|---|---|---|
| RQ1 | What academic record and scheduling needs are identified by representative stakeholders? | O1, O2 | Approved interview notes, process maps, validated requirements |
| RQ2 | Can the implemented workflow detect defined schedule conflicts and compute consistent school-approved grades? | O2, O3 | Controlled reference cases and discrepancy analysis |
| RQ3 | Does the prototype enforce defined role/object restrictions and trace corrections? | O4 | Negative-access matrix, transaction/audit tests and limitations |
| RQ4 | How do representative users experience task completion and accessibility compared with existing procedure? | O5 | Task outcomes, timing, error count, survey, qualitative feedback |
| RQ5 | Can the project be reproduced and restored under defined demo conditions? | O6 | Deployment and restore logs, recovery times |

Do not claim a causal improvement without an appropriate study design; exploratory evaluation of a prototype is a reasonable thesis scope. H1–H5 in charter are starting hypotheses, not observed findings. A validated school policy is needed for a claim of academic accuracy in that school; otherwise only verify synthetic reference rules.

## 3. Methodology
A proposed applied software engineering/design-science-inspired study: (a) identify problem and gather requirements; (b) design artifact, models and prototypes; (c) implement incrementally; (d) demonstrate realistic synthetic scenarios; (e) evaluate against functional, security, usability and performance requirements; (f) reflect, document limitations and future work. Explain actual development process and why modular monolith and iterative delivery fit project constraints. Adjust to required university methodology (e.g., design science, case study, Agile/SDLC) after supervisor review. Do not label full Scrum unless team and events support it.

### 3.1 Requirements gathering and sampling
Proposed purposive sample: one academic administrator, one identity/IT admin, 2–4 teachers, and 2–4 adult students or authorized adult guardians where feasible; actual participants and sample size depend on approval, not confirmed. Minimize recruitment of minors; if student participants are minors, only with required university/school and guardian consent/assent. Use adult proxy walkthrough where appropriate and disclose limitation. Obtain approval before contact, recording or collecting data. No identifiable student records in thesis appendix. Capture role/context, date, questions and anonymized observations; separate consent from notes. Triangulate interviews with authorized anonymized forms, report specimens and policy documents. Member-check business rules with school owner. If access unavailable, use synthetic scenario/expert review and report the lack of real-user evidence; do not invent responses.

### 3.2 Interview guide (semi-structured, adapt with approval)
**Academic admin:** How are students registered? What fields/IDs required? How are terms, grades, streams and subjects configured? How are transfers and yearly progression handled? What makes a class full? How are teachers assigned? How are timetable conflicts discovered? What attendance statuses, grace periods and excused rules apply? What are exam weights/maxima/coefficient, missing/retake, rounding, rank and promotion rules? Who approves/publishes/changes results? What is report format and who may download? Which tasks take most time? Which are most important for MVP?

**Teachers:** Describe typical schedule and attendance workflow; when are absences corrected? Which devices/connectivity used? How do you enter monthly and semester scores? How are absent/missing assessments treated? What causes errors/rework? What information should teacher see or not see? What mobile controls and feedback are useful?

**Super admin/IT:** How are logins created/recovered, roles approved and disabled? What is the guardian verification process and access revocation? What data is sensitive and what must not be logged? What backup/recovery and access controls are expected? Who owns hosting and incident response?

**Student/guardian:** How do you receive schedules, attendance and official grades now? What is difficult to find or understand? Which language/device preferred? What should be visible, private and timely? Would child switching and reports help? Avoid asking for personal grades or identifying children.

Interview output template: participant pseudonym/role, approved date/context, observation, pain point, supporting artifact (anonymized), candidate FR, priority, confirmation owner, decision ID. Validate contradictions rather than forcing consensus. No raw personal data in Git.

## 4. Evaluation design
### 4.1 Controlled task comparison
Where permission and comparable baseline exist, ask representative staff to complete equivalent synthetic tasks using existing procedure and prototype. Keep task data, complexity, device, instruction and success definition equivalent; counterbalance order where feasible to reduce practice bias. If baseline cannot be reproduced, measure prototype alone and report descriptive results. No real grades used. Use stopwatch or scripted timing from clear start/end; track completion, errors, assistance and comments. Avoid coercion; allow withdrawal.

| Task | Role | Start → success criterion | Metric |
|---|---|---|---|
| UAT-01 | Super admin | Provision account → authorized activation; deny disabled session | Completion, time, errors, access evidence |
| UAT-02 | Academic admin | Register synthetic student and place in eligible section | Time, successful placement, no duplicate |
| UAT-03 | Academic admin | Add conflicting and adjacent timetable slots | Correct rejection/acceptance, time |
| UAT-04 | Teacher | Mark complete roster on mobile and submit | Time, mark accuracy, assistance, errors |
| UAT-05 | Teacher/admin | Enter mixed-max scores, submit, return/approve, publish | Reference average match, workflow success, time |
| UAT-06 | Academic admin | Transfer student and review preserved history | Correct date/history, success |
| UAT-07 | Student/guardian | Locate own/linked published report, switch child; invalid link test by researcher | Task success, time, permissions evidence |
| UAT-08 | Operator | Restore demo backup | Restore success, elapsed time, integrity |

Record task ID, pseudonym/role, method, device, order, start/end, duration seconds, success yes/no, errors, assistance, issue, optional anonymized feedback. Don't convert an uncompleted task into a successful time; report failure separately. Report median/range and sample size; use paired comparisons only for paired observations. Relative time change = `(baseline - prototype)/baseline × 100%` only if baseline >0 and comparable. No invented data or broad population generalizations from small purposive sample.

### 4.2 Proposed measurable success criteria
| Metric | Proposed target / method |
|---|---|
| Grading accuracy | 100% matching validated reference cases (specify count and policy) |
| Conflict detection | All defined collision cases rejected; all defined nonconflicts accepted |
| Authorization | 100% of defined negative tests denied and valid cases permitted; not proof no vulnerability exists |
| Workflow integrity | All P0 acceptance cases with evidence; no duplicate/partial published results in tested scenarios |
| Task success | Proposed ≥90% completion of selected role tasks; report actual denominator and assistance |
| Task efficiency | Describe paired completion times, median/range and errors; avoid target until baseline confirmed |
| User feedback | Proposed median ≥4/5 on ease/clarity of selected questions; report distribution/sample size |
| Performance | Defined synthetic p95 ≤2s common reads, under documented hardware/workload (NFR-09) |
| Localization | Core labels reviewed; test Khmer roundtrip and PDF visual quality; record issues |
| Recovery | Restore succeeds in isolated DB; compare actual RPO/RTO with proposed 24h/4h |

### 4.3 Short usability questionnaire (custom, not validated SUS)
After each relevant task ask participants to rate 1 Strongly disagree, 2 Disagree, 3 Neutral, 4 Agree, 5 Strongly agree, N/A Not applicable. Statements: Q1 I could find the needed action. Q2 Labels and instructions were clear. Q3 I could complete the task without unnecessary steps. Q4 Error messages helped me correct mistakes. Q5 I could understand the displayed attendance or grade result. Q6 The interface was usable on my device. Q7 I felt confident I was viewing the appropriate records. Q8 Khmer/English text was readable (if tested). Open questions: What was most useful? What was confusing? What should be changed? What was missing? Report each question's responses/median and N/A counts; don't claim validated psychometric scale. If supervisor requires SUS, obtain official 10-item instrument and scoring instructions separately; don't label this custom survey SUS.

### 4.4 Security evaluation scope
Use controlled synthetic environment; selected OWASP ASVS application controls relevant to authentication, authorization, session, validation, data protection, logging and deployment. Record exact control selection/version and evidence; no claim of ASVS certification. NIST SP 800-207 as conceptual framework, identify which ideas adapted (explicit resource access, least privilege, verify sessions); limitations: no enterprise device posture, dynamic network policy, continuous external trust signals or independent assessment. Only test own authorized application. Never scan school systems without written permission. Report threat model, tests and residual risks.

## 5. Ethics and data management
Obtain university and school authorization; document consent and withdrawal, minimal role information, secure storage, retention and deletion plan; no recordings without explicit permission. Use synthetic names, scores, attendance and accounts for code, screenshots and demos; do not use real minor data. Do not upload school records or credentials to AI coding agents. Remove identifiers from feedback and quotations; participant quotations only with consent and anonymization. Store research notes separately with restricted access. Report sample limitations, missing data and conflicts; no fabricated interview findings. Any live deployment requires school legal/privacy review and permission; this plan is not a legal compliance assessment.

## 6. Proposed thesis chapter outline
1. **Introduction:** Cambodian private school context (cited sources and verified school observations), problem, research questions/objectives, scope, significance and limitations.
2. **Literature review:** school information systems, academic records and scheduling, database integrity, role/object-level authorization and Zero Trust principles, comparable existing systems (research with citations), Khmer localization; identify research gap without unsupported claims.
3. **Methodology:** requirements elicitation, participant ethics, iterative development, design choices, evaluation protocol, data/metrics and threats to validity.
4. **Analysis, design and implementation:** business processes, SRS, use cases, ERD, architecture, security, five role screenshots, code implementation and migration/testing evidence. Clearly distinguish designed vs implemented features.
5. **Results and discussion:** actual acceptance/test results, grade/schedule examples, negative access tests, performance, UAT, comparative task outcomes if available, qualitative feedback, failure analysis, limitations and interpretation against RQs.
6. **Conclusion and recommendations:** evidence-backed answer to questions, contributions, limitations, future P1/P2 scope. References and appendices: approved instruments, traceability, test register, deployment guide, synthetic report and diagrams. Follow university's template and citation style; chapter count not confirmed.

## 7. Evidence templates and defense plan
- Requirements evidence: FR, stakeholder/source, decision, approval/date, change history. Test evidence per doc 09. Result table placeholders: metric/test, expected, actual (blank until executed), sample, environment, evidence, interpretation. UAT log above. Use anonymized observations, not identifying raw records.
- Defense narrative (10–15 min proposal, confirm duration): problem and scope; objective/RQs; workflow/architecture/ERD; live synthetic demo (admin enrollment, timetable conflict, teacher attendance/gradebook, admin approval/publish, parent report and denied unrelated child); evidence and results; limitations/future work. Prepare fallback screenshots or local demo; do not rely on internet. Demonstrate specific grade calculation and role/object denial. Practice questions: why Flask/PostgreSQL? why separate user/profile? how does transfer preserve history? what is Zero Trust-inspired vs compliant? how are grades validated? what happens if backup fails? what is thesis contribution beyond CRUD? answer with actual evidence.
