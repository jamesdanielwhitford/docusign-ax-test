#!/usr/bin/env python3
"""
DocuSign test: list templates, send a signature request, print envelope ID + status.
Uses JWT auth. Requires .env with DOCUSIGN_* variables.
"""

import os
import sys
from dotenv import load_dotenv
import docusign_esign as docusign
from docusign_esign import EnvelopesApi, TemplatesApi, EnvelopeDefinition, TemplateRole

load_dotenv()

INTEGRATION_KEY = os.environ["DOCUSIGN_INTEGRATION_KEY"]
USER_ID = os.environ["DOCUSIGN_USER_ID"]
ACCOUNT_ID = os.environ["DOCUSIGN_ACCOUNT_ID"]
BASE_URI = os.environ["DOCUSIGN_BASE_URI"]
PRIVATE_KEY = os.environ["DOCUSIGN_PRIVATE_KEY"]
SIGNER_EMAIL = os.environ["DOCUSIGN_SIGNER_EMAIL"]
SIGNER_NAME = os.environ.get("DOCUSIGN_SIGNER_NAME", "Test Signer")

OAUTH_HOST = "account-d.docusign.com"


def get_api_client():
    api_client = docusign.ApiClient(
        host=BASE_URI + "/restapi",
        oauth_host_name=OAUTH_HOST,
    )

    token_response = api_client.request_jwt_user_token(
        client_id=INTEGRATION_KEY,
        user_id=USER_ID,
        oauth_host_name=OAUTH_HOST,
        private_key_bytes=PRIVATE_KEY.encode(),
        expires_in=3600,
        scopes=["signature", "impersonation"],
    )
    # request_jwt_user_token already sets Authorization in default_headers
    return api_client


def list_templates(api_client):
    templates_api = TemplatesApi(api_client)
    result = templates_api.list_templates(ACCOUNT_ID)
    templates = result.envelope_templates or []
    return templates


def send_with_template(api_client, template_id, template_name):
    signer = TemplateRole(
        email=SIGNER_EMAIL,
        name=SIGNER_NAME,
        role_name="signer",
    )

    envelope_definition = EnvelopeDefinition(
        status="sent",
        template_id=template_id,
        template_roles=[signer],
        email_subject=f"Please sign: {template_name}",
    )

    envelopes_api = EnvelopesApi(api_client)
    result = envelopes_api.create_envelope(ACCOUNT_ID, envelope_definition=envelope_definition)
    return result


def send_with_inline_document(api_client):
    """Fallback: send a plain document when no templates exist."""
    from docusign_esign import (
        Document, Signer, SignHere, Tabs, Recipients, CarbonCopy
    )
    import base64

    # Minimal PDF-like content (plain text document)
    document_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]\n/Contents 4 0 R /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>\nendobj\n4 0 obj\n<< /Length 200 >>\nstream\nBT\n/F1 18 Tf\n50 750 Td\n(Service Agreement) Tj\n/F1 12 Tf\n0 -40 Td\n(By signing below, you agree to the terms of service.) Tj\n0 -30 Td\n(This is a test document.) Tj\nET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\n0000000317 00000 n\ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n570\n%%EOF"

    doc_b64 = base64.b64encode(document_content).decode("ascii")

    document = Document(
        document_base64=doc_b64,
        name="Service Agreement",
        file_extension="pdf",
        document_id="1",
    )

    sign_here = SignHere(
        anchor_string="/sig1/",
        anchor_units="pixels",
        anchor_y_offset="10",
        anchor_x_offset="20",
        # Fallback: fixed position if anchor not found
        page_number="1",
        x_position="100",
        y_position="600",
    )

    signer = Signer(
        email=SIGNER_EMAIL,
        name=SIGNER_NAME,
        recipient_id="1",
        routing_order="1",
        tabs=Tabs(sign_here_tabs=[sign_here]),
    )

    envelope_definition = EnvelopeDefinition(
        email_subject="Please sign: Service Agreement (test)",
        documents=[document],
        recipients=Recipients(signers=[signer]),
        status="sent",
    )

    envelopes_api = EnvelopesApi(api_client)
    result = envelopes_api.create_envelope(ACCOUNT_ID, envelope_definition=envelope_definition)
    return result


def main():
    print("Authenticating via JWT...")
    try:
        api_client = get_api_client()
    except Exception as e:
        if "consent_required" in str(e):
            print("\nERROR: consent_required")
            print("You need to grant consent once. Visit this URL in your browser:")
            print(
                f"https://{OAUTH_HOST}/oauth/auth?response_type=code"
                f"&scope=signature%20impersonation"
                f"&client_id={INTEGRATION_KEY}"
                f"&redirect_uri=https://localhost"
            )
            sys.exit(1)
        raise

    print("Authenticated.\n")

    print("Fetching templates...")
    templates = list_templates(api_client)

    if templates:
        print(f"Found {len(templates)} template(s):\n")
        for i, t in enumerate(templates):
            print(f"  [{i+1}] {t.name}  (id: {t.template_id})")

        print(f"\nUsing template: {templates[0].name}")
        result = send_with_template(api_client, templates[0].template_id, templates[0].name)
    else:
        print("No templates found. Sending with an inline document instead.\n")
        result = send_with_inline_document(api_client)

    print("\nEnvelope sent.")
    print(f"  Envelope ID : {result.envelope_id}")
    print(f"  Status      : {result.status}")
    print(f"  URI         : {result.uri}")
    print(f"\nSignature request sent to: {SIGNER_EMAIL}")


if __name__ == "__main__":
    main()
