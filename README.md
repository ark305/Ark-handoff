# ARK Handoff

**Track 5: Company Brain.** A handoff assistant for small website teams. It recalls what the customer already sent, identifies the remaining launch blockers, and prepares an unsent follow-up, with expandable source excerpts.

## Run locally

Use Python 3.11 or 3.12. The first install and seed download dependencies and small local models; run this before the live demo. Hotdata is not required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py seed
```

On CPU-only Linux, installing PyTorch from its official CPU index **before** installing requirements avoids unnecessary CUDA packages. If you already have a Cognee-supported LLM provider, it can be configured via environment variables; never commit a key. The default embedding model is the compact English BGE Small. If you run behind a SOCKS proxy, install the optional Python package `socksio`. This prototype uses fictional data only.

Then open a **new terminal** in the same directory and run **only** the ask command:

```bash
source .venv/bin/activate
python app.py ask "Can we launch, and what should I ask the client for?"
```

Or run `python app.py serve` and open **http://127.0.0.1:8765**. Click **Ask project memory**. Shut down and restart the server without seeding again to show storage across process starts. The **Start fresh** button only clears the UI, not the stored project.

## What the demo should show

1. `data/client-chat.md` records two assets already received; `data/launch-notes.md` records two open launch requirements. Cognee builds and persists the graph/vector store in dataset `ark_handoff_demo`; a restart uses the same `.ark-memory/` directory.
2. Each request fetches relationship context from the Cognee graph, then retrieves exact source passages from the same dataset for citations. Without graph context or both sources, it does not draft. The ask path does not open the seed files, accept chat history, or use canned answers. The local extractor is limited to recognizable Received/Needed lines in source-backed records.
3. The demo reports that the project photos and Google Business Profile are already in, and asks only for priority service areas and the quote recipient. Expand the two retrieved excerpts to verify. No message is sent.
4. To show the memory dependency without deleting it, run `ARK_MEMORY_DIR="$(mktemp -d)" python app.py ask`. An empty store cannot draft the follow-up. Restore the normal directory by running the command without that override.

## Build decision / Entire

The build decision is to replace a generic client intake checklist with two source-backed lists, and refuse to draft when either source is missing. In the judge demo, open a **real tracked checkpoint** for this decision. Installing hooks does not retroactively track a session. A checkpoint ID, repository mirror, and push must be verified before using this for a judged submission. Do not claim an ID you cannot open.

In a supported Codex session with approved Entire hooks, inspect and push only the fictional build's checkpoints:

```bash
entire status
entire checkpoint list
entire checkpoint explain <id> --full
entire checkpoint list --outgoing
```

Keep API keys, real clients, emails and private transcripts out of the submission. This single-project demo binds only to localhost; don't expose it as-is on a public server.

## Tests

`python -m unittest discover -s tests -v` tests the source checks, deduplication and refusal to guess with a simulated SDK response. They do **not** replace the separate live seed/restart test above.
