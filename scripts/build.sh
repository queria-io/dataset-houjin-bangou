#!/usr/bin/env bash
set -euo pipefail
# incremental (日次差分) は公開済み raw の max(_source_date) を基準に未取込分を
# 判定するので、公開中のバージョンが前提。ビルドは公開中の最新のバージョンから始まる
exec "$(dirname "$0")/../shared/scripts/build-fdl.sh" "$@"
