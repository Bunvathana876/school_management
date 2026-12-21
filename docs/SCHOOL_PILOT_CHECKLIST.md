# Real-School Pilot & Policy Sign-Off Checklist

Use this checklist with the target school's leadership, academic administrators, teachers, and parent representatives before switching from **Sample / Demonstration** mode to live student records.

Follow the order in the [update roadmap](UPDATE_ROADMAP.md): approve rules, match the implementation and finish browser checks, run the pilot, approve the official report, then verify the live host. Check a box only after its decision or test has been recorded. Keep passwords, MFA secrets, and real student details out of this file.

---

## 1. Official Academic & Grading Policy Approval

- [ ] **K–12 Grading Formula**: Confirm monthly exam, semester exam, quiz, and final project weights and subject coefficients.
- [ ] **Short Course Grading Formula**: If short courses are in scope, confirm module normalization rules and passing percentage threshold; otherwise record that they are deferred.
- [ ] **Letter Grade Bands & Ranking**: Confirm the official A–F thresholds and competition ranking tie-break rules.
- [ ] **Attendance Rules**: Confirm whether excused absences are included in the attendance denominator, late-arrival handling, and the warning threshold percentage.
- [ ] **Guardian Access**: Confirm who verifies a guardian, grants or revokes a link, and handles a disputed link.
- [ ] **Student Data Handling**: Confirm which records are necessary, who can access them, and the school's retention and removal procedure before importing real data.

**Approved by (Academic Director):** ___________________________  **Date:** _______________

**Policy document or decision record:** ___________________________

**Guardian/data procedure approved by (School Owner):** ___________________________  **Date:** _______________

---

## 2. Official Report Card Layout Sign-Off

Generated PDFs are currently locked to template version `k12-sample-v1` (cryptographically verified by `pdf_service.report_contract()`) and display the **SAMPLE / DEMONSTRATION** banner.

- [ ] Review a sample Khmer/English PDF report card with the school director.
- [ ] Confirm school name (Khmer & English), header, subject table columns, attendance block, and signature lines.
- [ ] **After policy approval and pilot acceptance (technical switch)**:
  1. Create an approved template version (e.g., `k12-official-v1`) without the `SAMPLE / DEMONSTRATION` banner while keeping `k12-sample-v1` intact for any historical sample publications.
  2. Update `pdf_service.py` and `publication_service.py` to publish new terms under `k12-official-v1`.
  3. Re-run `frontend/scripts/test_backend.sh` and verify generated PDFs byte-for-byte.

**Approved by (School Principal):** ___________________________  **Date:** _______________

**Approved sample or layout reference:** ___________________________

---

## 3. Pilot User Validation (Test Accounts Only)

Run a 1–2 week pilot using synthetic/test accounts before importing real students:

**Pilot dates:** __________________ to __________________  **Test environment:** __________________

- [ ] **Super Admin**: Create/deactivate an account, reset a password, verify MFA setup, and inspect audit logs.
- [ ] **Academic Admin**: Create a term, freeze a grading policy, enroll students, link a parent, export a timetable CSV/print view, export a student attendance summary CSV (`/admin/academic/attendance/students/<student_id>/<term_id>/export.csv`), and publish a term.
- [ ] **Teacher**: Open a class attendance sheet, submit attendance, enter gradebook scores, and submit for review.
- [ ] **Student & Parent**: Sign in on a phone (mobile viewport), switch between Khmer and English, check schedule/attendance, and download a PDF report card.
- [ ] Collect usability feedback and log any requested adjustments.

Record one result for each role. Use an issue number or short description for any failure; rerun the same task after a fix.

| Role | Test date | Pass / fail | Issue or feedback | Retest date and result |
| --- | --- | --- | --- | --- |
| Super admin | | | | |
| Academic admin | | | | |
| Teacher | | | | |
| Student | | | | |
| Parent | | | | |

- [ ] The school accepts the pilot workflows.
- [ ] Release-blocking pilot issues have been fixed and retested.

**Pilot accepted by:** ___________________________  **Date:** _______________

---

## 4. Next-Phase Feature Decisions (Post-Pilot)

- [ ] **Parent Notifications**: Decide whether to enable the built-in opt-in notification channel (`SMS_Thesis_V2/app/services/notification_service.py`) with Telegram Bot (`SMS_TELEGRAM_BOT_TOKEN` + `SMS_TELEGRAM_CHAT_ID`) or an HTTPS webhook (`SMS_NOTIFICATION_WEBHOOK_URL`).
- [ ] **Tuition / Fee Tracking**: Confirm whether the school needs an integrated fee/invoice module or uses external accounting software.
- [ ] **Printable Exports**: Confirm whether the existing printable timetable (`/admin/academic/timetable/print`), timetable CSV (`/admin/academic/timetable/export.csv`), and attendance summary CSV (`/admin/academic/attendance/students/<student_id>/<term_id>/export.csv`) cover office reporting needs.
