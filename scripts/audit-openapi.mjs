import { readFile } from "node:fs/promises";
const documentUrl =
  process.env.OPENAPI_URL ?? "http://127.0.0.1:4000/docs-json";
const document = await fetch(documentUrl).then((response) => {
  if (!response.ok) throw new Error(`OpenAPI returned HTTP ${response.status}`);
  return response.json();
});

const methods = ["get", "post", "put", "patch", "delete"];
const operations = [];
for (const [path, item] of Object.entries(document.paths)) {
  for (const method of methods) {
    if (item[method])
      operations.push({ path, method, operation: item[method] });
  }
}

const baselineOperations = new Set(
  JSON.parse(
    await readFile(
      new URL("./openapi-operations.json", import.meta.url),
      "utf8",
    ),
  ),
);
const actualOperations = new Set(
  operations.map(({ method, path }) => `${method.toUpperCase()} ${path}`),
);
const removedOperations = [...baselineOperations].filter(
  (label) => !actualOperations.has(label),
);
const addedOperations = operations
  .map(({ method, path }) => `${method.toUpperCase()} ${path}`)
  .filter((operation) => !baselineOperations.has(operation))
  .sort();
const addedPaths = [...new Set(addedOperations.map(stripMethod))].sort();

const emptySchemas = [];
for (const [name, schema] of Object.entries(
  document.components?.schemas ?? {},
)) {
  // These commands explicitly accept only {}, unlike a missing schema.
  const strictEmptyCommand =
    ["EmptyCommand", "EmptyOperationCommand"].includes(name) &&
    schema.type === "object" &&
    schema.additionalProperties === false &&
    schema.properties &&
    !Object.keys(schema.properties).length;
  const meaningful = Boolean(
    strictEmptyCommand ||
    schema.$ref ||
    schema.oneOf ||
    schema.anyOf ||
    schema.allOf ||
    schema.enum ||
    schema.const ||
    schema.items ||
    (schema.properties && Object.keys(schema.properties).length > 0) ||
    schema.additionalProperties ||
    schema.type !== "object",
  );
  if (!meaningful) emptySchemas.push(name);
}

// Actions whose controllers use only route parameters, headers or session data.
const noBodyOperations = new Set([
  "POST /api/v1/documents/{documentId}/downloads",
  "POST /api/v1/signature-signing-sessions/{envelopeId}",
  "POST /api/v1/team-invitations/{token}/accept",
  "POST /api/v1/team-invitations/{token}/decline",
  "POST /api/v1/workspaces/{workspaceId}/billing/portal",
  "POST /api/v1/workspaces/{workspaceId}/check-in/credentials/{credentialId}/revoke",
  "POST /api/v1/workspaces/{workspaceId}/check-in/credentials/{credentialId}/rotate",
  "POST /api/v1/workspaces/{workspaceId}/check-in/devices/{deviceId}/revoke",
  "POST /api/v1/workspaces/{workspaceId}/event-day/announcements/{announcementId}/cancel",
  "POST /api/v1/workspaces/{workspaceId}/event-day/announcements/{announcementId}/publish",
  "POST /api/v1/workspaces/{workspaceId}/event-day/plans/{planId}/complete",
  "POST /api/v1/workspaces/{workspaceId}/event-day/plans/{planId}/go-live",
  "POST /api/v1/workspaces/{workspaceId}/event-day/plans/{planId}/pause",
  "POST /api/v1/workspaces/{workspaceId}/event-day/plans/{planId}/publish",
  "POST /api/v1/workspaces/{workspaceId}/galleries/{galleryId}/publish",
  "POST /api/v1/workspaces/{workspaceId}/galleries/{galleryId}/unpublish",
  "POST /api/v1/workspaces/{workspaceId}/guest-imports/{importId}/commit",
  "POST /api/v1/workspaces/{workspaceId}/invitation-site/preflight",
  "POST /api/v1/workspaces/{workspaceId}/invitation-site/publish",
  "POST /api/v1/workspaces/{workspaceId}/invitation-site/unpublish",
  "POST /api/v1/workspaces/{workspaceId}/invitation-site/versions/{versionId}/restore",
  "POST /api/v1/workspaces/{workspaceId}/notifications/mark-all-read",
  "POST /api/v1/workspaces/{workspaceId}/onboarding/complete",
  "POST /api/v1/workspaces/{workspaceId}/payment-checkouts/{checkoutId}/expire",
  "POST /api/v1/workspaces/{workspaceId}/risk-detections",
  "POST /api/v1/workspaces/{workspaceId}/rsvp-form/publish",
  "POST /api/v1/workspaces/{workspaceId}/signature-envelopes/{envelopeId}/send",
  "POST /api/v1/workspaces/{workspaceId}/signature-envelopes/{envelopeId}/signing-session",
  "POST /api/v1/workspaces/{workspaceId}/team-invitations/{invitationId}/resend",
  "POST /api/v1/workspaces/{workspaceId}/wedding-day/announcements/{announcementId}/cancel",
  "POST /api/v1/workspaces/{workspaceId}/wedding-day/announcements/{announcementId}/publish",
  "POST /api/v1/workspaces/{workspaceId}/wedding-day/plans/{planId}/complete",
  "POST /api/v1/workspaces/{workspaceId}/wedding-day/plans/{planId}/go-live",
  "POST /api/v1/workspaces/{workspaceId}/wedding-day/plans/{planId}/pause",
  "POST /api/v1/workspaces/{workspaceId}/wedding-day/plans/{planId}/publish",
]);
const missingContracts = [];
function checkReferences(value) {
  if (!value || typeof value !== "object") return;
  if (
    typeof value.$ref === "string" &&
    value.$ref.startsWith("#/components/schemas/")
  ) {
    const name = value.$ref.split("/")[3];
    if (!Object.hasOwn(document.components.schemas, name))
      missingContracts.push(value.$ref);
  }
  for (const item of Object.values(value)) checkReferences(item);
}
checkReferences(document);
for (const { path, method, operation } of operations) {
  const label = `${method.toUpperCase()} ${path}`;
  const parameters = [
    ...(document.paths[path].parameters ?? []),
    ...(operation.parameters ?? []),
  ];
  for (const parameter of parameters) {
    if (!parameter.schema && !parameter.content)
      missingContracts.push(`${label} parameter:${parameter.name}`);
  }
  if (
    ["post", "put", "patch"].includes(method) &&
    !noBodyOperations.has(label) &&
    !operation.requestBody?.$ref &&
    !Object.values(operation.requestBody?.content ?? {}).some(
      (media) => media.schema,
    )
  )
    missingContracts.push(`${label} requestBody`);
  for (const [status, response] of Object.entries(operation.responses ?? {})) {
    if (status === "204" || status === "304") continue;
    if (
      !response.content ||
      !Object.values(response.content).some((media) => media.schema)
    )
      missingContracts.push(`${label} response:${status}`);
  }
  if (
    !Object.keys(operation.responses ?? {}).some(
      (status) => Number(status) >= 400,
    )
  )
    missingContracts.push(`${label} error-response`);
}

const result = {
  documentUrl,
  paths: Object.keys(document.paths).length,
  operations: operations.length,
  schemas: Object.keys(document.components?.schemas ?? {}).length,
  baselinePaths: new Set([...baselineOperations].map(stripMethod)).size,
  baselineOperations: baselineOperations.size,
  removedOperations,
  addedPaths,
  addedOperations,
  emptySchemas,
  missingContracts,
};
console.log(JSON.stringify(result, null, 2));
if (
  !baselineOperations.size ||
  removedOperations.length > 0 ||
  addedOperations.length > 0 ||
  emptySchemas.length > 0 ||
  missingContracts.length > 0
)
  process.exitCode = 1;

function stripMethod(operation) {
  return operation.slice(operation.indexOf(" ") + 1);
}
