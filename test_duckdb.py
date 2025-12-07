#!/usr/bin/env python3
import duckdb

# Test DuckDB functionality
conn = duckdb.connect("tmp/slow-ledg/data/warehouse.duckdb")
conn.execute("CREATE TABLE IF NOT EXISTS test (id INTEGER, name VARCHAR)")
conn.execute("INSERT INTO test VALUES (1, 'test')")
result = conn.execute("SELECT * FROM test").fetchall()
print("DuckDB test result:", result)
conn.close()
print("DuckDB test successful!")