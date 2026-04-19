# INTERVIEW TALKING POINT: Cursor pagination vs offset pagination.
# Offset pagination: SELECT ... LIMIT 20 OFFSET 10000 forces Postgres to
# scan 10,020 rows and discard 10,000. At scale this is O(n) per page.
# It also suffers from page drift: if a row is inserted while a user is
# paginating, they see duplicates or miss rows.
# Cursor pagination: SELECT ... WHERE created_at < :cursor LIMIT 20 uses
# the index directly — O(log n) regardless of how deep the page is.

from rest_framework.pagination import CursorPagination


class ProjectCursorPagination(CursorPagination):
    page_size = 20
    ordering = "-created_at"
    cursor_query_param = "cursor"
