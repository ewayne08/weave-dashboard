import json
from datetime import datetime, timezone

sessions = [
    ("Previous (build)", r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\fd0ebfa7-f7ec-43b6-8e15-932191169150.trajectory.jsonl"),
    ("Current (deploy)", r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\10731009-5a94-40f4-8920-2b622d54f8e8.trajectory.jsonl"),
]

total_mins = 0
for label, path in sessions:
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    first = json.loads(lines[0])
    last = json.loads(lines[-1])
    t1 = first.get("ts")
    t2 = last.get("ts")
    
    # ts might be ISO string or epoch ms
    if isinstance(t1, str):
        d1 = datetime.fromisoformat(t1)
        d2 = datetime.fromisoformat(t2)
        mins = (d2 - d1).total_seconds() / 60
    else:
        d1 = datetime.fromtimestamp(t1/1000, tz=timezone.utc)
        d2 = datetime.fromtimestamp(t2/1000, tz=timezone.utc)
        mins = (t2 - t1) / 60000
    
    print(f"{label}:")
    print(f"  Start: {d1}")
    print(f"  End:   {d2}")
    print(f"  Duration: {mins:.1f} minutes")
    print(f"  Messages: {len(lines)} entries")
    total_mins += mins
    print()

print(f"TOTAL BUILD TIME: {total_mins:.0f} minutes")
