# 05 | UI/UX specification and wireframes
**Proposed UX • synthetic data only • interactive prototype at `../wireframes/index.html`.** Open the HTML file locally in a modern browser; use the role switcher and sidebar. Role switcher is prototype-only and must not exist in deployed app. Clickable screens illustrate layout/navigation and mock states, not actual auth, persistence or PDF generation.

## 1. Design goals
1. Fast, readable academic operations with minimal clicks; attendance is mobile-first. Keep forms task-oriented rather than generic admin CRUD.
2. Show what matters to each role; do not expose prohibited records in navigation, counts, search or exports. Server still authorizes all actions.
3. Khmer/English localization from first sprint. Use local licensed Noto Sans Khmer or equivalent; real translations reviewed by Khmer-speaking school user. UI prototype English-first with sample Khmer names; translation is a deliverable, not complete.
4. Responsive web: desktop sidebar and main workspace; compact drawer/stacked cards for mobile, sticky submit controls only if not covering inputs. Test 360, 768 and 1440px widths. No native mobile app.
5. Clear state and feedback; no color-only communication. Preserve user inputs on validation failure; disclose irreversible publication and correction effects before confirmation.

## 2. Visual design system (proposed)
| Token | Specification |
|---|---|
| Brand | Deep navy #172B45 sidebar/header, teal #087E8B primary action, restrained accent |
| Surface | Page #F5F7FA, cards white, border #D9E2EC, text #172B45; verify contrast |
| Status | Text + icon/chip: Draft (neutral), Submitted (blue), Approved (teal), Published (green), Locked (gray), Conflict/Error (red), Warning (amber). Do not imply success from color alone |
| Type | Noto Sans Khmer + system sans fallback; 16px base, 14px table metadata, 24–28px screen headings, 1.55 line height for Khmer |
| Spacing | 4/8/12/16/24/32px scale, 8–12px card radius, generous form labels and keyboard focus |
| Layout | Sidebar 240px desktop; content max-width ~1440px; forms max 760px; tables horizontal scroll with row actions visible or cards on mobile |
| Interaction | Primary action per view; clear disabled state, reasons and confirmation; pagination/filter query retained; form status `aria-live` |

## 3. Shared information architecture
- Login: school branding, language toggle, login code/email, password, generic failure, school-assisted recovery. No self-signup. Admin MFA setup QR/verification and recovery instructions. Pending phases only; no direct navigation to dashboard. First login password change. Logout POST. Prototype shows login specimen but not a functioning login.
- Header: school name, role badge, current term where appropriate, language switch, profile menu, logout. Role is not user-switchable in production. Admin term filters preserve context; parent child selector lists only linked children. Never use a client role selector as auth.
- List pages: title, concise description, primary action, relevant filters, search (scoped server-side), table/card, empty state, pagination; detail/action link per record. Exports labeled and only if permitted.
- Form pages: breadcrumbs, required fields, field labels in selected language, help text, inline errors and summary, cancel/back, save. Disable repeated submit but server idempotency still required. Confirm risky changes with reason and step-up. Avoid exposing PII in URL except opaque ID references with auth.
- Common states: loading skeleton only when genuinely pending; empty “No records for this term”; error “Could not save, try again” plus correlation ID; expired auth redirects safely without resubmitting mutation; stale update conflict offers refresh; 403 “You do not have permission”; generic 404; published history read-only and labeled.

## 4. Screen inventory and role navigation
| Screen | Role | Content and key controls | Related FR |
|---|---|---|---|
| AUTH-01 Login | All | Login identifier/password, locale, recovery guidance | 02,06 |
| AUTH-02 Change password | Pending/full | Current/temp and new password, requirements, confirm | 02 |
| AUTH-03 MFA | Admin | QR/manual enrollment secret on first setup only, verification code, recovery path | 03 |
| AUTH-04 Step-up | Admin | Explain sensitive action, password/TOTP prompt, return to confirmation | 03 |
| SA-01 Overview | Super admin | Active accounts, pending activation, denied access events, audit queue | 30 |
| SA-02 Accounts | Super admin | Search code/role/status, create/disable/reset; step-up | 01,06 |
| SA-03 Account form | Super admin | Role, login, optional profile link, one-time delivery notice | 01 |
| SA-04 Audit | Super admin | Actor, action, date, target, redacted diff, request ID, read-only | 05 |
| AA-01 Overview | Academic admin | Enrolled students, held/pending attendance, grade approvals, warning counts | 30 |
| AA-02 Students | Academic admin | Student code/name/status, current placement, register/transfer actions | 10,12,13 |
| AA-03 Enrollment | Academic admin | Student/term/section/effective date, capacity, validation and transfer history | 12,13 |
| AA-04 Teachers & guardians | Academic admin | Profile lists, assignment/verified guardian link actions | 11,14 |
| AA-05 Academic setup | Academic admin | Year/term, curricula, subject offerings, room/section tabs | 07–09 |
| AA-06 Teaching assignments | Academic admin | Section-subject, teacher, effective dates, conflicts | 14 |
| AA-07 Timetable | Academic admin | Week view, filters, slot editor, conflict detail | 16–17 |
| AA-08 Calendar | Academic admin | Events, holiday/cancellation, affected scope | 16 |
| AA-09 Attendance review | Academic admin | Pending/locked sessions, completeness, override reason | 20–22 |
| AA-10 Grade policy | Academic admin | Policy version, weights, maxima, coefficients, validation, freeze | 23 |
| AA-11 Grade approvals | Academic admin | Section/subject, teacher, completeness, return/approve | 25 |
| AA-12 Result publication | Academic admin | Policy/cohort, preview, blockers, confirm, lock, revision history | 26–28 |
| AA-13 Reports | Academic admin | Term and class filters, published individual PDF, scoped CSV | 29,34 |
| AA-14 Progression | Academic admin | Annual evidence, explicit decision, next-year placement | 15 |
| AA-15 Imports / leave / notices | Academic admin P1 | CSV preview, leave queue, audience picker | 36–38 |
| T-01 Overview | Teacher | Today's classes, pending attendance, gradebook status | 31 |
| T-02 Schedule | Teacher | Own timetable, date/calendar, cancelled session | 18 |
| T-03 Attendance | Teacher | Dated roster, unmarked/default, mark all explicitly, draft and submit | 19–20 |
| T-04 Gradebook | Teacher | Assessment columns, max/weight, score state, save/submit | 24–25 |
| T-05 Class roster | Teacher | Minimum assigned student fields, subject and enrollment dates | 04,14 |
| ST-01 Overview | Student | Own profile, next class, attendance, published results | 32 |
| ST-02 Schedule | Student | Own class schedule and calendar | 32 |
| ST-03 Attendance | Student | Counts/denominator and finalized history only | 22,32 |
| ST-04 Results | Student | Published term, subject scores, grade/rank, PDF | 29,32 |
| PA-01 Overview | Parent | Verified child selector, summary and alerts | 33 |
| PA-02 Schedule | Parent | Selected linked child schedule | 33 |
| PA-03 Attendance | Parent | Selected child finalized attendance | 22,33 |
| PA-04 Results | Parent | Selected child published results, PDF | 29,33 |
| PA-05 Leave/notices | Parent P1 | Submit request and status; recipient announcements | 37–38 |

## 5. Detailed workflow wireframe notes
### Student registration and transfer
Header `Students > Register` → profile fields (stable code generated server-side, name Khmer/English, DOB optional per school) → validation → choose separate enrollment. Account activation is separate super admin action. Enrollment shows class/room capacity and effective date; warn if another K–12 placement overlaps. Transfer shows old/new section, date, preserve-history notice, reason and confirmation. Never show unverified password in list.

### Timetable
Desktop: weekday columns Mon–Sat as school config, time rows, slot cards with teacher/subject/section/room. Mobile: day picker and chronological cards. Editor shows start/end date/time, teacher assignment and room; conflict banner includes resource, conflicting interval and next action (edit slot), not a false success. Calendar cancellation label visible. A timetable display is not itself a created attendance session.

### Attendance
Mobile roster rows: student code/name, four text-labeled status choices (Present, Absent, Late, Excused) plus Unmarked default; remark collapses. Sticky summary “18/20 marked”; mark-all-present is explicit, not preselected. Save draft and submit separated; submit disabled until all marked, server rechecks; confirmation shows counts. Late/absence remarks optional policy. Lock badge explains date/window, admin override path visible only to academic admin. No draft visible to family.

### Gradebook
Desktop matrix with fixed student column and assessment columns (max/weight), numeric input and separate state select; mobile one student/assessment card or scroll. Summary missing counts and validation. Save draft and submit; submitted read-only with review status. Returned reason shown and editing reenabled. Admin reviews roster completeness and score bounds; approve/return, not silent override. Publication preview is separate and gated on all approvals/attendance/policy. Confirm publication shows term/cohort count, revision and consequences. Correction form shows previous value, new value, reason, step-up; publish revised rank cohort together. Show current revision and historical admin-only revisions.

### Student/guardian
Read-only pages use prominent term filter and selected student context. Parent switcher changes scoped URL and server validates link. Empty states: no verified link, no current enrollment, no published result, no held attendance (N/A). Term result displays snapshot with issue date/revision; PDF only published. No live grades or classmates' data. Attendance warning explains counts rather than using alarmist color alone.

## 6. Validation, accessibility and usability acceptance
- User can reach primary actions by keyboard; focus visible and modal focus restored. Screen reader labels for status buttons, form fields, navigation and tables. Test 200% zoom, contrast, Khmer line-height and text wrapping. Use native elements where possible.
- Forms show specific validation; do not clear all inputs on failed save. Confirm dangerous changes, show reason and step-up. No password/MFA secret repeated in screen after activation.
- Test representative role tasks: super admin provision/disable; academic admin register/enroll/schedule/publish; teacher mark attendance and submit gradebook; student view own report; guardian switch child and locate report. Record time, errors, satisfaction and feedback per doc 10. Use synthetic students, not real identifiable children.
- Localization acceptance: review translations of grade/attendance/status labels, Khmer names and font shaping (subscripts and vowels) in browser and PDF; use locale-aware labels but keep internal enum codes stable. `lang` attribute reflects language. No unverified claim of official Khmer labels or report format.

## 7. Prototype usage and limitations
The standalone wireframes are local, self-contained HTML/CSS/JS, with role switching and sample screen navigation for all five roles. They are deliberately illustrative; actions may show a demo state or point to the corresponding view, and do not save data. They are not a finished accessibility audit, full translation or production frontend. Actual app UI must follow FR/NFR and role policies; no mock role switch or synthetic counts in live system. Add feedback/change log during sprint 1.
