#!/bin/bash
echo "=== Port 80 listening? ==="
ss -tlnp | grep ':80 ' || echo "NOT LISTENING on port 80"
echo ""
echo "=== Port 5000 listening? ==="
ss -tlnp | grep ':5000 ' || echo "NOT LISTENING on port 5000"
echo ""
echo "=== Nginx status ==="
systemctl status nginx --no-pager -l 2>&1 | head -12
echo ""
echo "=== Bidding-web status ==="
systemctl status bidding-web --no-pager -l 2>&1 | head -12
echo ""
echo "=== Test local nginx ==="
curl -s -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:80/ 2>&1
echo ""
echo "=== Test local flask ==="
curl -s -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:5000/ 2>&1
echo ""
echo "=== Nginx config ==="
nginx -T 2>&1 | grep -A5 "server_name 118"
echo ""
echo "=== Iptables ==="
iptables -L INPUT -n 2>&1 | head -10
