#!/bin/sh
# Refuse to interpolate an invalid value into Nginx configuration.
set -eu
host=${SMS_PUBLIC_HOST:-}
label='[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?'
if [ "${#host}" -gt 253 ] || ! printf '%s\n' "$host" | grep -Eq "^${label}(\.${label})+$" ||
   [ "$(printf '%s' "$host" | tr -cd 'a-z0-9.-')" != "$host" ]; then
    printf '%s\n' 'SMS_PUBLIC_HOST must be one lowercase DNS name without a scheme or port.' >&2
    exit 1
fi
