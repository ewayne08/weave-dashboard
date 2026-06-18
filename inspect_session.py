import json

path = r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\fd0ebfa7-f7ec-43b6-8e15-932191169150.jsonl.reset.2026-06-18T15-01-40.459Z"
with open(path, encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

for i, line in enumerate(lines[:15]):
    d = json.loads(line.strip())
    if d.get("type") == "message":
        role = d.get("role", "?")
        c = d.get("content", "")
        if isinstance(c, str):
            preview = c[:120]
        elif isinstance(c, list):
            preview = f"{len(c)} parts: {[p.get('type') for p in c[:4]]}"
        else:
            preview = str(type(c))
        print(f"Line {i}: role={role}, content={preview}")
