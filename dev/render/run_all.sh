#!/bin/bash
# Full sprite batch (two lanes so both cores stay busy).  usage: run_all.sh [out_dir]   -> then: python3 pack_sheets.py [out_dir]
OUT=${1:-/tmp/work/render}; R="python3 $(dirname "$0")/render_assets.py"
lane_a() {
  for v in 0 1; do $R nature.oak --variant $v --samples 36 --out $OUT; $R nature.pine --variant $v --samples 36 --out $OUT; done
  $R nature.olive --samples 36 --out $OUT; $R nature.cypress --samples 36 --out $OUT; $R nature.deadtree --samples 36 --out $OUT; $R nature.stump --samples 36 --out $OUT
  $R nature.reeds --samples 36 --out $OUT; $R nature.stonemine --samples 36 --out $OUT; $R nature.goldmine --samples 36 --out $OUT
  for b in house granary storagepit barracks dock towncenter canoe; do $R buildings.$b --samples 40 --out $OUT; done
  for r in villager builder lumberjack; do $R human.$r --samples 16 --out $OUT; done
}
lane_b() {
  for v in 0 1 2; do $R props.palm --variant $v --samples 36 --out $OUT; done
  for v in 0 1 2; do $R props.rocks --variant $v --samples 36 --out $OUT; done
  for v in 0 1; do $R props.bush --variant $v --samples 36 --out $OUT; done
  for r in clubman forager hunter fisher; do $R human.$r --samples 16 --out $OUT; done
}
lane_a > $OUT.laneA.log 2>&1 &
lane_b > $OUT.laneB.log 2>&1 &
wait
echo ALLDONE > $OUT.done
