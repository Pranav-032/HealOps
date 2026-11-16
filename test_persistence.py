
import requests

r = requests.get('http://localhost:8000/api/v1/execution/history', timeout=5)
h = r.json()
print(f'History count after restart: {len(h)}')
for e in h:
    print(f'  {e["execution_id"]}: {e["status"]} | {e["alert_type"]} | {e["timestamp"]}')
