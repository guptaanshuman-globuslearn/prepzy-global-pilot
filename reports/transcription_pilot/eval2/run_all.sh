#!/bin/bash
cd /home/claude/wt/r7tx
export PREPZY_PILOT_LEDGER=/home/claude/wt/r7tx/reports/generation/spend_transcription_eval2.jsonl
set -a; . ~/.secrets/prepzy.env; set +a
for d in 20261201_clean 20261201_stress 20261202_clean 20261202_stress 20261203_clean 20261203_stress; do
  PYTHONPATH=src python scripts/transcription_pilot/run_pilot.py $DATA/$d --read mathpix,mini_faithful2,nano_faithful2,mini_repo --cap-usd 1.8 --mathpix-cap-usd 0.8 --workers 6 > $DATA/read_$d.log 2>&1
done
echo finished > $DATA/run_all.done
