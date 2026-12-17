#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null || ! python3 -c 'import sys; sys.exit(sys.version_info < (3,11))'; then
  echo 'Install Python 3.11 or newer from python.org, then start RebateCheck again.'
  exit 2
fi
exec python3 -B -m rebatecheck web
