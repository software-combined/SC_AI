#!/bin/sh
# Runs one part on a machine that exists only for it, and sends the results back, also when a test failed.
# A part that sends nothing has no verdict, and another provider can run it.
set -eu
mkdir -p /work/code /work/results
curl -fsS --retry 60 --retry-delay 2 --retry-all-errors -o /work/code.tgz "$CODE_URL"
send=$RESULT_URL
unset CODE_URL RESULT_URL # the tests do not need the links
cd /work/code
tar xzf /work/code.tgz
timeout --kill-after=30 "${MINUTES}m" python3 tools/ci_checks.py run --part "$PART" --of "$PARTS" \
  --results /work/results > /work/results/log.txt 2>&1 || echo "exit $?" >> /work/results/log.txt
tar czf /work/results.tgz -C /work/results .
curl -fsS --retry 5 --retry-all-errors -X PUT -H 'x-ms-blob-type: BlockBlob' -T /work/results.tgz "$send"
