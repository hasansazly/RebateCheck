"""Adapters for valid synthetic data only. Optional imports stay local."""
import csv
import io

from benchmarks.v040.native import NAMES, KEYS, MONEY


def mapping(table, names):
    return names[table] if names else {x: x for x in NAMES[table]}


def polars_engine():
    import polars as pl
    if pl.thread_pool_size() != 1:
        raise RuntimeError("Set POLARS_MAX_THREADS=1 before starting Python")

    def table_diff(t, a, ma, b, mb):
        def frame(raw, names):
            fields = mapping(t, names)
            return pl.read_csv(raw[t], columns=list(fields.values()), infer_schema=False,
                               schema_overrides={fields[MONEY[t]]: pl.Decimal(18, 2)},
                               empty_string_is_null=False).rename({v:k for k,v in fields.items()})

        keys = KEYS[t]
        joined = frame(a, ma).join(frame(b, mb), on=keys, how="full", coalesce=False, suffix="_r")
        added = pl.col(keys[0]).is_null()
        removed = pl.col(keys[0]+"_r").is_null()
        changed = pl.any_horizontal([pl.col(k).ne_missing(pl.col(k+"_r"))
                                     for k in NAMES[t] if k not in keys])
        action = (pl.when(added).then(pl.lit("added")).when(removed).then(pl.lit("removed"))
                  .otherwise(pl.lit("modified")).alias("action"))
        return joined.filter(added | removed | changed).select(
            action, *[pl.coalesce(k, k+"_r") for k in keys]).iter_rows()

    return lambda *args: {(t, *row) for t in NAMES for row in table_diff(t, *args)}


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def duckdb_engine():
    import duckdb
    import fsspec  # file-like in-memory CSV transport
    db = duckdb.connect(":memory:", config={"threads": 1})
    if db.sql("select current_setting('threads')").fetchall() != [(1,)]:
        raise RuntimeError("Expected one DuckDB thread")

    fs = fsspec.filesystem("memory")
    db.register_filesystem(fs)

    def table_diff(t, a, ma, b, mb):
        def relation(raw, names, path):
            fields = mapping(t, names)
            header = next(csv.reader([io.BytesIO(raw[t]).readline().decode("utf-8-sig")]))
            fs.pipe_file(path, raw[t])
            def column(k):
                kind = "DECIMAL(18,2)" if k == fields[MONEY[t]] else "VARCHAR"
                return "'" + k.replace("'", "''") + "': '" + kind + "'"
            types = ", ".join(map(column, header))
            projection = ", ".join(f"{quote(v)} AS {quote(k)}" for k,v in fields.items())
            return (f"(SELECT {projection} FROM read_csv('memory://{path}', header=true, "
                    f"columns={{{types}}}, auto_detect=false))")

        old_data = relation(a, ma, "/rebatecheck-benchmark-old.csv")
        new_data = relation(b, mb, "/rebatecheck-benchmark-new.csv")
        keys = KEYS[t]
        join = " AND ".join(f"a.{quote(k)} = b.{quote(k)}" for k in keys)
        out = ", ".join(f"coalesce(a.{quote(k)}, b.{quote(k)})" for k in keys)
        # Unquoted empty CSV fields can become SQL NULL. Quoted empty is equivalent.
        def value(side, k):
            col = f"{side}.{quote(k)}"
            return col if k == MONEY[t] else f"coalesce({col}, '')"
        diff = " OR ".join(f"{value('a', k)} IS DISTINCT FROM {value('b', k)}"
                           for k in NAMES[t] if k not in keys)
        query = f"""
            SELECT CASE WHEN a.supplier IS NULL THEN 'added'
                        WHEN b.supplier IS NULL THEN 'removed' ELSE 'modified' END, {out}
            FROM {old_data} a FULL OUTER JOIN {new_data} b ON {join}
            WHERE a.supplier IS NULL OR b.supplier IS NULL OR {diff}
        """
        try:
            return db.execute(query).fetchall()
        finally:
            fs.rm(["/rebatecheck-benchmark-old.csv", "/rebatecheck-benchmark-new.csv"])

    return lambda *args: {(t, *row) for t in NAMES for row in table_diff(t, *args)}


def engine(method):
    if method == "RebateCheck":
        from rebatecheck import changes, inputs
        if inputs._native is None:
            raise RuntimeError("Run python3 tools/build_native.py before measuring")
        return changes.changed_csv_keys
    return {"Polars": polars_engine, "DuckDB": duckdb_engine}[method]()
