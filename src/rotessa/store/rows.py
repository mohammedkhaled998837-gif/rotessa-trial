"""What a store's reader accepts: a database row, or a mapping with the same keys.

The store reads ``sqlite3.Row``. The tests build the same record from a plain dict, because a rule
about a record should be exercisable without a write and a table. Both answer ``row["column"]``,
so both are accepted, and the reader says so in its signature instead of the tests reaching past
it.
"""

from __future__ import annotations

from collections.abc import Mapping
from sqlite3 import Row
from typing import Any

#: A row from the database, or a mapping with the same column names.
RowLike = Row | Mapping[str, Any]
