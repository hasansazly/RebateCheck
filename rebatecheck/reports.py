"""Standalone reports. Never insert unescaped values into markup."""
import csv
from html import escape as esc
import io
import json
from pathlib import Path

CSS = Path(__file__).with_name("style.css").read_text(encoding="utf-8")
LABELS = {
    "no_request": ("No request", "Locate the original claim or confirm an unrelated credit."),
    "no_response": ("No response", "Check the supplier’s processing date and claim reference."),
    "sku_mismatch": ("Item differs", "Verify both product codes and any substitutions."),
    "hold": ("On hold", "Check the requested documents and follow-up date."),
    "rejected": ("Rejected", "Compare the rejection reason with the agreement."),
    "supplier_note": ("Supplier note", "Read the supplier’s original note."),
    "issued_below_request": ("Short credit", "Check the eligible units, approved amount and reason."),
    "issued_above_request": ("Excess credit", "Check for a duplicate credit or changed agreement."),
    "no_supplier_memo": ("Unmatched posting", "Locate the matching supplier memo."),
    "posting_not_found": ("Posting missing", "Check the posting date, branch and ledger extract."),
    "posted_below_memo": ("Underposted", "Check for additional entries or an incomplete posting."),
    "posted_above_memo": ("Overposted", "Review the posting amount and possible repeated entries."),
}


def dollars(value):
    whole, frac = value.lstrip("-").split(".")
    return ("−" if value.startswith("-") else "") + f"${int(whole):,}.{frac}"


def page(title,body):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="same-origin"><title>{esc(title)} · RebateCheck</title>
<style>{CSS}</style></head><body><main>
<header><strong><i aria-hidden="true">✓</i> RebateCheck</strong><small>Local review &nbsp; / &nbsp; USD</small></header>
{body}<footer>RebateCheck &nbsp; · &nbsp; Read-only comparison &nbsp; · &nbsp; Verify discrepancies before acting</footer>
</main></body></html>"""


def change_card(item):
    supplier, branch, *ids = item["key"]
    label = {"claims": "Claim", "responses": "Event", "postings": "Posting"}[item["table"]]
    ident = " · Line ".join(ids)
    action = item["action"]
    old = None if action == "added" else item["details"][0]
    new = None if action == "removed" else item["details"][-1]

    def show(row, field):
        if row is None:
            return "Absent"
        if field.endswith("_usd"):
            return dollars(row["usd"])
        return esc(row[field]) if row[field] else "(blank)"

    fields = "".join(f'<li><b>{esc(field)}</b><br>{show(old,field)} → {show(new,field)}</li>'
                     for field in item["changed_fields"])
    sources = " · ".join(item["source_records"])
    # JSON escapes make visually identical Unicode sequences distinguishable.
    audit = esc(json.dumps(item["details"], indent=2, ensure_ascii=True))
    return f"""<article><div class="top"><div><small>{esc(supplier)} / {esc(branch)} · {label} {esc(ident)}</small>
<h3>{label} {action}</h3></div><div class="amount">{dollars(item['left_minus_right_usd'])}
<small>Earlier minus current</small></div></div>
<p>Earlier → Current</p><ul>{fields}</ul><p>{esc(sources)}</p>
<details><summary>View exact source values</summary><pre>{audit}</pre></details></article>"""


def evidence(item):
    if item["stage"] == "reference_vs_current":
        return change_card(item)
    title=" · ".join(LABELS[flag][0] for flag in item["flags"])
    steps=" ".join(LABELS[flag][1] for flag in item["flags"])
    supplier,branch,*ref=item["key"]
    if item["stage"]=="request_vs_issued":
        key=f"Claim {ref[0]} · Line {ref[1]}"
        sides=("Requested","Issued")
    else:
        key="Memo "+ref[0]
        sides=("Issued","Posted")
    details=[]
    for row in item["details"]:
        text=" · ".join(f"{k.title()} {v}" for k,v in row.items() if k not in ("source","usd") and v)
        details.append(f'<li><b>{esc(row["source"])}</b> · {dollars(row["usd"])}<br>{esc(text)}</li>')
    return f"""<article><div class="top"><div><small>{esc(supplier)} / {esc(branch)} &nbsp; · &nbsp; {esc(key)}</small>
<h3>{esc(title)}</h3></div><div class="amount">{dollars(item['left_minus_right_usd'])}<small>Difference</small></div></div>
<p>{sides[0]} {dollars(item['left_usd'])} &nbsp; → &nbsp; {sides[1]} {dollars(item['right_usd'])}</p>
<p>{esc(steps)}</p><details><summary>View {len(details)} source records</summary><ul>{''.join(details)}</ul></details></article>"""


def review(report,controls="",items=None):
    rows=report["exceptions"]
    count=len(rows)
    heading=("1 item needs review" if count==1 else f"{count} items need review") if count else "No differences found"
    cards="".join(f'<div><small>{k.title()}</small><strong>{dollars(v)}</strong></div>'
                  for k,v in report["totals_usd"].items())
    summary=" &nbsp; · &nbsp; ".join(f"{n:,} {k}" for k,n in report["rows"].items())
    findings="".join(evidence(x) for x in (rows if items is None else items))
    if not count:
        findings='<article>These checks found no discrepancy. Confirm the files cover the same period and contain every expected record.</article>'
    audit = {k: report[k] for k in ("input_sha256", "mapping", "policy_sha256")}
    if "controls" in report:
        summary += " &nbsp; · &nbsp; Control totals matched"
        audit["controls"] = report["controls"]
    if "reference" in report:
        count_ref = report["reference"]["changes"]
        summary += f" &nbsp; · &nbsp; {count_ref:,} record change" + ("" if count_ref == 1 else "s")
        audit["reference"] = report["reference"]
    provenance = esc(json.dumps(audit, indent=2, ensure_ascii=False))
    return f"""<div class="eyebrow">Reconciliation summary</div><h1>{heading}</h1>
<p>{summary} &nbsp; · &nbsp; {report['approved_note_events']} approved note events</p>
<section class="metrics">{cards}</section>
<div class="notice">{esc(report['caveat'])} Difference equals the left amount minus the right amount.</div>
{controls}{findings}<details class="audit"><summary>Source fingerprints and column mapping</summary><pre>{provenance}</pre></details>"""


def safe_cell(value):
    # Only potentially unsafe *text* is prefixed. Actual numeric amounts are generated by the engine.
    return "'"+value if value.lstrip().startswith(("=","+","-","@","＝","＋","－","＠")) else value


def flat(report):
    buf=io.StringIO(newline="")
    writer=csv.writer(buf)
    tables=("claims","responses","postings")
    reference = report.get("reference")

    def fingerprints(side):
        by_role = {name.split(".")[0]: digest for name, digest in side["input_sha256"].items()}
        return [by_role[role] for role in tables]

    original = fingerprints(report)
    previous = fingerprints(reference) if reference else []
    changes = (["table", "action", "changed_fields", "event", "posting"] +
               [f"reference_{name}_sha256" for name in tables]) if reference else []
    writer.writerow(["stage","supplier","branch","claim","line","memo","flags","left_usd","right_usd",
                     "left_minus_right_usd","evidence","details","claims_sha256","responses_sha256",
                     "postings_sha256","policy_sha256","caveat"] + (["controls"] if "controls" in report else []) + changes)
    extra = [json.dumps(report["controls"])] if "controls" in report else []
    for item in report["exceptions"]:
        key=item["key"]
        ids=key+[""] if len(key)==4 else key[:2]+["","",key[-1]]
        columns = []
        if reference:
            table = item.get("table", "")
            if table in ("responses", "postings"):
                ids = key[:2] + ["", "", ""]
            columns = [table, item.get("action", ""), " | ".join(item.get("changed_fields", [])),
                       safe_cell(key[-1]) if table == "responses" else "",
                       safe_cell(key[-1]) if table == "postings" else "",
                       *previous]
        writer.writerow([item["stage"],*map(safe_cell,ids)," | ".join(item["flags"]),item["left_usd"],
                         item["right_usd"],item["left_minus_right_usd"]," | ".join(item["source_records"]),
                         json.dumps(item["details"],ensure_ascii=False),
                         *original,
                         report["policy_sha256"],report["caveat"], *extra, *columns])
    return buf.getvalue()


def export(report,fmt):
    if fmt=="json":
        out=json.dumps(report,indent=2,ensure_ascii=False)+"\n"
    elif fmt=="csv":
        out=flat(report)
    elif fmt=="html":
        out=page("Review",review(report))
    else:
        raise ValueError("Unknown report format")
    return out.encode("utf-8")
