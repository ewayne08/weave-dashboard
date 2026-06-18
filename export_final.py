"""Export Weave sessions — correct nested message structure."""
import json
from datetime import datetime, timezone
import os

sessions = [
    ("Session 1 — Build (June 17, ~103 min)", 
     r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\fd0ebfa7-f7ec-43b6-8e15-932191169150.jsonl.reset.2026-06-18T15-01-40.459Z"),
    ("Session 2 — Deploy & Verify (June 18, ~27 min)", 
     r"C:\Users\EthanWayne\.openclaw\agents\main\sessions\10731009-5a94-40f4-8920-2b622d54f8e8.jsonl"),
]

def format_ts(ts):
    if not ts:
        return "?"
    if isinstance(ts, str):
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            return dt.strftime("%H:%M:%S UTC")
        except:
            return ts
    if isinstance(ts, (int, float)):
        if ts > 1e12:
            ts = ts / 1000
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%H:%M:%S UTC")
    return str(ts)

def extract_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if not isinstance(p, dict):
                continue
            ptype = p.get("type", "")
            if ptype == "text":
                parts.append(p.get("text", ""))
            elif ptype == "toolCall":
                args = json.dumps(p.get("arguments", {}))
                if len(args) > 400:
                    args = args[:400] + "..."
                parts.append(f"\n> **Tool: {p.get('name', '?')}**\n> ```json\n> {args}\n> ```\n")
            elif ptype == "toolResult":
                r = str(p.get("result", p.get("content", "")))
                if len(r) > 600:
                    r = r[:600] + "..."
                parts.append(f"\n> **Result:**\n> ```\n> {r}\n> ```\n")
            elif ptype == "thinking":
                t = p.get("thinking", "")
                if len(t) > 300:
                    t = t[:300] + "..."
                if t:
                    parts.append(f"\n*[Thinking: {t}]*\n")
        return "\n".join(parts)
    return str(content)[:500]

for title, path in sessions:
    slug = "session1" if "fd0eb" in path else "session2"
    out_path = f"weave-{slug}-transcript.md"
    
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    
    msg_count = 0
    with open(out_path, "w", encoding="utf-8") as out:
        out.write(f"# {title}\n\n---\n\n")
        
        for line in lines:
            try:
                entry = json.loads(line.strip())
            except:
                continue
            
            if entry.get("type") != "message":
                continue
            
            # Content could be at top level or nested under "message"
            msg = entry.get("message", entry)
            role = msg.get("role", entry.get("role", "?"))
            content = msg.get("content", entry.get("content", ""))
            ts = entry.get("timestamp", msg.get("timestamp", ""))
            
            text = extract_text(content)
            if not text or not text.strip():
                continue
            
            # Skip system messages (bootstrap)
            if role == "system":
                continue
            
            msg_count += 1
            label = "🧑 USER" if role == "user" else "🤖 ASSISTANT" if role == "assistant" else role.upper()
            time_str = format_ts(ts)
            
            out.write(f"### [{time_str}] {label}\n\n")
            # Truncate very long messages
            if len(text) > 4000:
                text = text[:4000] + "\n\n*[truncated]*"
            out.write(f"{text}\n\n---\n\n")
        
        out.write(f"\n*{msg_count} messages exported*\n")
    
    fsize = os.path.getsize(out_path)
    print(f"Exported: {out_path} ({msg_count} messages, {fsize:,} bytes)")
