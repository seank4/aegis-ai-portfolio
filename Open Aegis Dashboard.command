#!/bin/zsh

cd -- "${0:A:h}" || exit 1
printf 'Starting Aegis. Leave this window open while using the dashboard.\n'
exec python3 -B dashboard.py --port 0 --open-browser
