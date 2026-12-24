"""'Ask the data': question -> SQL (Claude) -> checked, read-only DuckDB -> answer. No API key needed for the preset questions."""
import json, os, re
import duckdb

SCHEMA = """
Tables (DuckDB SQL). Data = cleaned, delivered Zippto orders (duplicates, test orders and cancelled orders removed; all times IST).
orders(order_id, customer_id, store_id, city, ts TIMESTAMP, date DATE, week INT 1-16 since 3 Aug, launch_week INT 1-8 (NULL before launch),
       hour INT 0-23, band VARCHAR ('00-04','04-06','06-12','12-18','18-22','22-24'), night BOOLEAN (00:00-04:00 IST), post BOOLEAN (on/after 2026-09-28 = since launch),
       experiment_group ('control' pays Rs 25 night fee / 'free_delivery'), status, gmv, discount, delivery_fee,
       refund (rupees refunded on this order, positive), net_rev = 0.22*(gmv-discount)+delivery_fee, net_rev_ref (same but refunds reverse revenue),
       rider (rider cost), pack (packaging Rs 7), store_cost (night store cost allocated to the order, 0 by day),
       cm (contribution margin per order = net_rev - rider - pack - store_cost), cm_ref (same using net_rev_ref), on_time BOOLEAN)
assignment(customer_id, experiment_group, assigned_at)   -- all 42,000 assigned users, including those who never ordered
stores(store_id, city, night_enabled BOOLEAN)
Rules: night/day and 'since launch' filters are columns (night, post). Net GMV = gmv - refund. Refund rate = sum(refund)/sum(gmv).
Use per-assigned-user rates by joining assignment. Round money to 2 decimals. Cities: Bengaluru, Mumbai, Gurugram, Hyderabad.
"""

BLOCKED = re.compile(r"\b(attach|copy|export|install|load|pragma|create|insert|update|delete|drop|alter|call|set|read_\w+|glob|parquet_\w+|"
                     r"sniff_csv|http\w*|httpfs|summarize|describe|show|use|checkpoint|vacuum|import|replace)\b|\.(csv|parquet|json)|['\"]\s*/|\.\./", re.I)

def connect(parquet="orders_clean.parquet", assign="experiment_assignment.csv", stores="stores.csv", raw="orders.csv"):
    con = duckdb.connect()
    con.execute(f"CREATE TABLE orders AS SELECT * FROM read_parquet('{parquet}')")
    con.execute(f"CREATE TABLE assignment AS SELECT * FROM read_csv_auto('{assign}')")
    con.execute(f"CREATE TABLE stores AS SELECT * FROM read_csv_auto('{stores}')")
    con.execute("CREATE VIEW clean AS SELECT * FROM orders"); con.execute("CREATE VIEW assign AS SELECT * FROM assignment")   # names used by answers.sql
    if os.path.exists(raw):   # raw rows are only needed for the two data-quality questions (Q10, Q11)
        con.execute(f"CREATE TABLE raw AS SELECT * FROM read_csv_auto('{raw}', types={{'created_at':'VARCHAR'}})")
    con.execute("SET enable_external_access=false"); con.execute("SET lock_configuration=true")
    return con

def check_sql(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if ";" in s: raise ValueError("Only one statement is allowed.")
    if not re.match(r"(?is)^(select|with)\b", s): raise ValueError("Only SELECT queries are allowed.")
    bad = BLOCKED.search(re.sub(r"'[^']*'", "''", s))   # ignore words inside string literals
    if bad: raise ValueError(f"Not allowed in a question query: {bad.group(0)!r}")
    return s

def run(con, sql: str, max_rows=200):
    s = check_sql(sql)
    return con.execute(f"SELECT * FROM ({s}) LIMIT {max_rows}").fetchdf()

def preset_questions(path="answers.sql"):
    out = {}
    for block in re.split(r"(?m)^-- (?=Q\d)", open(path).read())[1:]:
        title, _, sql = block.partition("\n")
        if "check" in title.split(":")[0].lower() or not title.startswith("Q"): continue
        out[title.strip()] = "\n".join(l for l in sql.splitlines() if not l.startswith("--")).strip()
    return out

def _client():
    import anthropic
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key: raise RuntimeError("no key")
    return anthropic.Anthropic(api_key=key)

def _text(msg): return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

def ask(con, question, model=None, history=None, client=None):
    """Returns dict(sql, df, answer). Raises on failure. One automatic retry if the SQL errors."""
    client = client or _client(); model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    system = ("You are a data analyst for Zippto. Write ONE DuckDB SELECT query that answers the question using only these tables.\n" + SCHEMA +
              '\nReply with JSON only: {"sql": "...", "note": "one sentence on any assumption"}. If the question cannot be answered from these tables, '
              'reply {"sql": "", "note": "why"}.')
    msgs = (history or []) + [{"role": "user", "content": question}]
    sql, note, err, df = "", "", None, None
    for _ in range(2):
        m = client.messages.create(model=model, max_tokens=700, system=system, messages=msgs + ([{"role": "user", "content": f"That query failed: {err}. Fix it."}] if err else []))
        raw = _text(m); j = json.loads(re.search(r"\{.*\}", raw, re.S).group(0)); sql, note = j.get("sql", ""), j.get("note", "")
        if not sql: return {"sql": "", "df": None, "answer": note}
        try: df = run(con, sql); err = None; break
        except Exception as e: err = str(e)[:300]
    if err: raise RuntimeError(f"Could not run a valid query: {err}")
    head = df.head(20).to_csv(index=False)
    m = client.messages.create(model=model, max_tokens=300, messages=[{"role": "user", "content":
        f"Question: {question}\nSQL result (first rows, CSV):\n{head}\nAnswer in 1-3 sentences using only these numbers. Mention the assumption if relevant: {note}"}])
    return {"sql": sql, "df": df, "answer": _text(m).strip()}
