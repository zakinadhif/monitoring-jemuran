#!/bin/bash
cd "$(dirname "$0")/.."
[ -f .env ] && export $(grep -v '^#' .env | xargs)
python -m bridge.serial_bridge "$@"
