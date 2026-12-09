#!/bin/bash
# MSCW ticker refresh: aggregate kerning.gg public feed -> data.json -> git push
set -e
exec >> /home/ubuntu/mscw-ticker/update.log 2>&1
echo "=== $(date -u +%FT%TZ) ==="
cd /home/ubuntu/mscw-ticker-data
python3 /home/ubuntu/mscw-ticker/aggregate.py || { echo "AGG FAIL"; exit 1; }
git add -A
if git diff --cached --quiet; then echo "no changes"; exit 0; fi
git -c user.name="mscw-ticker" -c user.email="ticker@localhost" commit -qm "auto $(date -u +%FT%TZ)"
git push -q origin master && echo "pushed"
