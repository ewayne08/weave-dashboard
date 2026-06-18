#!/bin/bash
docker exec devresolve_app python3 -c "
import urllib.request
r = urllib.request.urlopen('http://localhost:8000/static/signal.html')
print(r.status)
"
