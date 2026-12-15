"""Academic-admin setup, dated enrollment, scheduling, grading, and reports."""

from app.blueprints.admin_academic.common import (
    ERRORS,
    bp,
    failure,
    fill_choices,
    import_last_date,
    import_local_time,
    last_included_date,
    page_number,
    report_decimal,
)

# Register all domain route modules on ``bp`` in deterministic order.
from app.blueprints.admin_academic import (  # noqa: E402, F401
    grading,
    imports,
    scheduling,
    setup,
)

__all__ = [
    "ERRORS",
    "bp",
    "failure",
    "fill_choices",
    "import_last_date",
    "import_local_time",
    "last_included_date",
    "page_number",
    "report_decimal",
]
