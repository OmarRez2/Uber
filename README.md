# Uber Trips Analytics

<p>
  <picture>
    <source media="(max-width: 1011px)" srcset="assets/finding-phone.svg">
    <img src="assets/finding.svg" width="100%" alt="Uber Trips: Sunday only leads because June had five. Per day, Wednesday is busiest. Average trips per day in June 2024: Monday 3,663, Tuesday 3,775, Wednesday 3,930, Thursday 2,793, Friday 2,315, Saturday 3,733, Sunday 3,833.">
  </picture>
</p>

Wednesday averages 3,930 trips a day, against 3,833 for Sunday. The data covers 103,728 trips in June 2024.

[Case study](https://omarrez2.github.io/projects/uber-trips-analytics/) · [Power BI report](Uber_Project.pbix) · [SQL Server queries](Uber_Insights_Queries_SQLServer.sql) · [Query results](Uber_Query_Results/)

![Power BI overview page with six KPI cards, bookings by payment type and day or night, bookings by day of June, a vehicle table and pickup location charts](dashboard-preview.png)

## The question

When and where is demand highest, which vehicles carry it, and how efficient are trips once bad records are excluded? The data is a public dataset of Uber trips from June 2024.

## What I built

- A Power BI report with three pages (Overview, Time Analysis and a Details drill-through page) and two tooltip pages (Trip Snapshot and Dashboard Guide).
- A SQL Server setup script with trip and location tables, five indexes and reporting views.
- 17 analysis queries in T-SQL, with a SQLite version and the exported result of each one.
- Python scripts for the SQLite audit database and the SQL Server import files.

## Headline numbers

| Measure | Result |
|---|---:|
| Bookings | 103,728 |
| Fare revenue (fare only) | $1,348,291.45 |
| Booking value (fare plus surge) | $1,553,672.81 |
| Average booking value | $14.98 |
| Average trip | 3.36 miles, 15.86 minutes |
| Fare per mile: mean of each valid trip's fare ÷ distance | $4.43 |

I keep both money definitions because the data does not say which one the business treats as revenue. The report cards use booking value. The query results mostly use fare only.

## What I found

- **Weekdays need a per-day average.** Saturday and Sunday each occur five times in June 2024, the other weekdays four times.
- **UberX carries the most trips:** 38,744 bookings (37.4%).
- **Demand peaks in the 3 pm hour.** From 06:00 to 17:59 the SQL queries count 72.8% of bookings. The report ends its day at 16:59, so its Day Trip share is lower (65.3%).
- **Surge looks like a recording rule.** It appears on 94.8% of Uber Pay trips but only two cash trips.
- **290 trips failed the duration or speed checks.** The efficiency figures use the other 103,438.

## What I would do next

These are suggestions from the data, not results anyone has measured.

- Plan vehicle supply on average demand per weekday, not on monthly totals.
- Ask the data owner how surge is recorded by payment type before reporting surge revenue.
- Keep the distance and duration checks running so bad trips stay out of the efficiency figures.

## How I checked the numbers

[Query 1](Uber_Insights_Queries_SQLServer.sql) confirms one row per trip, query 3 counts impossible durations and speeds, and query 8 compares weekdays per calendar day. A valid trip lasts more than 0 and at most 240 minutes, at 100 mph or less. Every query result is in [Uber_Query_Results](Uber_Query_Results/) as a CSV file. The T-SQL and SQLite versions return the same rows for all 17 queries; only the order of ties differs in queries 10 and 16. Rebuilding the database from a fresh copy of this repository gives the same results.

## What the data cannot show

- One month of data cannot show seasonality or a trend.
- It cannot settle whether surge belongs in revenue.
- It records trips that happened, so it says nothing about requests that went unserved.

## How to run it

1. Open `Uber_Project.pbix` in Power BI Desktop. This is the quickest way to see the report.
2. To read the model as text, open `Uber_Project_Editable/Uber_Project.pbip`. Its two Excel sources use absolute paths from my computer, so change them in Power Query before refreshing.
3. To run the 17 queries without a database server, build the local SQLite database from the two Excel files, then run them:

   ```sh
   python -m pip install openpyxl
   python build_uber_analysis_db.py
   python run_uber_queries.py
   ```

4. To load the same data into SQL Server Express, build the database as above, then run `Import_Uber_To_SQLServer.bat`. It creates the `Uber` database, loads the three tables, checks the row counts and runs the T-SQL queries. It stops without changing any rows if it finds a partial import.

## Repository files

| Path | What it is |
|---|---|
| [Uber_Project.pbix](Uber_Project.pbix) | The finished Power BI report |
| [Uber_Project_Editable/](Uber_Project_Editable/) | PBIP report and TMDL model. It also holds a leftover page, `Duplicate of Overview`, that the PBIX does not have. |
| [Uber Trip Details.xlsx](Uber%20Trip%20Details.xlsx), [Location Table.xlsx](Location%20Table.xlsx) | Source data |
| [official_taxi_zone_lookup.csv](official_taxi_zone_lookup.csv) | Taxi zone lookup used by the audit database |
| [Setup_Uber_SQLServer.sql](Setup_Uber_SQLServer.sql) | SQL Server database, tables, indexes and views |
| [Uber_Insights_Queries_SQLServer.sql](Uber_Insights_Queries_SQLServer.sql) | The 17 queries in T-SQL |
| [Uber_Insights_Queries.sql](Uber_Insights_Queries.sql) | The same analysis for SQLite |
| [Uber_Query_Results/](Uber_Query_Results/) | One CSV per query and a summary |
| [SQLServer_Query_Test_Output.txt](SQLServer_Query_Test_Output.txt) | Recorded output of a SQL Server run |
| [build_uber_analysis_db.py](build_uber_analysis_db.py) | Builds the SQLite audit database from the two Excel files |
| [prepare_sqlserver_data.py](prepare_sqlserver_data.py), [Import_Uber_To_SQLServer.bat](Import_Uber_To_SQLServer.bat) | SQL Server import |
| [run_uber_queries.py](run_uber_queries.py), [Run_Uber_Queries.bat](Run_Uber_Queries.bat) | Run the SQLite queries and export the results |
| [Images/](Images/) | Report icons and backgrounds |
| [dashboard-preview.png](dashboard-preview.png) | The screenshot above |

---

Built by [Omar Rezk](https://omarrez2.github.io) · [LinkedIn](https://www.linkedin.com/in/omar-rezk-70868b211/) · [More projects](https://omarrez2.github.io/projects/)
