"""Initialize and seed the sample industrial maintenance SQLite database."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "sample.db"


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS equipment (
    equipment_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT NOT NULL,
    status TEXT NOT NULL,
    last_serviced TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maintenance_complaints (
    complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id TEXT NOT NULL,
    issue_description TEXT NOT NULL,
    issue_category TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    reported_date TEXT NOT NULL,
    reported_by TEXT NOT NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment (equipment_id)
);

CREATE TABLE IF NOT EXISTS downtime_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id TEXT NOT NULL,
    downtime_hours REAL NOT NULL,
    cost_per_hour REAL NOT NULL,
    reason TEXT NOT NULL,
    log_date TEXT NOT NULL,
    FOREIGN KEY (equipment_id) REFERENCES equipment (equipment_id)
);
"""

EQUIPMENT_ROWS = [
    ("EQ-101", "Industrial Conveyor Belt A", "Mechanical", "Line 1 - Packaging", "Operational", "2026-12-01"),
    ("EQ-102", "Induction Motor M2", "Electrical", "Line 2 - Milling", "Warning", "2026-11-15"),
    ("EQ-103", "Temperature Sensor T5", "Sensor", "Boiler Room B", "Faulty", "2026-10-20"),
    ("EQ-104", "Hydraulic Press HP-4", "Mechanical", "Line 3 - Stamping", "Operational", "2026-12-10"),
    ("EQ-105", "CNC Spindle Drive S1", "Electrical", "Machining Bay 2", "Maintenance", "2026-11-28"),
    ("EQ-106", "Pressure Gauge Sensor P9", "Sensor", "Compressor Station", "Operational", "2026-12-12"),
]

COMPLAINT_ROWS = [
    ("EQ-102", "Motor is overheating and producing a burning smell during peak load.", "Electrical", "High", "Open", "2026-12-20", "Arjun Mehta"),
    ("EQ-101", "Conveyor belt is making unusual grinding noises near roller 3.", "Mechanical", "Medium", "In Progress", "2026-12-21", "Priya Nair"),
    ("EQ-103", "Temperature sensor T5 is not displaying readings on the PLC panel.", "Sensor", "High", "Open", "2026-12-22", "Rohan Das"),
    ("EQ-104", "Minor oil seepage noticed around the secondary hydraulic seal.", "Mechanical", "Low", "Open", "2026-12-22", "Sneha Rao"),
    ("EQ-105", "CNC spindle drive tripped twice on overcurrent alarm.", "Electrical", "High", "In Progress", "2026-12-23", "Vikram Singh"),
    ("EQ-106", "Pressure sensor shows slight 2% drift compared to analog gauge.", "Sensor", "Low", "Resolved", "2026-12-18", "Kavya Iyer"),
    ("EQ-101", "Belt tension drops after 4 hours of continuous operation.", "Mechanical", "Medium", "Open", "2026-12-24", "Deepak Verma"),
]

DOWNTIME_ROWS = [
    ("EQ-102", 5.0, 2000.0, "Thermal trip and insulation inspection", "2026-12-20"),
    ("EQ-101", 3.5, 1500.0, "Roller alignment and belt tension adjustment", "2026-12-21"),
    ("EQ-103", 2.0, 1200.0, "Sensor wiring check and replacement", "2026-12-22"),
    ("EQ-105", 6.5, 3200.0, "Overcurrent drive diagnostics", "2026-12-23"),
    ("EQ-104", 1.5, 1800.0, "Seal tightening and pressure verification", "2026-12-24"),
]


def init_database(db_path: Path = DB_PATH, reset: bool = False) -> Path:
    """Create and seed the sample maintenance database deterministically."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_SQL)

        existing = conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
        if existing == 0:
            conn.executemany(
                """
                INSERT INTO equipment (equipment_id, name, category, location, status, last_serviced)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                EQUIPMENT_ROWS,
            )
            conn.executemany(
                """
                INSERT INTO maintenance_complaints
                    (equipment_id, issue_description, issue_category, priority, status, reported_date, reported_by)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                COMPLAINT_ROWS,
            )
            conn.executemany(
                """
                INSERT INTO downtime_logs (equipment_id, downtime_hours, cost_per_hour, reason, log_date)
                VALUES (?, ?, ?, ?, ?)
                """,
                DOWNTIME_ROWS,
            )
            conn.commit()
    return db_path


if __name__ == "__main__":
    path = init_database(reset=True)
    print(f"Initialized database at: {path}")
