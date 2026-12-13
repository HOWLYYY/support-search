#!/bin/sh
set -eu
mkdir -p /opt/hf
chown 999:999 /opt/hf
exec setpriv --reuid=999 --regid=999 --init-groups "$@"
