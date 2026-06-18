"""Export both Weave sessions to readable markdown transcripts."""
import json
from datetime import datetime, timezone

sessions = [
    ("Session 1 — Build (June 17)", r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\fd0ebfa7-f7ec-43b6-8e15-932191169150.trajectory.jsonl"),
    ("Session 2 — Deploy & Verify (June 18)", r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\10731009-5a94-40f4-8920-2b622d54f8e8.trajectory.jsonl"),
]

for title, path in sessions:
    slug = "session1" if "fd0eb" in path else "session2"
    out_path = f"weave-{slug}-transcript.md"
    
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    
    entries = [json.loads(line) for line in lines]
    
    with open(out_path, "w", encoding="utf-8") as out:
        out.write(f"# {title}\n\n")
        
        for entry in entries:
            ts = entry.get("ts", "")
            if isinstance(ts, str) and ts:
                try:
                    dt = datetime.fromisoformat(ts)
                    time_str = dt.strftime("%Y-%m-%d %H:%M:%S %Z")
                except:
                    time_str = ts
            elif isinstance(ts, (int, float)):
                dt = datetime.fromtimestamp(ts/1000, tz=timezone.utc)
                time_str = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
            else:
                time_str = "?"
            
            entry_type = entry.get("type", "unknown")
            source = entry.get("source", "")
            
            if entry_type == "message":
                role = entry.get("role", "unknown")
                content = entry.get("content", "")
                
                if isinstance(content, list):
                    # Extract text parts
                    text_parts = []
                    for part in content:
                        if isinstance(part, dict):
                            if part.get("type") == "text":
                                text_parts.append(part.get("text", ""))
                            elif part.get("type") == "toolCall":
                                text_parts.append(f"[Tool call: {part.get('name', '?')}({json.dumps(part.get('arguments', {}))[:200]})]")
                            elif part.get("type") == "toolResult":
                                result_text = str(part.get("result", part.get("content", "")))[:500]
                                text_parts.append(f"[Tool result: {result_text}]")
                    content = "\n".join(text_parts)
                elif isinstance(content, dict):
                    content = json.dumps(content)[:500]
                
                if content and str(content).strip():
                    out.write(f"### [{time_str}] {role.upper()}\n\n")
                    out.write(f"{str(content)[:2000]}\n\n---\n\n")
            
            elif entry_type == "toolCall":
                name = entry.get("name", "?")
                args = json.dumps(entry.get("arguments", {}))[:300]
                out.write(f"**[{time_str}] TOOL: {name}**\n`{args}`\n\n")
            
            elif entry_type == "toolResult":
                name = entry.get("name", "?")
                result = str(entry.get("result", entry.get("content", "")))[:500]
                out.write(f"**[{time_str}] RESULT: {name}**\n```\n{result}\n```\n\n")
    
    print(f"Exported: {out_path} ({len(entries)} entries)")

# Also copy raw jsonl files
import shutil
for title, path in sessions:
    slug = "session1" if "fd0eb" in path else "session2"
    dest = f"weave-{slug}-raw.jsonl"
    shutil.copy2(path, dest)
    print(f"Raw copy: {dest}")
