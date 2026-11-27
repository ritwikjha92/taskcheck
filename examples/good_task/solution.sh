#!/bin/bash
cat > /app/count.sh <<'SCRIPT'
#!/bin/bash
grep ' ERROR ' /app/server.log | grep -o 'code=[0-9]*' | cut -d= -f2 | sort | uniq -c | awk '{print $2, $1}' | sort -k2,2nr -k1,1n > /app/result.txt
SCRIPT
chmod +x /app/count.sh
