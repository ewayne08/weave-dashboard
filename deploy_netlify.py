"""Deploy to Netlify using their API (no auth needed for first deploy)."""
import requests
import zipfile
import io
import os
import hashlib
import json

# Create a zip of the site
print("Creating deploy zip...")
buf = io.BytesIO()
with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
    zf.write("index.html", "index.html")

buf.seek(0)
zip_bytes = buf.read()
print(f"  Zip size: {len(zip_bytes)} bytes")

# Deploy to Netlify (anonymous deploy - no auth needed!)
print("Deploying to Netlify...")
r = requests.post(
    "https://api.netlify.com/api/v1/sites",
    headers={"Content-Type": "application/zip"},
    data=zip_bytes,
    timeout=60
)

if r.status_code in (200, 201):
    data = r.json()
    url = data.get("ssl_url") or data.get("url")
    site_id = data.get("id")
    print(f"\nDeployed successfully!")
    print(f"  URL: {url}")
    print(f"  Site ID: {site_id}")
    print(f"  Admin: https://app.netlify.com/sites/{data.get('subdomain')}")
    
    # Save deploy info
    with open("deploy_info.json", "w") as f:
        json.dump({"url": url, "site_id": site_id, "subdomain": data.get("subdomain")}, f, indent=2)
else:
    print(f"Deploy failed: {r.status_code}")
    print(r.text[:500])
