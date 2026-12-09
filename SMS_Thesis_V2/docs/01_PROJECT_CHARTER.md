# 01 | Project charter
**Version 2.0 • Proposed for review • Owner: thesis student/team (TBD)**

## 1. Executive summary
The proposed system centralizes academic administration and student performance monitoring for a Cambodian private school. It connects student registration, academic structure, classroom scheduling, attendance, grading and report publication in one bilingual application. Role-based and object-level authorization, auditable corrections and a recoverable database protect school records. The thesis will evaluate whether defined workflows are more consistent, efficient and secure than the school's current workflow. The original playbook proposed a production-ready, Zero Trust system and two curriculum tracks; V2 narrows the required release to a realistic single-school K–12 prototype and treats production readiness as a separately tested deployment gate.

## 2. Problem statement and hypotheses
These are hypotheses to validate during interviews, not facts established about a named school:
- H1: dispersed paper or spreadsheet records increase repeated entry, missing information and inconsistent student histories.
- H2: manual timetable planning can create teacher, room and class conflicts.
- H3: manual score aggregation and grade changes can cause inconsistent results and limited traceability.
- H4: students and guardians may lack timely access to attendance and approved academic results.
- H5: sharing spreadsheets or using broad system privileges may expose records to unauthorized users.

Collect anonymized existing process examples, identify actors and baseline timings, confirm scope with a supervisor and school representative. Document contradictory evidence rather than assuming every hypothesis is true.

## 3. Objectives and proposed success criteria
| ID | Objective | Measurement at acceptance |
|---|---|---|
| O1 | Centralize student and academic records across terms | Complete registration → enrollment → transfer → promotion scenario; histories preserved; no duplicate active K–12 placement |
| O2 | Improve scheduling integrity | Every defined teacher, room and section conflict test detected; adjacent slots accepted |
| O3 | Improve attendance and grading consistency | Reference cases match validated school calculations; no attendance inferred from missing data |
| O4 | Protect records and preserve accountability | All defined negative-access tests pass; audit evidence for grade and attendance corrections; no exposed secrets |
| O5 | Improve access and usability | Representative users complete agreed tasks; bilingual UI and PDF checked; report retrieval restricted to authorized people |
| O6 | Demonstrate engineering and evaluation | Versioned SRS, ERD, test evidence, usability findings, deployed demonstration and documented limitations |

Targets and timing benchmarks are proposed, not results. See document 10 for evaluation protocol.

## 4. Stakeholders and responsibilities
| Stakeholder | Needs | Responsibility / participation |
|---|---|---|
| Thesis student/team | Achievable scope; reproducible build; evidence | Own implementation, requirements, testing and documentation |
| Thesis supervisor | Appropriate academic rigor and feasible scope | Approve thesis scope, research method and release evidence |
| School principal/sponsor (TBD) | Reliable academic records; governance | Confirm school authorization, priorities and policy owners |
| Super admin | Manage identity, privileges, policies and audit | Validate identity and security requirements |
| Academic admin | Enroll, schedule, approve results, manage exceptions | Validate workflows and grading policies; sign off UAT |
| Teacher | Fast attendance, usable gradebook and schedule | Validate classroom workflow and mobile usability |
| Student | View own schedule, attendance and published results | Validate read-only portal usability |
| Parent/guardian | View authorized child records and reports | Validate guardian linkage and multi-child navigation |
| IT/operator (may be super admin) | Backup, restore, monitoring, controlled access | Validate deployment and recoverability |

RACI (R responsible, A accountable, C consulted, I informed): Scope: student R / supervisor A / school C. Academic rules: academic admin R / school sponsor A / teacher C / student I. Technical design: student R/A / supervisor C / IT C. UAT: academic admin and student R / sponsor A / role representatives C. Research ethics: student R / supervisor or university approval authority A / school C. Release: student R / supervisor A for thesis demo; school sponsor A for any later live pilot. Named owners TBD.

## 5. Scope and prioritization
**P0 must-have:** identity, admin MFA/step-up and five roles; separate school profiles and accounts; student/guardian linkage; academic years and terms; K–12 grade levels, curricula, subject offerings, sections and classroom capacities; registration, enrollment and transfers, annual promotion/history; teaching assignments; calendar cancellation/holidays; weekly timetable with conflict detection; session-based attendance; assessment and gradebook; submission, return, approval, publication and correction; configurable versioned policy; dashboard basics; bilingual individual report card; read-only student/parent portals; audit, automated tests and reproducible demo deployment.

**P1 conditional:** CSV bulk onboarding, parent leave requests, announcements/notification inbox, bulk class PDFs, short-course prototype, richer analytics. Prefer safe CSV import before adding secondary curriculum features. Security authorization, CSRF, password hashing, access tests, admin MFA/step-up and audit are P0, never optional for the target release. No live deployment if any are incomplete.

**P2 deferred / explicitly excluded:** finance, tuition, payments, accounting, payroll, library, transport, LMS, chat/SMS/Telegram, native apps, multi-school/campus tenancy, automatic timetable optimization, AI predictive analytics, facial recognition, government data integration. No automatic sending of reports to third parties.

## 6. Deliverables and milestones
| Gate | Deliverable | Acceptance owner |
|---|---|---|
| G0 end sprint 1 | Charter/SRS approved; academic policies and ethics decision logged; prototypes reviewed | Supervisor + academic admin |
| G1 end sprint 2 | Foundation, test DB and authenticated authorization baseline | Student + technical reviewer |
| G2 end sprint 3 | School structure, profiles and enrollments work end-to-end | Academic admin |
| G3 end sprint 4 | Conflict-free timetable and attendance workflow | Teacher + academic admin |
| G4 end sprint 5 | Validated gradebook, approved result and report | Academic admin |
| G5 end sprint 6 | Integrated portals, dashboards and role checks | Representative users |
| G6 end sprint 7 | UAT, security regression and documented evaluation | Supervisor + school reviewer |
| G7 end sprint 8 | Reproducible demo, restore exercise, thesis and defense | Supervisor |

## 7. Constraints and assumptions
- 16 weeks / eight two-week sprints; planning assumes one developer or a small team, not known capacity. Confirm deadline and weekly availability; revise estimates after first sprint.
- One private school, one campus, no finance. Responsive browser application; Khmer and English interface. No app-store delivery.
- K–12 grade/stream configuration follows school-validated requirements; no unverified numeric policy or report template is declared official. Short courses are not required for acceptance.
- School time zone `Asia/Phnom_Penh`; real student data is not used in development. Use synthetic or appropriately authorized, minimized/de-identified evaluation data.
- A supervisor may impose a different thesis chapter structure, methodology, language or required technology; revise baseline before implementation.
- A student may be registered without a login; guardian access requires verified authorized relationship, not just claimed family name.

## 8. Governance and change control
Version controlled documents and code; use issues with requirement IDs and pull requests. Record proposed change, reason, impact on FR IDs, schema/security, effort, evidence, decision owner and approval. Prioritize by value, dependency, privacy/security and deadline. Freeze core scope after G0; defer additions that threaten release gates. Weekly review: progress against planned stories, defects, risks, blockers, demo and decisions; at each sprint review record acceptance and unresolved issues. Never erase past published results to accommodate a late rule change.

## 9. Risk register
| Risk | Probability / impact | Mitigation | Owner / trigger |
|---|---|---|---|
| Unverified grading rules | High / High | Obtain school-approved calculation examples and report specimen; version policy | Academic admin; before G4 |
| Scope creep | High / High | P0-first, conditional P1 cutoff at G5; remove extensions before core | Student; backlog exceeds capacity |
| AI-generated defects or inconsistent schema | High / High | Small prompts, tests, review, migration discipline; no silent changes | Student; every PR |
| Unauthorized student data exposure | Medium / High | Synthetic data, object-level policies, negative tests, restricted exports and logs | Student/IT; any access failure blocks release |
| Weak Khmer PDF rendering | Medium / High | Early sample render and native Khmer reviewer | Student; sprint 1 spike |
| Schedule collision under concurrency | Medium / High | Transaction locks and PostgreSQL integration tests | Student; sprint 4 |
| Missing real users for evaluation | Medium / High | Seek approval early; document sample and limitations; fallback expert walkthrough | Supervisor; sprint 1 |
| Deployment/restore failure | Medium / High | Rehearse on clean environment; encrypted backup and restore drill | IT/student; sprint 7–8 |
| University deadline changes | Medium / High | Confirm dates and protect final writing weeks | Student/supervisor; weekly review |

## 10. Approval
Student/team: TBD • Supervisor: TBD • School sponsor: TBD • Date: TBD. All rules labeled proposed remain provisional until their decision owner signs off. See `11_DECISIONS_REFERENCES.md`.
