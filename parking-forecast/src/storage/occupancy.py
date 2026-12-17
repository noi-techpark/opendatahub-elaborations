# SPDX-FileCopyrightText: 2026 NOI Techpark <digital@noi.bz.it>
#
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class OccPoint:
    ts: datetime
    value: float


def _to_unix(dt: datetime) -> int:
    return int(dt.timestamp())


def _from_unix(unix: int) -> datetime:
    return datetime.fromtimestamp(unix, tz=timezone.utc)


def last_occupancy_ts(conn: sqlite3.Connection, scode: str) -> datetime | None:
    row = conn.execute("SELECT last_ts FROM ingest_cursor WHERE scode = ?", (scode,)).fetchone()
    if row is None:
        return None
    return _from_unix(row[0])


def insert_occupancy(conn: sqlite3.Connection, scode: str, points: list[OccPoint]) -> None:
    """Advances the station's ingest cursor to the latest point, in the same
    transaction.
    """
    if not points:
        return

    with conn:
        conn.executemany(
            "INSERT OR REPLACE INTO occupancy (scode, ts, value) VALUES (?, ?, ?)",
            [(scode, _to_unix(p.ts), p.value) for p in points],
        )
        last = max(p.ts for p in points)
        conn.execute(
            """
            INSERT INTO ingest_cursor (scode, last_ts) VALUES (?, ?)
            ON CONFLICT(scode) DO UPDATE SET last_ts = excluded.last_ts
            """,
            (scode, _to_unix(last)),
        )


GRID_SECONDS = 300


def occupancy_map(
    conn: sqlite3.Connection, scode: str, from_ts: datetime, to_ts: datetime, hold_seconds: int = 7200
) -> dict[int, float]:
    """Resamples the raw samples onto a GRID_SECONDS-aligned grid, keyed by
    unix timestamp for O(1) lag lookups while building feature rows. Stations
    report at different (or irregular) periods, so each grid point takes the
    latest sample at or before it, as long as that sample is at most
    hold_seconds old; past that the value is considered unknown and the grid
    point is omitted.
    """
    start = _to_unix(from_ts) // GRID_SECONDS * GRID_SECONDS
    end = _to_unix(to_ts) // GRID_SECONDS * GRID_SECONDS

    # the sample in effect at the start of the window may predate it
    carry = conn.execute(
        "SELECT ts, value FROM occupancy WHERE scode = ? AND ts <= ? ORDER BY ts DESC LIMIT 1",
        (scode, start),
    ).fetchone()
    rows = conn.execute(
        "SELECT ts, value FROM occupancy WHERE scode = ? AND ts > ? AND ts <= ? ORDER BY ts",
        (scode, start, end + GRID_SECONDS - 1),
    ).fetchall()
    samples = ([carry] if carry else []) + rows

    out: dict[int, float] = {}
    i = -1  # index of the latest sample at or before the grid point
    for t in range(start, end + 1, GRID_SECONDS):
        while i + 1 < len(samples) and samples[i + 1][0] <= t:
            i += 1
        if i >= 0 and t - samples[i][0] <= hold_seconds:
            out[t] = samples[i][1]
    return out


def purge_occupancy_before(conn: sqlite3.Connection, cutoff: datetime) -> int:
    """Returns the number of rows removed."""
    with conn:
        cur = conn.execute("DELETE FROM occupancy WHERE ts < ?", (_to_unix(cutoff),))
        return cur.rowcount


def earliest_occupancy_ts(conn: sqlite3.Connection, scode: str) -> datetime | None:
    row = conn.execute("SELECT MIN(ts) FROM occupancy WHERE scode = ?", (scode,)).fetchone()
    if row is None or row[0] is None:
        return None
    return _from_unix(row[0])
