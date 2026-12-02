#!/usr/bin/env bash
# Linux collector. Files are fetched and acknowledged here; printing is a separate action.
set -euo pipefail
umask 077
: "${DEALER_STATE:?set the absolute private state directory}"
base=$DEALER_STATE
[[ "$base" = /* && -d "$base" && -f "$base/ssh_config" ]]
exec 9>"$base/pickup.lock"
flock -n 9 || exit 0
mkdir -p "$base/captures" "$base/imported"
work=$(mktemp -d "$base/.pickup.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
cd "$work"
site() (
    ulimit -f 4096
    timeout 45 sftp -q -o BatchMode=yes -o StrictHostKeyChecking=yes -F "$base/ssh_config" -b - dealer-receiver
)
site <<<'ls -1 /FromCDK' > listing
while IFS= read -r entry; do
    [[ $entry =~ ^(/?FromCDK/)?([0-9a-f]{32})\.prn$ ]] || continue
    id=${BASH_REMATCH[2]}
    [[ -f "$base/imported/$id.json" ]] && continue
    site <<<"get /FromCDK/$id.prn capture"
    size=$(wc -c < capture)
    (( size > 0 && size <= 1048576 ))
    digest=$(sha256sum capture | cut -d' ' -f1)
    if ! ln capture "$base/captures/$id.prn" 2>/dev/null; then
        cmp capture "$base/captures/$id.prn"
    fi
    # Sync the immutable local original before returning its import receipt.
    sync -f "$base/captures"
    printf '{"capture_id":"%s","sha256":"%s","bytes":%d,"stage":"imported"}\n' "$id" "$digest" "$size" > receipt
    site <<EOF
put receipt /Receipts/$id.partial
rename /Receipts/$id.partial /Receipts/$id.json
EOF
    mv receipt "$base/imported/$id.json"
    rm capture
done < listing
