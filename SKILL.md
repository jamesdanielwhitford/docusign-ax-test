# DocuSign Integration Skill

A Claude skill for common DocuSign eSignature and Maestro tasks using the REST API.

## Prerequisites

- `DOCUSIGN_ACCESS_TOKEN` — OAuth access token (get from developer.docusign.com)
- `DOCUSIGN_ACCOUNT_ID` — your account ID (shown in the developer dashboard)
- `DOCUSIGN_BASE_URL` — API base URL, e.g. `https://demo.docusign.net/restapi` for sandbox

Set these as environment variables before running any task.

## Task: Send an envelope from a template

```python
import os
import requests

ACCESS_TOKEN = os.environ["DOCUSIGN_ACCESS_TOKEN"]
ACCOUNT_ID = os.environ["DOCUSIGN_ACCOUNT_ID"]
BASE_URL = os.environ["DOCUSIGN_BASE_URL"]

headers = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json",
}

# Step 1: List templates to find your template ID
templates_url = f"{BASE_URL}/v2.1/accounts/{ACCOUNT_ID}/templates"
resp = requests.get(templates_url, headers=headers)
resp.raise_for_status()
templates = resp.json().get("envelopeTemplates", [])
for t in templates:
    print(f"{t['templateId']}  {t['name']}")

# Step 2: Send an envelope from a template
TEMPLATE_ID = "<paste template ID from above>"
SIGNER_NAME = "Test Signer"
SIGNER_EMAIL = "<your email>"
ROLE_NAME = "<role name as defined in the template>"

envelope_url = f"{BASE_URL}/v2.1/accounts/{ACCOUNT_ID}/envelopes"
payload = {
    "templateId": TEMPLATE_ID,
    "templateRoles": [
        {
            "roleName": ROLE_NAME,
            "name": SIGNER_NAME,
            "email": SIGNER_EMAIL,
        }
    ],
    "emailSubject": "Please sign this document",
    "status": "sent",
}
resp = requests.post(envelope_url, headers=headers, json=payload)
resp.raise_for_status()
envelope = resp.json()
envelope_id = envelope["envelopeId"]
print(f"Envelope sent: {envelope_id}  status: {envelope['status']}")

# Step 3: Check status
status_url = f"{BASE_URL}/v2.1/accounts/{ACCOUNT_ID}/envelopes/{envelope_id}"
resp = requests.get(status_url, headers=headers)
resp.raise_for_status()
print(resp.json()["status"])
```

## Task: Trigger a Maestro workflow

```python
import os
import requests

ACCESS_TOKEN = os.environ["DOCUSIGN_ACCESS_TOKEN"]
ACCOUNT_ID = os.environ["DOCUSIGN_ACCOUNT_ID"]
# Maestro uses a different base URL
MAESTRO_URL = f"https://demo.docusign.net/maestro/v1/accounts/{ACCOUNT_ID}"

headers = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json",
}

# Step 1: List workflows
resp = requests.get(f"{MAESTRO_URL}/workflows", headers=headers)
resp.raise_for_status()
workflows = resp.json().get("value", [])
for w in workflows:
    print(f"{w['id']}  {w['name']}  status: {w['status']}")

# Step 2: Get trigger requirements
WORKFLOW_ID = "<paste workflow ID from above>"
resp = requests.get(
    f"{MAESTRO_URL}/workflows/{WORKFLOW_ID}/triggerRequirements",
    headers=headers,
)
resp.raise_for_status()
print(resp.json())

# Step 3: Trigger workflow
payload = {
    "instanceName": "AX test run",
    "triggerInputs": {},  # fill in based on triggerRequirements response
}
resp = requests.post(
    f"{MAESTRO_URL}/workflows/{WORKFLOW_ID}/instances",
    headers=headers,
    json=payload,
)
resp.raise_for_status()
instance = resp.json()
instance_id = instance["instanceId"]
print(f"Workflow triggered: {instance_id}")

# Step 4: Check instance status
resp = requests.get(
    f"{MAESTRO_URL}/workflows/{WORKFLOW_ID}/instances/{instance_id}",
    headers=headers,
)
resp.raise_for_status()
print(resp.json()["status"])
```

## Notes

- All sandbox API calls go to `demo.docusign.net`, not `www.docusign.net`
- Access tokens expire after 8 hours — regenerate from the developer dashboard if you get 401s
- `createEnvelope` requires an existing template. There is no way to upload a file or generate
  document content via the REST API in a single step — you must create the template first
  in the DocuSign web UI.
- Template role names must match exactly what is defined in the template — check the template
  definition if you get a "roleName not found" error
