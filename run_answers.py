import duckdb, re
con = duckdb.connect()
con.execute("CREATE VIEW raw AS SELECT * FROM read_csv_auto('orders.csv', types={'created_at':'VARCHAR'})")
con.execute("CREATE VIEW clean AS SELECT * FROM read_parquet('orders_clean.parquet')")
con.execute("CREATE VIEW assign AS SELECT * FROM read_csv_auto('experiment_assignment.csv')")
con.execute("CREATE VIEW stores AS SELECT * FROM read_csv_auto('stores.csv')")
for block in re.split(r"(?m)^-- (?=Q\d)", open('answers.sql').read())[1:]:
    title, _, sql = block.partition("\n")
    sql = "\n".join(l for l in sql.splitlines() if not l.startswith("--"))
    print("\n==", title); print(con.execute(sql).fetchdf().to_string(index=False))
