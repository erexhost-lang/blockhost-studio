#!/bin/sh
# Generates /etc/squid/squid.conf from SANDBOX_EGRESS_ALLOWLIST and runs squid
# in the foreground. Only requests from Docker networks to allowlisted domains
# are permitted; everything else is denied.
set -e

ALLOWLIST="${SANDBOX_EGRESS_ALLOWLIST:-registry.npmjs.org,nodejs.org,pypi.org,files.pythonhosted.org}"

DOMAINS=""
IFS=','
for d in $ALLOWLIST; do
    d=$(echo "$d" | tr -d ' ')
    [ -z "$d" ] && continue
    DOMAINS="$DOMAINS $d .$d"
done
unset IFS

cat > /etc/squid/squid.conf <<EOF
# Generated at container start from SANDBOX_EGRESS_ALLOWLIST — do not edit.
http_port 3128

acl sandbox_src src 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16
acl allowed_domains dstdomain$DOMAINS

http_access allow sandbox_src allowed_domains
http_access deny all

# Sandbox traffic is per-request; caching adds state we don't want.
cache deny all
cache_dir none

# Privacy hardening: don't leak proxy details to allowlisted origins.
forwarded_for delete
via off

dns_v4_first on
pid_filename /tmp/squid.pid
access_log stdio:/proc/self/fd/1
EOF

exec squid -N -d 1
