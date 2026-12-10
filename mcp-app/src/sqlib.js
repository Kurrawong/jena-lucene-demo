// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

/**
 * The index-config tools as sqlib publishes them over HTTP: read from its OpenAPI
 * document, and called at /tools/{library}/{name}.
 */
import { designFrom } from './design.js';

/** Arguments that pick where a tool runs. This server always runs on sqlib's own store, which the view reads. */
const HIDDEN = new Set(['backendId', 'data', 'format']);

/**
 * @typedef {{ name: string, description: string, inputSchema: object }} ForwardedTool
 */

/**
 * The library's tools, each with its POST body schema as the MCP input schema.
 * @param {string} base sqlib's base URL, such as http://sqlib:3000
 * @param {string} library the library slug, such as index-config
 * @returns {Promise<ForwardedTool[]>}
 */
export async function loadTools(base, library) {
  const res = await fetch(`${base}/tools/${library}/openapi.json`);
  if (!res.ok) throw new Error(`sqlib answered ${res.status} for the ${library} tools`);
  const doc = await res.json();
  const prefix = `/tools/${library}/`;
  return Object.entries(doc.paths ?? {})
    .filter(([path, ops]) => path.startsWith(prefix) && ops.post)
    .map(([path, ops]) => {
      const op = ops.post;
      const schema = op.requestBody?.content?.['application/json']?.schema ?? { type: 'object', properties: {} };
      const properties = Object.fromEntries(Object.entries(schema.properties ?? {}).filter(([k]) => !HIDDEN.has(k)));
      const required = (schema.required ?? []).filter(k => !HIDDEN.has(k));
      return {
        name: path.slice(prefix.length),
        description: op.description || op.summary || '',
        inputSchema: { type: 'object', properties, ...(required.length ? { required } : {}) },
      };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
}

/**
 * @typedef {{ ok: boolean, status: number, text: string }} ToolAnswer
 */

/**
 * Calls one tool. An update answers 204 when it ran and 409, with the refusals, when its checks refused it.
 * @param {string} base
 * @param {string} library
 * @param {string} name
 * @param {Record<string, unknown>} args
 * @param {string} [accept]
 * @returns {Promise<ToolAnswer>}
 */
export async function callTool(base, library, name, args, accept = 'application/n-triples, application/sparql-results+json;q=0.9, application/json;q=0.8') {
  const body = Object.fromEntries(Object.entries(args ?? {}).filter(([k]) => !HIDDEN.has(k)));
  const res = await fetch(`${base}/tools/${library}/${encodeURIComponent(name)}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', accept },
    body: JSON.stringify(body),
  });
  const text = res.status === 204 ? 'Done.' : await res.text();
  return { ok: res.ok, status: res.status, text };
}

/**
 * The definition of one index as the view shows it: shapes, fields, check breaches and the whole config.ttl.
 * @param {string} base
 * @param {string} library
 * @param {string} index the index IRI
 * @returns {Promise<import('./design.js').Design>}
 */
export async function readDesign(base, library, index) {
  const [def, checks] = await Promise.all([
    callTool(base, library, 'export-definition', { index }, 'application/n-triples'),
    callTool(base, library, 'check-definition', { index }, 'application/sparql-results+json'),
  ]);
  if (!def.ok) throw new Error(`export-definition: ${def.status} ${def.text}`);
  const design = designFrom(index, def.text);
  const breaches = checks.ok
    ? (JSON.parse(checks.text).results?.bindings ?? []).map(b => ({ rule: b.rule?.value ?? '', focus: b.focus?.value ?? '', detail: b.detail?.value ?? '' }))
    : [];
  const ttl = await callTool(base, library, 'export-assembler', { index, serviceName: design.indexId || 'index' }, 'text/turtle');
  return { ...design, breaches, configTtl: ttl.ok ? ttl.text : '' };
}
