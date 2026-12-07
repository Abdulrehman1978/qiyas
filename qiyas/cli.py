"""Command line: qiyas demo | sql | check | report."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .compiler import Query, compile_query, naive_sql
from .model import Model, ModelError

EXAMPLE = Path(__file__).resolve().parent / "data" / "retail.yaml"


def _connect(db: str | None, demo: bool = False, arabic: bool = False):
    try:
        import duckdb
    except ImportError:
        raise SystemExit("This command needs DuckDB: pip install duckdb") from None
    con = duckdb.connect(db or ":memory:")
    if demo:
        from .sample import build
        build(con, arabic=arabic)
    return con


def _query(args) -> Query:
    filters = {}
    for f in args.where or []:
        if "=" not in f:
            raise SystemExit(f"--where {f!r} must look like dimension=value")
        k, v = f.split("=", 1)
        filters.setdefault(k.strip(), []).append(v.strip())
    filters = {k: (v[0] if len(v) == 1 else v) for k, v in filters.items()}
    return Query.from_dict({"measures": args.measures.split(","),
                            "dimensions": [d for d in (args.by or "").split(",") if d],
                            "filters": filters,
                            "order_by": [o for o in (args.order or "").split(",") if o],
                            "limit": args.limit})


def _add_query_args(p):
    p.add_argument("--measures", "-m", required=True, help="comma-separated measures")
    p.add_argument("--by", "-b", help="comma-separated dimensions")
    p.add_argument("--where", "-w", action="append", help="dimension=value (repeat for more)")
    p.add_argument("--order", help="comma-separated; prefix - for descending")
    p.add_argument("--limit", type=int)


def cmd_sql(args) -> int:
    print(compile_query(Model.load(args.model), _query(args)))
    return 0


def cmd_check(args) -> int:
    model, q = Model.load(args.model), _query(args)
    compile_query(model, q)
    _, fanouts = naive_sql(model, q)
    if not fanouts:
        print("No fan-out: a single join would give the same numbers for this query.")
        return 0
    print("A single-join query would over-count:")
    for f in fanouts:
        print(f"  - {f.explain(model)}")
    print("\nqiyas avoids this by aggregating each measure at its own table first. See: qiyas sql ...")
    return 0


def cmd_report(args) -> int:
    from .report import run, to_html, to_text
    model, q = Model.load(args.model), _query(args)
    con = _connect(args.db, demo=args.demo, arabic=args.lang == "ar")
    res = run(model, q, con)
    if args.html:
        Path(args.html).write_text(to_html(model, res, args.title or "", args.lang, args.arabic_digits),
                                   encoding="utf-8")
        print(f"Wrote {args.html}")
    else:
        print(to_text(model, res, args.lang))
        if res.naive_totals:
            print("\nA single-join query would have reported instead:")
            for f in res.fanouts:
                c = (res.totals or dict(zip(q.measures, res.rows[0][len(q.dimensions):])))[f.measure]
                n = res.naive_totals[f.measure]
                print(f"  {model.label(f.measure)}: {n:,} instead of {c:,} ({float(n) / float(c) - 1:+.0%})")
    return 0


def cmd_demo(args) -> int:
    from .report import run, to_text
    model = Model.load(EXAMPLE)
    con = _connect(None, demo=True)
    q = Query(["revenue", "shipping_fees", "collected", "orders"], ["region"])
    res = run(model, q, con)
    print("Sample Saudi retailer: 400 orders, several lines per order, some paid in 4 installments.\n")
    print(to_text(model, res))
    print("\nThe same report from one big join (what most report tools generate):\n")
    for f in res.fanouts:
        c, n = res.totals[f.measure], res.naive_totals[f.measure]
        print(f"  {model.label(f.measure):<15} {float(n):>14,.2f}  instead of {float(c):>12,.2f}  "
              f"({float(n) / float(c) - 1:+.0%})")
    print("\nWhy:")
    for f in res.fanouts:
        print(f"  - {f.explain(model)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="qiyas", description="A metrics engine that cannot double count.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="run the sample report and show what a single join gets wrong").set_defaults(
        func=cmd_demo)

    s = sub.add_parser("sql", help="print the SQL for a query")
    s.add_argument("model")
    _add_query_args(s)
    s.set_defaults(func=cmd_sql)

    c = sub.add_parser("check", help="explain which measures a single-join query would over-count")
    c.add_argument("model")
    _add_query_args(c)
    c.set_defaults(func=cmd_check)

    r = sub.add_parser("report", help="run a query on DuckDB and print or save a report")
    r.add_argument("model")
    _add_query_args(r)
    r.add_argument("--db", help="DuckDB database file")
    r.add_argument("--demo", action="store_true", help="use the built-in sample data")
    r.add_argument("--html", help="write an HTML report to this file")
    r.add_argument("--title")
    r.add_argument("--lang", choices=["en", "ar"], default="en")
    r.add_argument("--arabic-digits", action="store_true", help="use ٠١٢٣ digits in Arabic reports")
    r.set_defaults(func=cmd_report)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except ModelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
