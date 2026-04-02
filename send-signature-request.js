require('dotenv').config();
const docusign = require('docusign-esign');

const {
  DOCUSIGN_INTEGRATION_KEY,
  DOCUSIGN_USER_ID,
  DOCUSIGN_ACCOUNT_ID,
  DOCUSIGN_BASE_URI,
  DOCUSIGN_PRIVATE_KEY,
  DOCUSIGN_SIGNER_EMAIL,
} = process.env;

async function getAccessToken() {
  const apiClient = new docusign.ApiClient();
  apiClient.setBasePath(`${DOCUSIGN_BASE_URI}/restapi`);
  apiClient.setOAuthBasePath('account-d.docusign.com');

  const privateKey = DOCUSIGN_PRIVATE_KEY.replace(/\\n/g, '\n');
  const scopes = ['signature', 'impersonation'];

  const result = await apiClient.requestJWTUserToken(
    DOCUSIGN_INTEGRATION_KEY,
    DOCUSIGN_USER_ID,
    scopes,
    Buffer.from(privateKey),
    3600
  );

  apiClient.addDefaultHeader('Authorization', `Bearer ${result.body.access_token}`);
  return apiClient;
}

async function listTemplates(apiClient) {
  const templatesApi = new docusign.TemplatesApi(apiClient);
  const result = await templatesApi.listTemplates(DOCUSIGN_ACCOUNT_ID);
  return result.envelopeTemplates || [];
}

async function sendWithTemplate(apiClient, templateId, templateName) {
  const envelopesApi = new docusign.EnvelopesApi(apiClient);

  const signerName = DOCUSIGN_SIGNER_EMAIL.split('@')[0];

  const envelopeDefinition = new docusign.EnvelopeDefinition();
  envelopeDefinition.templateId = templateId;
  envelopeDefinition.status = 'sent';

  const signer = docusign.TemplateRole.constructFromObject({
    email: DOCUSIGN_SIGNER_EMAIL,
    name: signerName,
    roleName: 'signer',
  });
  envelopeDefinition.templateRoles = [signer];

  const result = await envelopesApi.createEnvelope(DOCUSIGN_ACCOUNT_ID, {
    envelopeDefinition,
  });

  return result;
}

async function sendWithInlineDocument(apiClient) {
  const envelopesApi = new docusign.EnvelopesApi(apiClient);

  const signerName = DOCUSIGN_SIGNER_EMAIL.split('@')[0];

  // Minimal PDF (base64-encoded single-page PDF with "Sign here" text)
  // Using a simple text document via HTML-to-PDF approach via DocuSign
  const documentHtml = `
    <html><body>
      <h2>Service Agreement</h2>
      <p>By signing below, you agree to the terms of service.</p>
      <p>&nbsp;</p><p>&nbsp;</p><p>&nbsp;</p>
      <p>Signature: _______________________  Date: ___________</p>
    </body></html>
  `;

  const document = docusign.Document.constructFromObject({
    documentBase64: Buffer.from(documentHtml).toString('base64'),
    name: 'Service Agreement',
    fileExtension: 'html',
    documentId: '1',
  });

  const signHere = docusign.SignHere.constructFromObject({
    anchorString: 'Signature:',
    anchorUnits: 'pixels',
    anchorXOffset: '100',
    anchorYOffset: '-10',
  });

  const signer = docusign.Signer.constructFromObject({
    email: DOCUSIGN_SIGNER_EMAIL,
    name: signerName,
    recipientId: '1',
    routingOrder: '1',
    tabs: docusign.Tabs.constructFromObject({ signHereTabs: [signHere] }),
  });

  const envelopeDefinition = docusign.EnvelopeDefinition.constructFromObject({
    emailSubject: 'Please sign: Service Agreement',
    documents: [document],
    recipients: docusign.Recipients.constructFromObject({ signers: [signer] }),
    status: 'sent',
  });

  const result = await envelopesApi.createEnvelope(DOCUSIGN_ACCOUNT_ID, {
    envelopeDefinition,
  });

  return result;
}

async function main() {
  console.log('Authenticating via JWT...');
  const apiClient = await getAccessToken();
  console.log('Authenticated.\n');

  console.log('Fetching templates...');
  const templates = await listTemplates(apiClient);

  let envelopeResult;

  if (templates.length > 0) {
    console.log(`Found ${templates.length} template(s):`);
    templates.forEach((t, i) => {
      console.log(`  [${i + 1}] ${t.name} (ID: ${t.templateId})`);
    });

    const template = templates[0];
    console.log(`\nUsing template: "${template.name}"`);
    console.log('Sending signature request...');
    envelopeResult = await sendWithTemplate(apiClient, template.templateId, template.name);
  } else {
    console.log('No templates found. Creating envelope with inline document...');
    envelopeResult = await sendWithInlineDocument(apiClient);
  }

  console.log('\n--- Envelope created ---');
  console.log(`Envelope ID: ${envelopeResult.envelopeId}`);
  console.log(`Status:      ${envelopeResult.status}`);
  console.log(`URI:         ${envelopeResult.uri}`);
  console.log(`\nSignature request sent to: ${DOCUSIGN_SIGNER_EMAIL}`);
}

main().catch((err) => {
  const body = err.response?.body;
  if (body) {
    console.error('DocuSign API error:', JSON.stringify(body, null, 2));
  } else {
    console.error('Error:', err.message);
  }
  process.exit(1);
});
