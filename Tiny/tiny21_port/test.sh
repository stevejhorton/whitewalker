#!/bin/sh
# Regression test: 43 questions at creativity 0 must match golden_ref.txt exactly.
set -e
cd "$(dirname "$0")"
[ -x ./tiny ] || make tiny
./tiny 0 -p < questions.txt 2>&1 \
 | grep -v '^TINY\|^Loading\|^Ready\|^Ask\|^sums\|^Type\|^Goodbye\|^$' \
 | sed 's/^> *//; s/\[\([0-9]*\) letters in [0-9.]* seconds\]/[\1 letters]/' > /tmp/tiny_test_out.txt
if diff -q golden_ref.txt /tmp/tiny_test_out.txt >/dev/null; then echo "PASS: 43/43 answers match"; else echo "FAIL"; diff golden_ref.txt /tmp/tiny_test_out.txt | head; exit 1; fi
