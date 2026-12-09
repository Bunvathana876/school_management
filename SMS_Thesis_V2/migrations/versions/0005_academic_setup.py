"""Stage 5A bilingual class labels and academic setup integrity guards.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TABLES = (
    "academic_years",
    "terms",
    "grade_levels",
    "curricula",
    "subjects",
    "classrooms",
    "class_sections",
    "curriculum_subjects",
)


def upgrade():
    op.add_column(
        "class_sections",
        sa.Column("name_kh", sa.Unicode(150), nullable=False, server_default=""),
    )
    op.add_column("class_sections", sa.Column("name_en", sa.String(150)))
    # Do not update locked historical sections through an application trigger.
    op.execute("ALTER TABLE class_sections DISABLE TRIGGER USER")
    op.execute("UPDATE class_sections SET name_kh=code")
    op.execute("ALTER TABLE class_sections ENABLE TRIGGER USER")
    op.execute("""
    CREATE FUNCTION sms_setup_guard() RETURNS trigger LANGUAGE plpgsql
    SET search_path=pg_catalog,public AS $$
    BEGIN
      IF TG_TABLE_NAME='academic_years' THEN
        IF NEW.is_current AND NEW.status NOT IN ('setup','open') THEN
          RAISE EXCEPTION 'Current year must be editable' USING ERRCODE='23514';
        END IF;
        IF TG_OP='UPDATE' AND OLD.status IN ('closed','archived') AND NEW IS DISTINCT FROM OLD THEN
          RAISE EXCEPTION 'Historical year is read-only' USING ERRCODE='23514';
        END IF;
        IF NEW.status IN ('closed','archived') AND EXISTS(SELECT 1 FROM terms WHERE academic_year_id=NEW.id AND status<>'archived') THEN
          RAISE EXCEPTION 'Year still contains non-archived terms' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='terms' THEN
        IF NOT EXISTS(SELECT 1 FROM academic_years WHERE id=NEW.academic_year_id AND status IN ('setup','open')) THEN
          RAISE EXCEPTION 'Term needs editable academic year' USING ERRCODE='23514';
        END IF;
        IF NEW.status='archived' AND EXISTS(SELECT 1 FROM class_sections WHERE term_id=NEW.id AND status='active') THEN
          RAISE EXCEPTION 'Term still has active classes' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='class_sections' THEN
        IF NEW.name_kh='' THEN NEW.name_kh:=NEW.code; END IF;
        IF NOT EXISTS(SELECT 1 FROM curricula c JOIN grade_levels g ON g.id=c.grade_level_id
          JOIN terms t ON t.id=NEW.term_id JOIN academic_years y ON y.id=t.academic_year_id
          WHERE c.id=NEW.curriculum_id AND c.is_active AND c.deleted_at IS NULL AND g.is_active AND g.deleted_at IS NULL
          AND c.effective_date<=t.start_date AND y.status IN ('setup','open')) THEN
          RAISE EXCEPTION 'Class requires effective active curriculum and year' USING ERRCODE='23514';
        END IF;
        IF NEW.homeroom_teacher_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM teacher_profiles p
          LEFT JOIN users u ON u.id=p.user_id WHERE p.id=NEW.homeroom_teacher_id AND p.is_active AND p.deleted_at IS NULL
          AND (p.user_id IS NULL OR (u.is_active AND u.deleted_at IS NULL AND u.role='teacher'))) THEN
          RAISE EXCEPTION 'Homeroom teacher must be active and compatible' USING ERRCODE='23514';
        END IF;
        IF TG_OP='UPDATE' AND (NEW.code<>OLD.code OR OLD.status='archived') THEN
          RAISE EXCEPTION 'Class identity and archived history are immutable' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME IN ('grade_levels','subjects','classrooms') THEN
        IF TG_OP='UPDATE' AND (CASE WHEN TG_TABLE_NAME='classrooms' THEN to_jsonb(NEW)->>'room_code' ELSE to_jsonb(NEW)->>'code' END)
           IS DISTINCT FROM (CASE WHEN TG_TABLE_NAME='classrooms' THEN to_jsonb(OLD)->>'room_code' ELSE to_jsonb(OLD)->>'code' END) THEN
          RAISE EXCEPTION 'Reference codes are immutable' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='curriculum_subjects' AND TG_OP='INSERT' THEN
        IF NOT EXISTS(SELECT 1 FROM curricula WHERE id=NEW.curriculum_id AND is_active AND deleted_at IS NULL) OR
           NOT EXISTS(SELECT 1 FROM subjects WHERE id=NEW.subject_id AND is_active AND deleted_at IS NULL) THEN
          RAISE EXCEPTION 'Offering requires active curriculum and subject' USING ERRCODE='23514';
        END IF;
      END IF;
      RETURN NEW;
    END $$;
    REVOKE ALL ON FUNCTION sms_setup_guard() FROM PUBLIC,sms_app_user;
    """)
    for table in TABLES:
        op.execute(
            f"CREATE TRIGGER b_setup BEFORE INSERT OR UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION sms_setup_guard()"
        )


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE class_sections IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM class_sections WHERE name_kh<>code OR name_en IS NOT NULL) THEN
        RAISE EXCEPTION 'Downgrade refuses populated bilingual class names; use reviewed forward repair';
      END IF;
    END $$""")
    for table in TABLES:
        op.execute(f"DROP TRIGGER b_setup ON {table}")
    op.execute("DROP FUNCTION sms_setup_guard()")
    op.drop_column("class_sections", "name_en")
    op.drop_column("class_sections", "name_kh")
