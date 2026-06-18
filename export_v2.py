"""Export Weave sessions from OpenClaw JSONL session files."""
import json
from datetime import datetime, timezone
import os

sessions = [
    ("Session 1 — Build (June 17)", 
     r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\fd0ebfa7-f7ec-43b6-8e15-932191169150.jsonl.reset.2026-06-18T15-01-40.459Z"),
    ("Session 2 — Deploy & Verify (June 18)", 
     r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\10731009-5a94-40f4-8920-2b622d54f8e8.jsonl"),
]

for title, path in sessions:
    slug = "session1" if "fd0eb" in path else "session2"
    out_path = f"weave-{slug}-transcript.md"
    
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    
    entries = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except:
            pass
    
    with open(out_path, "w", encoding="utf-8") as out:
        out.write(f"# {title}\n\n")
        out.write(f"Total entries: {len(entries)}\n\n---\n\n")
        
        msg_count = 0
        for entry in entries:
            etype = entry.get("type", "")
            
            if etype == "message":
                role = entry.get("role", "?")
                ts = entry.get("timestamp", 0)
                
                if isinstance(ts, (int, float)) and ts > 1000000000000:
                    dt = datetime.fromtimestamp(ts/1000, tz=timezone.utc)
                    time_str = dt.strftime("%H:%M:%S UTC")
                elif isinstance(ts, (int, float)) and ts > 0:
                    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                    time_str = dt.strftime("%H:%M:%S UTC")
                else:
                    time_str = str(ts)
                
                content = entry.get("content", "")
                
                if isinstance(content, str):
                    text = content
                elif isinstance(content, list):
                    parts = []
                    for p in content:
                        if isinstance(p, dict):
                            if p.get("type") == "text":
                                parts.append(p.get("text", ""))
                            elif p.get("type") == "toolCall":
                                args_str = json.dumps(p.get("arguments", {}))
                                if len(args_str) > 300:
                                    args_str = args_str[:300] + "..."
                                parts.append(f"\n> **Tool: {p.get('name', '?')}** `{args_str}`\n")
                            elif p.get("type") == "toolResult":
                                r = str(p.get("result", p.get("content", "")))
                                if len(r) > 500:
                                    r = r[:500] + "..."
                                parts.append(f"\n> Result: ```{r}```\n")
                            elif p.get("type") == "thinking":
                                t = p.get("thinking", "")
                                if t and len(t) > 200:
                                    t = t[:200] + "..."
                                parts.append(f"\n*[Thinking: {t}]*\n")
                    text = "\n".join(parts)
                else:
                    text = str(content)
                
                if text.strip():
                    msg_count += 1
                    label = "🧑 USER" if role == "user" else "🤖 ASSISTANT" if role == "assistant" else role.upper()
                    out.write(f"### [{time_str}] {label}\n\n{text[:3000]}\n\n---\n\n")
            
            elif etype == "toolResponse":
                name = entry.get("name", "?")
                result = str(entry.get("content", entry.get("result", "")))
                if len(result) > 800:
                    result = result[:800] + "..."
                out.write(f"**Tool Result ({name}):**\n```\n{result}\n```\n\n")
        
        out.write(f"\n---\n*{msg_count} messages exported*\n")
    
    fsize = os.path.getsize(out_path)
    print(f"Exported: {out_path} ({msg_count} messages, {fsize:,} bytes)")
