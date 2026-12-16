# Real-School Pilot & Policy Sign-Off Checklist

Use this checklist with the target school's leadership, academic administrators, teachers, and parent representatives before switching from **Sample / Demonstration** mode to live student records.

---

## 1. Official Academic & Grading Policy Approval

- [ ] **K–12 Grading Formula**: Confirm monthly exam, semester exam, quiz, and final project weights and subject coefficients.
- [ ] **Short Course Grading Formula**: Confirm module normalization rules and passing percentage threshold.
- [ ] **Letter Grade Bands & Ranking**: Confirm the official A–F thresholds and competition ranking tie-break rules.
- [ ] **Attendance Rules**: Confirm whether excused absences are included in the attendance denominator, late-arrival handling, and the warning threshold percentage.

**Approved by (Academic Director):** ___________________________  **Date:** _______________

---

## 2. Official Report Card Layout Sign-Off

Generated PDFs are currently locked to template version `k12-sample-v1` (cryptographically verified by `pdf_service.report_contract()`) and display the **SAMPLE / DEMONSTRATION** banner.

- [ ] Review a sample Khmer/English PDF report card with the school director.
- [ ] Confirm school name (Khmer & English), header, subject table columns, attendance block, and signature lines.
- [ ] **When approved (technical switch)**:
  1. Create an approved template version (e.g., `k12-official-v1`) without the `SAMPLE / DEMONSTRATION` banner while keeping `k12-sample-v1` intact for any historical sample publications.
  2. Update `pdf_service.py` and `publication_service.py` to publish new terms under `k12-official-v1`.
  3. Re-run `frontend/scripts/test_backend.sh` and verify generated PDFs byte-for-byte.

**Approved by (School Principal):** ___________________________  **Date:** _______________

---

## 3. Pilot User Validation (Test Accounts Only)

Run a 1–2 week pilot using synthetic/test accounts before importing real students:

- [ ] **Super Admin**: Create/deactivate an account, reset a password, verify MFA setup, and inspect audit logs.
- [ ] **Academic Admin**: Create a term, freeze a grading policy, enroll students, link a parent, export a timetable CSV/print view, export a student attendance summary CSV (`/admin/academic/attendance/students/<student_id>/<term_id>/export.csv`), and publish a term.
- [ ] **Teacher**: Open a class attendance sheet, submit attendance, enter gradebook scores, and submit for review.
- [ ] **Student & Parent**: Sign in on a phone (mobile viewport), switch between Khmer and English, check schedule/attendance, and download a PDF report card.
- [ ] Collect usability feedback and log any requested adjustments.

---

## 4. Next-Phase Feature Decisions (Post-Pilot)

- [ ] **Parent Notifications**: Decide whether to enable the built-in opt-in notification channel (`SMS_Thesis_V2/app/services/notification_service.py`) with Telegram Bot (`SMS_TELEGRAM_BOT_TOKEN` + `SMS_TELEGRAM_CHAT_ID`) or an HTTPS webhook (`SMS_NOTIFICATION_WEBHOOK_URL`).
- [ ] **Tuition / Fee Tracking**: Confirm whether the school needs an integrated fee/invoice module or uses external accounting software.
- [ ] **Printable Exports**: Confirm whether the existing printable timetable (`/admin/academic/timetable/print`), timetable CSV (`/admin/academic/timetable/export.csv`), and attendance summary CSV (`/admin/academic/attendance/students/<student_id>/<term_id>/export.csv`) cover office reporting needs.
