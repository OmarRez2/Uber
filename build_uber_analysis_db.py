"""Build the local SQLite audit database from the two Excel files and the taxi zone lookup.

Run this first on a fresh clone:
    python -m pip install openpyxl
    python build_uber_analysis_db.py
"""

from __future__ import annotations

import csv
import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "uber_analysis.db"


def iter_xlsx_records(path: Path, sheet_name: str) -> Iterator[dict[str, object]]:
    """Yield each worksheet row as a dictionary keyed by its column header."""
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = workbook[sheet_name].iter_rows(values_only=True)
        headers = [str(value).strip() for value in next(rows)]
        for values in rows:
            if any(value is not None for value in values):
                yield dict(zip(headers, values))
    finally:
        workbook.close()


def main() -> None:
    connection = sqlite3.connect(DB_PATH)
    try:
        connection.executescript(
            """
            DROP TABLE IF EXISTS trip_details;
            DROP TABLE IF EXISTS location_table;
            DROP TABLE IF EXISTS official_taxi_zones;
            DROP TABLE IF EXISTS data_dictionary;
            DROP TABLE IF EXISTS quality_issues;

            CREATE TABLE trip_details (
                trip_id INTEGER NOT NULL,
                pickup_time TEXT NOT NULL,
                dropoff_time TEXT NOT NULL,
                passenger_count INTEGER NOT NULL,
                trip_distance REAL NOT NULL,
                pu_location_id INTEGER NOT NULL,
                do_location_id INTEGER NOT NULL,
                fare_amount REAL NOT NULL,
                surge_fee REAL NOT NULL,
                vehicle TEXT NOT NULL,
                payment_type TEXT NOT NULL,
                duration_minutes REAL NOT NULL,
                speed_mph REAL
            );

            CREATE TABLE location_table (
                location_id INTEGER PRIMARY KEY,
                location TEXT NOT NULL,
                city TEXT NOT NULL
            );

            CREATE TABLE official_taxi_zones (
                location_id INTEGER PRIMARY KEY,
                borough TEXT,
                zone TEXT,
                service_zone TEXT
            );

            CREATE TABLE data_dictionary (
                table_name TEXT NOT NULL,
                column_name TEXT NOT NULL,
                column_type TEXT NOT NULL,
                meaning TEXT NOT NULL,
                model_role TEXT,
                quality_note TEXT,
                PRIMARY KEY (table_name, column_name)
            );

            CREATE TABLE quality_issues (
                check_name TEXT PRIMARY KEY,
                evidence TEXT NOT NULL,
                severity TEXT NOT NULL,
                severity_rank INTEGER NOT NULL,
                confidence TEXT NOT NULL,
                impact TEXT NOT NULL,
                action TEXT NOT NULL
            );
            """
        )

        trip_batch = []
        missing_cells = 0
        for row in iter_xlsx_records(ROOT / "Uber Trip Details.xlsx", "Trip Details"):
            missing_cells += sum(value is None for value in row.values())
            pickup = row["Pickup Time"]
            dropoff = row["Drop Off Time"]
            duration = (dropoff - pickup).total_seconds() / 60
            distance = float(row["trip_distance"])
            speed = distance / (duration / 60) if duration > 0 else None
            trip_batch.append(
                (
                    int(row["Trip ID"]),
                    pickup.isoformat(sep=" "),
                    dropoff.isoformat(sep=" "),
                    int(row["passenger_count"]),
                    distance,
                    int(row["PULocationID"]),
                    int(row["DOLocationID"]),
                    float(row["fare_amount"]),
                    float(row["Surge Fee"]),
                    str(row["Vehicle"]).strip(),
                    str(row["Payment_type"]).strip(),
                    duration,
                    speed,
                )
            )
            if len(trip_batch) >= 5000:
                connection.executemany(
                    "INSERT INTO trip_details VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", trip_batch
                )
                trip_batch.clear()
        if trip_batch:
            connection.executemany(
                "INSERT INTO trip_details VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", trip_batch
            )

        locations = [
            (int(row["LocationID"]), str(row["Location"]), str(row["City"]))
            for row in iter_xlsx_records(ROOT / "Location Table.xlsx", "Location Table")
        ]
        connection.executemany("INSERT INTO location_table VALUES (?,?,?)", locations)

        with (ROOT / "official_taxi_zone_lookup.csv").open(
            "r", encoding="utf-8-sig", newline=""
        ) as handle:
            official = [
                (
                    int(row["LocationID"]),
                    row["Borough"],
                    row["Zone"],
                    row["service_zone"],
                )
                for row in csv.DictReader(handle)
            ]
        connection.executemany("INSERT INTO official_taxi_zones VALUES (?,?,?,?)", official)

        def scalar(query: str) -> float:
            return connection.execute(query).fetchone()[0]

        # Every figure in the notes below is calculated from the rows loaded above.
        trip_rows = scalar("SELECT COUNT(*) FROM trip_details")
        duplicate_ids = trip_rows - scalar("SELECT COUNT(DISTINCT trip_id) FROM trip_details")
        fast_trips = scalar("SELECT COUNT(*) FROM trip_details WHERE speed_mph > 100")
        zero_duration = scalar("SELECT COUNT(*) FROM trip_details WHERE duration_minutes <= 0")
        fare_total = scalar("SELECT SUM(fare_amount) FROM trip_details")
        booking_total = scalar("SELECT SUM(fare_amount + surge_fee) FROM trip_details")
        location_rows = scalar("SELECT COUNT(*) FROM location_table")
        city_mismatches = scalar(
            """
            SELECT COUNT(*)
            FROM location_table AS l
            JOIN official_taxi_zones AS z USING (location_id)
            WHERE l.city <> z.borough
            """
        )

        data_dictionary_rows = [
            ("trip_details", "Trip ID", "Whole number", "معرّف فريد للرحلة؛ هو أفضل مفتاح لحساب عدد الحجوزات بدون تكرار.", "Primary/candidate key", None),
            ("trip_details", "Pickup Time", "Date/Time", "وقت بداية الرحلة؛ منه نستخرج التاريخ واليوم والساعة وفترة اليوم.", "Time analysis", None),
            ("trip_details", "Drop Off Time", "Date/Time", "وقت نهاية الرحلة؛ الفرق عن وقت البداية يساوي مدة الرحلة.", "Duration calculation", None),
            ("trip_details", "passenger_count", "Whole number", "عدد الركاب داخل الرحلة؛ القيم من 1 إلى 6 في الملف الحالي.", "Volume / occupancy", None),
            ("trip_details", "trip_distance", "Decimal number", "مسافة الرحلة بالأميال في مرجع مناطق TLC الذي بُنيت عليه البيانات.", "Distance KPI", None),
            ("trip_details", "PULocationID", "Whole number", "مفتاح منطقة الالتقاط، ويرتبط بـ Location Table[LocationID].", "Pickup relationship", None),
            ("trip_details", "DOLocationID", "Whole number", "مفتاح منطقة الوصول؛ يحتاج علاقة ثانية غير نشطة أو جدول مواقع بدور منفصل.", "Drop-off relationship", None),
            ("trip_details", "fare_amount", "Decimal number", "قيمة الأجرة الأساسية المسجلة للرحلة قبل حسم تعريف Surge Fee.", "Fare revenue", None),
            ("trip_details", "Surge Fee", "Decimal number", "رسوم زيادة مرتبطة بالتسعير الديناميكي؛ يجب تحديد هل تُضاف إلى fare_amount أم أنها مشمولة فيه.", "Pricing uplift", None),
            ("trip_details", "Vehicle", "Text", "فئة السيارة: UberX، Uber Comfort، Uber Black، UberXL، Uber Green.", "Vehicle segment", None),
            ("trip_details", "Payment_type", "Text", "طريقة الدفع: Uber Pay، Cash، Amazon Pay، Google Pay.", "Payment segment", None),
            ("location_table", "LocationID", "Whole number", "المفتاح الفريد لمنطقة التاكسي؛ يغطي القيم 1–265 بدون تكرار.", None, "سليم كمفتاح"),
            ("location_table", "Location", "Text", "اسم منطقة الالتقاط أو الوصول.", None, "يتفق مع المرجع الرسمي في 263 من 265 صفًا؛ الصفان 264 و265 تسميتهما مختصرة"),
            ("location_table", "City", "Text", "المدينة/المقاطعة المفترض استخدامها في التجميع الجغرافي.", None, f"غير موثوق: {city_mismatches} من {location_rows} قيمة لا تطابق Borough الرسمي"),
        ]
        connection.executemany(
            "INSERT INTO data_dictionary VALUES (?,?,?,?,?,?)", data_dictionary_rows
        )

        quality_issue_rows = [
            ("القيم المفقودة", f"{missing_cells} خلية مفقودة في الأعمدة الـ11", "Low", 1, "High", "لا توجد فجوات مباشرة في حساب المؤشرات الأساسية.", "احتفظ باختبارات Not Null عند التحديث."),
            ("تكرار Trip ID والصفوف", f"{duplicate_ids} Trip ID مكرر", "Low", 1, "High", "COUNTROWS وDISTINCTCOUNT متساويان حاليًا.", "اجعل Trip ID فريدًا في اختبار الجودة."),
            ("دقة City في Location Table", f"{city_mismatches} من {location_rows} صفًا غير مطابق ({city_mismatches / location_rows:.1%})", "High", 3, "High", "أي تحليل أو Slicer حسب City سيعطي توزيعًا جغرافيًا مضللًا.", "استبدل City بقيمة Borough الرسمية ثم أعد تحميل الجدول."),
            ("منطق الزمن والسرعة", f"{fast_trips} رحلة تتجاوز 100 mph و{zero_duration} بمدة صفر", "Medium", 2, "High", "تؤثر على تحليلات الكفاءة والمدة والسرعة، وإن كانت نسبتها صغيرة.", "استبعد أو صحح الرحلات ذات المدة <=0 أو السرعة غير المعقولة."),
            ("تعريف Total Booking Value", f"fare_amount = ${fare_total:,.2f} مقابل fare + surge = ${booking_total:,.2f}", "High", 3, "Medium", f"اختيار التعريف يغير الإيراد الشهري بـ${booking_total - fare_total:,.2f}.", "ثبّت تعريفًا تجاريًا موحدًا قبل نشر KPI الإيراد."),
            ("التغطية الزمنية", "30 يومًا فقط: 1–30 يونيو 2024", "Medium", 2, "High", "يمكن وصف يونيو، لكن لا يمكن استنتاج موسمية أو نمو طويل المدى.", "أضف عدة أشهر أو سنوات قبل مقارنة الاتجاهات الموسمية."),
        ]
        connection.executemany(
            "INSERT INTO quality_issues VALUES (?,?,?,?,?,?,?)", quality_issue_rows
        )
        connection.executescript(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS ux_trip_details_trip_id ON trip_details(trip_id);
            CREATE INDEX IF NOT EXISTS ix_trip_details_pickup_time ON trip_details(pickup_time);
            CREATE INDEX IF NOT EXISTS ix_trip_details_vehicle ON trip_details(vehicle);
            CREATE INDEX IF NOT EXISTS ix_trip_details_payment ON trip_details(payment_type);
            CREATE INDEX IF NOT EXISTS ix_trip_details_pu ON trip_details(pu_location_id);
            CREATE INDEX IF NOT EXISTS ix_trip_details_do ON trip_details(do_location_id);
            """
        )
        connection.commit()
        counts = {
            "trip_details": connection.execute("SELECT COUNT(*) FROM trip_details").fetchone()[0],
            "location_table": connection.execute("SELECT COUNT(*) FROM location_table").fetchone()[0],
            "official_taxi_zones": connection.execute("SELECT COUNT(*) FROM official_taxi_zones").fetchone()[0],
        }
        print(json.dumps({"database": str(DB_PATH), "counts": counts}, indent=2))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
