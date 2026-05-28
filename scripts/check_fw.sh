#!/bin/bash
echo "=== ufw ==="
ufw status
echo ""
echo "=== firewalld ==="
systemctl is-active firewalld 2>/dev/null || echo "not active"
echo ""
echo "=== nginx listen ==="
ss -tlnp | grep -E ":80 |:5000"
echo ""
echo "=== localhost test ==="
curl -s -o /dev/null -w "HTTP:%{http_code}\n" http://localhost:80/
echo ""
echo "=== public IP test ==="
curl -s -o /dev/null -w "HTTP:%{http_code}\n" --connect-timeout 5 http://118.89.16.38/ 2>&1 || echo "timeout"
