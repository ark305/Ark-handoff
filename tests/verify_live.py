"""Run only after seeding. Calls the real SDK in a fresh Python process."""
from pathlib import Path
import json
import subprocess
import sys

app = Path(__file__).resolve().parents[1] / "app.py"
result = subprocess.run([sys.executable, str(app), "ask"], check=True, capture_output=True, text=True)
decoder = json.JSONDecoder()
payload = None
for line_no, line in enumerate(result.stdout.splitlines()):
    if line.startswith("{"):
        try:
            obj, _ = decoder.raw_decode("\n".join(result.stdout.splitlines()[line_no:]))
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and "evidence" in obj:
            payload = obj
            break
if not payload:
    raise SystemExit("Live response did not include a JSON handoff.")
assert payload["status"] == "Not ready to launch", payload
assert set(payload["received"]) == {"project photos", "Google Business Profile"}, payload
assert set(payload["needed"]) == {"the priority service areas", "who should receive website quote requests"}, payload
assert set(payload["evidence"]) == {"client-chat.md", "launch-notes.md"}, payload
assert payload["graph_context"], payload
assert "photos" not in payload["draft"], payload
print("PASS: graph context, two cited sources and the right follow-up after a fresh process.")
