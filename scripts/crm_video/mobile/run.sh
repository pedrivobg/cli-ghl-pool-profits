#!/bin/bash
cd "$(dirname "$0")"
trap 'python3 rename.py "Test Snapshot"; (cd /home/user/cli-ghl-pool-profits/scripts && python3 /tmp/claude-0/-home-user-cli-ghl-pool-profits/699fb89e-b5b9-5d09-8fd8-8670d4ac097b/scratchpad/mobile_video/reset_sarah.py)' EXIT
python3 rename.py "Demo Pool Service" || exit 1
sleep 5
timeout 420 node record_m.js
