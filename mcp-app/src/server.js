// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

/**
 * An MCP server for designing a Jena text index in a chat. It publishes sqlib's
 * index-config tools under their own names, forwarding each call to sqlib, and adds
 * show-index-design, whose result an MCP Apps host renders as an editable View.
 *
 * Settings: SQLIB_URL (default http://sqlib:3000), LIBRARY (default index-config),
 * PORT (default 3000). MCP is at POST /mcp, stateless; GET /health answers 200.
 */
import { createServer } from 'node:http';
import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import {
  CallToolRequestSchema, ListResourcesRequestSchema, ListToolsRequestSchema, ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { callTool, loadTools, readDesign } from './sqlib.js';
import { MIME_TYPE, VIEW_META, isViewUri, renderView, viewUri } from './view.js';

export const SHOW = 'show-index-design';

/** Origins a browser may call from: this machine only. MCP clients that are not browsers send no Origin. */
const LOCAL_ORIGIN = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/;

/**
 * @param {{ sqlibUrl: string, library: string }} settings
 */
export function mcpServer({ sqlibUrl, library }) {
  /** @type {Promise<import('./sqlib.js').ForwardedTool[]> | undefined} */
  let forwarded;
  // Read sqlib's tool list once it answers; a failed read is retried on the next listing.
  const tools = () => (forwarded ??= loadTools(sqlibUrl, library).catch(e => { forwarded = undefined; throw e; }));

  const showTool = () => ({
    name: SHOW,
    title: 'Show index design',
    description: 'Shows an index definition from the index-config tools: its shapes, the fields and paths that feed them, '
      + 'the check results and the whole config.ttl. In a client that renders MCP Apps the user can edit fields and bindings in it. '
      + 'Call it after building or changing an index, with the index IRI given to put-index.',
    inputSchema: {
      type: 'object',
      properties: { index: { type: 'string', format: 'iri', description: 'The index IRI, as given to put-index' } },
      required: ['index'],
    },
    // Published whatever the client advertises: a host that ignores _meta still gets the text.
    _meta: { ui: { resourceUri: viewUri(), visibility: ['model', 'app'] }, 'ui/resourceUri': viewUri() },
  });

  const server = new Server({ name: 'index-design', version: '0.1.0' }, { capabilities: { tools: {}, resources: {} } });

  server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools: [...await tools(), showTool()] }));

  server.setRequestHandler(CallToolRequestSchema, async req => {
    const { name, arguments: args = {} } = req.params;
    if (name === SHOW) {
      const index = String(args.index ?? '');
      if (!index) return { isError: true, content: [{ type: 'text', text: 'Give the index IRI.' }] };
      const design = await readDesign(sqlibUrl, library, index);
      return {
        content: [{ type: 'text', text: summary(design) }],
        structuredContent: { ...design, toolInput: { index } },
      };
    }
    if (!(await tools()).some(t => t.name === name)) return { isError: true, content: [{ type: 'text', text: `No tool named ${name}.` }] };
    const answer = await callTool(sqlibUrl, library, name, args);
    return {
      isError: !answer.ok,
      content: [{ type: 'text', text: answer.text }],
      structuredContent: { statusCode: answer.status, body: answer.text },
    };
  });

  server.setRequestHandler(ListResourcesRequestSchema, async () => ({
    resources: [{ uri: viewUri(), name: 'Index design', mimeType: MIME_TYPE, _meta: VIEW_META }],
  }));

  server.setRequestHandler(ReadResourceRequestSchema, async req => {
    if (!isViewUri(req.params.uri)) throw new Error(`No resource ${req.params.uri}`);
    return { contents: [{ uri: req.params.uri, mimeType: MIME_TYPE, text: renderView(), _meta: VIEW_META }] };
  });

  return server;
}

/** The result as text, for the model and for hosts without MCP Apps. */
export function summary(d) {
  const name = iri => d.fields.find(f => f.iri === iri)?.name || iri;
  const path = p => (p === 'self' ? 'the focus node' : p === 'other' ? 'a path this view does not edit' : p.map(s => (s.inverse ? '^' : '') + s.iri).join(' / '));
  const lines = [`Index ${d.indexId ?? d.index} (${d.index}): ${d.shapes.length} shapes, ${d.fields.length} fields, ${d.breaches.length} check breaches.`];
  for (const s of d.shapes) {
    lines.push(`Shape ${s.iri} for ${s.targetClasses.join(', ')}${s.nested ? `, ${s.nested} nested blocks` : ''}:`);
    for (const o of s.occurrences) lines.push(`  ${name(o.field)} from ${path(o.path)}`);
  }
  for (const b of d.breaches) lines.push(`Breach ${b.rule} on ${b.focus}: ${b.detail}`);
  return lines.join('\n');
}

/**
 * @param {{ port: number, sqlibUrl: string, library: string }} settings
 */
export function listen({ port, sqlibUrl, library }) {
  renderView(); // fail at start when the kit is missing
  const http = createServer(async (req, res) => {
    // A browser host on this machine, such as sqlib's MCP Apps harness, may call; no other origin may.
    const origin = req.headers.origin;
    if (origin && LOCAL_ORIGIN.test(origin)) {
      res.setHeader('access-control-allow-origin', origin);
      res.setHeader('access-control-allow-headers', 'content-type, accept, mcp-session-id, mcp-protocol-version');
      res.setHeader('access-control-expose-headers', 'mcp-session-id');
      res.setHeader('vary', 'origin');
    } else if (origin) { res.writeHead(403).end('Origin not allowed'); return; }
    if (req.method === 'OPTIONS') { res.writeHead(204, { 'access-control-allow-methods': 'POST, GET' }).end(); return; }
    if (req.method === 'GET' && req.url === '/health') { res.writeHead(200).end('ok'); return; }
    if (req.url?.split('?')[0] !== '/mcp') { res.writeHead(404).end(); return; }
    if (req.method !== 'POST') { res.writeHead(405, { allow: 'POST' }).end(); return; }
    const chunks = [];
    for await (const c of req) chunks.push(c);
    let body;
    try { body = JSON.parse(Buffer.concat(chunks).toString('utf8') || 'null'); } catch { res.writeHead(400).end('Invalid JSON'); return; }
    // Stateless: one server and transport per request.
    const server = mcpServer({ sqlibUrl, library });
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
    res.on('close', () => { void transport.close(); void server.close(); });
    try {
      await server.connect(transport);
      await transport.handleRequest(req, res, body);
    } catch (e) {
      if (!res.headersSent) res.writeHead(500).end(String(e?.message ?? e));
    }
  });
  return new Promise(resolve => http.listen(port, () => resolve(http)));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const settings = {
    port: Number(process.env.PORT ?? 3000),
    sqlibUrl: (process.env.SQLIB_URL ?? 'http://sqlib:3000').replace(/\/+$/, ''),
    library: process.env.LIBRARY ?? 'index-config',
  };
  const http = await listen(settings);
  console.log(`index-design MCP on :${http.address().port}/mcp, tools from ${settings.sqlibUrl}/tools/${settings.library}`);
}
