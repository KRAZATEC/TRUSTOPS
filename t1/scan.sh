#!/bin/sh
set -eu
for file in /var/lib/clamav/daily.cld /var/lib/clamav/daily.cvd; do
    if [ -s "$file" ]; then
        published=$(head -c 512 "$file" | cut -d: -f9 | tr -d ' ')
        case "$published" in
            ''|*[!0-9]*) exit 2 ;;
        esac
        age=$(($(date +%s) - published))
        if [ "$age" -lt 0 ] || [ "$age" -gt 86400 ]; then
            echo "Blocked: daily signatures age is $age seconds" >&2
            exit 2
        fi
        exec clamscan --fail-if-cvd-older-than=1 -
    fi
done
echo "Blocked: missing daily signatures" >&2
exit 2