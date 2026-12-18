"""Repeatable development check for the opt-in importer. No release timing."""
import csv
import io
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rebatecheck import accounting, engine, inputs


def batch(number):
    # Independent arithmetic for fixed controls. One short credit and one
    # underposting on different lines, or no findings for even batches.
    n = 25000
    flagged = number % 2
    raw = {}
    controls = {}
    for j, table in enumerate(('claims', 'responses', 'postings')):
        stream = io.StringIO(newline='')
        writer = csv.writer(stream, delimiter=(',', ';', '\t')[(number+j)%3])
        headers = list(inputs.FIELDS[table])
        headers[0] = 'Vendor ID'
        writer.writerow(headers+['Currency'])
        for i in range(n):
            line = str(i).zfill(6)
            common = [f'S{number:02}', 'East']
            key = 'C'+line
            memo = 'M'+line
            amount = '$1,200.00'
            if j and flagged and i == 7:
                amount = '$1,199.99'
            if j == 2 and flagged and i == 13:
                amount = '$1,199.50'
            if j == 0:
                fields = [key, '01', 'Lamp', amount]
            elif j == 1:
                fields = [key, '01', 'Lamp', 'E'+line, 'Issued', memo, amount, '']
            else:
                fields = [memo, 'P'+line, amount]
            writer.writerow(common+fields+['USD'])
        raw[table] = stream.getvalue().encode('utf-8-sig')
        total = n*120000 - flagged*(0, 1, 51)[j]
        controls[table] = dict(rows=n, usd=f'{total//100}.{total%100:02}')
    plan = accounting.suggest(accounting.headers(raw))
    report = engine.reconcile(accounting.load(raw, plan, controls=controls))
    actual = [(r['flags'], r['key'][2:], r['left_minus_right_usd']) for r in report['exceptions']]
    expected = [(['issued_below_request'], ['C000007','01'], '0.01'),
                (['posted_below_memo'], ['M000013'], '0.50')] if flagged else []
    if actual != expected or report['controls'] != controls or sum(report['rows'].values()) != 3*n:
        raise AssertionError(f'Development batch {number} differs from independent expectations')
    return len(actual)


if __name__ == '__main__':
    checks = [batch(i) for i in range(14)]
    print('Native' if inputs._native else 'Pure Python', 'backend')
    print('14 synthetic batches, 1,050,000 delimited rows,', checks.count(0), 'clean batches,',
          sum(checks), 'expected findings, exact controls and findings passed.')
