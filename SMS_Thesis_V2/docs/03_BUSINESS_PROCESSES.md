# 03 | Business process design and rules
**Proposed school operating model; validate with the school before G0.** All dates in `Asia/Phnom_Penh`; effective date intervals below are half-open `[start_date, end_date_exclusive)`. Timestamps recorded in UTC. UI may display inclusive last dates, converting once at the boundary. An active state is not the same as historical eligibility.

## 1. School year setup (FR-07–09, 14, 23)
**Actors:** academic admin, super admin (security/policy owner). **Trigger:** upcoming academic year. **Inputs:** approved curriculum, calendar, rooms, teachers, school policies. **Output:** configured open term and sections.
1. Create academic year and semester terms; check bounds and non-overlap for the K–12 track. Mark current academic year atomically.
2. Create grade levels, stream configurations and curriculum subject offerings, including versioned coefficients and assessment scheme. Validate school-approved rules; do not infer coefficient from weekly study hours.
3. Create classrooms with capacity and sections linked to term and curriculum. Set homeroom teacher, if known, and capacity.
4. Assign active teachers to each subject/section with effective dates; avoid missing assignments before timetable creation.
5. Create school events and timetable slots. Freeze grading policy before collecting assessed scores; do not change it retroactively after publication.
**Exceptions:** missing approved policy -> keep term setup incomplete and prevent official result publication. Class cannot be archived while active enrollments/assignments exist; use close/archive with effective dates. Semester 1 and 2 may have separate sections, linked to same curriculum and year. No automatic creation from prior year without confirmation.

## 2. Registration, account provisioning and guardian access (FR-01, 06, 10–12)
```mermaid
flowchart TD
 A[School receives enrollment request] --> B[Academic admin verifies minimum profile data]
 B --> C{Existing student?}
 C -- Yes --> D[Reuse stable student profile]
 C -- No --> E[Create new student code]
 D --> F[Choose term and eligible section]
 E --> F
 F --> G{Capacity and date valid?}
 G -- No --> H[Show error or choose alternative]
 G -- Yes --> I[Create enrollment and audit atomically]
 I --> J[Optional account activation by super admin]
 I --> K[Verify and link authorized guardian]
```
- Student code is stable across grades and academic years. Student profile may have no login; `User` and `StudentProfile` IDs are distinct. Required fields: student code, Khmer full name (or school-approved alternative), status; collect DOB, contact, English name and gender only as needed by approved policy. Display duplicate warning using minimal fields; never infer identical students from names alone.
- Admin validates guardian authorization using the school's approved procedure. Store verification date, verifier, relationship type and link state, not unnecessary identity document copies. A guardian may link multiple students, and multiple authorized guardians may link one student. Revocation takes effect in current sessions on next request; past access events retained.
- Account activation: unique username/code, one-time credential delivered through school-controlled method; password replaced at first login, admin MFA completed before access. Account deactivation does not erase profile or academic history. Avoid bulk passwords in CSV. Password recovery is school-assisted with identity verification; revoke sessions and create one-time reset.
- Enrollment transaction locks student and section capacity resources, checks date-overlap with all K–12 placements, checks active/eligible student, room/section capacity and term dates; commits enrollment plus audit. Capacity check covers actual overlapping enrollment intervals, not only records active today. If concurrent last-seat requests compete, one succeeds and one gets a clear conflict. A reservation or waiting list is out of MVP.

## 3. Transfer, withdrawal and academic progression (FR-13, 15)
```mermaid
stateDiagram-v2
 [*] --> Enrolled
 Enrolled --> Transferred: close old segment + create new
 Enrolled --> Withdrawn: effective date + reason
 Enrolled --> Completed: term completion
 Completed --> ProgressionReview: approved annual results
 ProgressionReview --> NextYear: promote or repeat decision
 ProgressionReview --> Graduated: verified completion
 ProgressionReview --> Withdrawn: school decision
 NextYear --> Enrolled: new year enrollment
```
- Transfer within same grade/curriculum and term only in MVP. The old segment ends on transfer effective date and the new begins that date. It is a single transaction; if the destination is full, neither change persists. Do not modify prior attendance/score records or recreate student account.
- Dated eligibility: student belonged to section on assessment/session date, teacher had an active teaching assignment that date. A teacher may finish authorized historical drafts for their own dated session/assessment, subject to time/gradebook locks. The portal views the student's own history, not just current section.
- Cross-grade/stream mid-term and retroactive transfers require a school-approved reconciliation process; reject ordinary transfer rather than guessing how to convert grades. If past finalized attendance conflicts with a proposed effective date, require admin correction before transfer. Future transfers supported only if overlap and capacity constraints remain valid.
- End of year: academic admin reviews validated annual result and attendance policy, then records explicit promote/repeat/graduated/withdrawn decision with reason/reviewer. Annual calculation is separate from term formula and must be approved (decision D-05). New year placement is optional until sections are ready; use a unique student/source-year progression record to prevent duplicates. Do not automatically promote on term average alone. Student may remain archived with access to published history subject to retention policy.

## 4. Timetable and calendar (FR-16–18)
**Trigger:** new section or scheduling change. **Preconditions:** term, assignment and classroom exist; term open. **Steps:** choose assignment, room, weekday, start/end local time and effective date interval; validate room capacity and assignment range; compute collisions; save transaction; show weekly view and dated events. Conflict types: teacher, classroom, section. Adjacent `08:00–09:00` and `09:00–10:00` valid. A recurring collision needs all three: same weekday, overlapping time, at least one matching weekday in intersecting effective date range. Check across terms/intakes, not only same term. Cancelled single occurrences do not automatically permit overlapping recurring slots in MVP; use explicit reschedule/cancellation and reviewed exception. No overnight lessons. Admin edits future occurrences only; historical slot changes create new effective-dated version. Timetable change cannot reinterpret finalized attendance.

```mermaid
flowchart TD
 A[Choose assignment and weekly slot] --> B{Date/time and capacity valid?}
 B -- No --> X[Reject with specific error]
 B -- Yes --> C[Acquire locks for teacher, room, section]
 C --> D{Recurring interval conflict?}
 D -- Yes --> X
 D -- No --> E[Persist slot and audit]
 E --> F[Show schedule by class and teacher]
```

## 5. Attendance (FR-19–22)
**Actors:** teacher records; academic admin corrects; student/guardian view only. `AttendanceSession` represents one actual scheduled occurrence, unique slot + local date; `AttendanceRecord` represents one eligible student in session. Holidays/cancelled sessions excluded. No scheduled class = no attendance, not absence.

```mermaid
stateDiagram-v2
 [*] --> Draft: teacher opens dated class
 Draft --> Submitted: all eligible students marked
 Draft --> Cancelled: approved cancellation
 Submitted --> Submitted: teacher correction within grace window
 Submitted --> Locked: deadline or term lock
 Locked --> Locked: authorized audited correction
 Cancelled --> [*]
```
- Teacher opens today's or permitted historical session, not future date. Resolve roster from enrollment segments, and check assignment at session date. Default `unmarked`; teacher can deliberately mark all present, review exceptions and submit. Allowed marks: present, absent, late, excused. Save draft persists incomplete marks but drafts are excluded from official denominator; a missing completed session is a data-quality alert, not a way to artificially increase attendance.
- Proposed grace window 48 hours after actual scheduled end time; school must validate D-04. Teacher can submit/correct within window. After expiration, no teacher edits; incomplete session flagged for academic admin, not silently counted. Term lock overrides grace. Admin correction requires fresh auth, explicit reason, audit and refresh of affected published report through controlled result revision if snapshot attendance changes. Cancellation of a submitted session is an admin exception; preserve prior records and reason.
- Proposed formula: `(present + late) / (present + late + absent + excused) × 100`, with excused included as non-attended unless policy explicitly excludes excused from denominator. Only finalized held sessions during student's enrollment interval count; zero denominator displays N/A. Example P=8, L=1, A=1, E=0 -> 90%; no held sessions -> N/A. 80% is demo warning threshold; validate. Publish snapshot with denominator, counts and policy version so reports stay stable.
- P1 leave: guardian/student requests dates/reason; authorized admin approves or rejects. Teacher reviews approved leave and marks excused where appropriate; do not automatically overwrite finalized records. Restrict free-text medical details; do not collect diagnoses.

## 6. Assessment, gradebook and publication (FR-23–29)
**Actors:** academic admin defines policy and publishes; teacher enters scores; authorized users view published results. Separate assessment definition from score and gradebook status. A common assessment definition per term/curriculum subject allows transferred students' results to follow them without double-counting. Teachers score students whose enrollment/assignment covers the assessment date. Extra retake or missing-score handling is school-approved rather than invented.

```mermaid
stateDiagram-v2
 [*] --> Draft
 Draft --> Submitted: teacher completes and submits
 Submitted --> Returned: admin gives reason
 Returned --> Draft: teacher edits
 Submitted --> Approved: admin validates
 Approved --> Published: complete term results snapshotted
 Published --> Locked: term closure
 Published --> CorrectionReview: reason + step-up
 Locked --> CorrectionReview: reason + step-up
 CorrectionReview --> Published: approve new revision
 CorrectionReview --> Locked: reject or relock
```
**Rule BR-G01 — policy:** Per term, freeze policy version with subject coefficients >0, assessment weights exactly 100% per subject, score maxima >0, letter thresholds, pass/attendance rules, tie rule and rounding. A/B/C/D/E/F at 90/80/70/60/50/0 and passing 50 are illustrative values copied from the original plan, not verified MoEYS rules. Assessment dates within term. Policy changes after scores begin require reviewed migration/recalculation; after publication, create a new revision, never mutate old snapshot.

**Rule BR-G02 — score states:** recorded numeric score 0..max; missing, absent, exempt have distinct states. Missing/unresolved absent prevents publication. A confirmed zero is not missing. MVP allows admin to resolve via approved mark/retake; exemption or reweighting is disabled unless a validated policy explicitly defines denominator. Never silently assign zero. Use Decimal at calculation boundary; store NUMERIC with appropriate precision. Validate duplicate student/assessment and stale writes.

**Rule BR-G03 — normalized subject result:** For assessment i, `percentage_i = score_i / max_i × 100`; `subject_average = sum(percentage_i × weight_i / 100)` with weights sum 100. Example quiz 18/20 weight 20%, exam 64/80 weight 80% -> 82%. Coefficients apply to subject percentages, not raw scores. `term_average = sum(subject_average × coefficient) / sum(coefficient)`. Example math 82 (coeff 3), Khmer 76 (coeff 2), English 90 (coeff 1): (246+152+90)/6 = 81.333... → 81.33 at two decimal places. Keep full intermediate precision; proposed final rounding HALF_UP to 2 decimals; classify and rank using rounded published average for consistency, subject to school confirmation. Do not assume an official method.

**Rule BR-G04 — ranking:** Competition ranking 1,2,2,4 (proposal); compare rounded term averages within same curriculum/section on approved cohort date (proposed term end). Exclude incomplete/noneligible students; mark result incomplete, no provisional official rank. Transfer uses destination on cohort date and all valid scores in common definitions. A student withdrawn before cohort date may receive an authorized partial transcript but no final rank; partial transcript is optional, ordinary result incomplete. Short courses not ranked across K–12. 

**Rule BR-G05 — submission:** Teacher saves drafts; submission checks every required eligible score and policy validity. Gradebook is per assignment/term section-subject. Submitted and approved read-only for teacher; reviewer can return submitted with reason. Admin may return an approved but unpublished book with reason and invalidate pending calculations. Each score has provenance (assignment and eligible enrollment segment). Reviewer cannot approve their own teacher entries under MVP separate roles. For one admin demo, explicitly document lack of four-eyes for admin corrections.

**Rule BR-G06 — publication:** Admin previews term completeness and class results. Transaction freezes consistent source versions, verifies all required submissions approved, required scores resolved, attendance completeness per approved policy and cohort membership; stores immutable `TermResult` + `TermResultSubject` with exact policy version, score detail, rank and attendance; sets current publication pointer; audit. Portal displays current published result only, never draft values. Publication is idempotent by request/revision; locked term prevents normal writes. Report is generated from snapshot rather than live mutable grades.

**Rule BR-G07 — correction:** Admin initiates correction with fresh auth and mandatory reason; creates pending correction record; old snapshot stays current. Apply authorized score/attendance amendment, review impact to all affected class ranks and results, approve and republish a new revision atomically. Preserve old snapshots and source audit; relock when applicable. If rejected, discard pending correction changes or roll back staged data; never expose partially corrected results. A separately documented emergency restore procedure is not a normal correction.

## 7. Report card and family portal (FR-29–35)
- Admin chooses term/class/student; request checks access and published snapshot. Student portal resolves its own profile; guardian portal lists only currently verified active links. Child selection is checked on every request including download. No access by guessing numeric IDs. Teacher sees assigned course/class context only, not unrelated full report cards or guardian contact data.
- Report card proposed fields: school header, student stable code, Khmer/English names, academic year and term, section and grade, each subject percentage and coefficient, total average, grade, rank/cohort size, attendance counts and denominator, homeroom remarks, signature labels, revision and issue date. School must approve official format and Khmer labels. Do not invent official stamp/signature. PDF local fonts/resources only, no external untrusted URLs; private no-store response.
- Academic dashboard metrics: current term enrolled student distinct count; active teachers with assignment; held submitted sessions/expected sessions; attendance rate using aggregate counts (not average of percentages); below-threshold count excluding N/A; published/incomplete result counts. Teacher dashboard pending attendance and gradebooks. Student and guardian only own/linked information. No public student rankings.
- P1 CSV import: template/preview, file bounds, Khmer UTF-8 BOM, row validation; signed preview token or server-side import job, revalidate on commit; all-or-nothing transaction and row-level errors. No credentials export. P1 announcements: role/class-targeted with access filters and unread count; no messaging service.

## 8. Operational end-of-term checklist
1. Confirm schedule/cancellation history and pending attendance sessions resolved.
2. Confirm frozen grading policies and approved gradebooks; review missing and transfer eligibility.
3. Review calculated cohort, average, rank and report sample; obtain authorized approval.
4. Publish in transaction, verify portal permissions, lock term and export only approved reports.
5. Back up database, preserve historical records, review annual progression after final term. Record exceptions and correction process. Never delete academic history through ordinary UI.
