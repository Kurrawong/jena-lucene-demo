// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

/**
 * The MCP server against a stand-in for sqlib's HTTP tool routes, through the SDK's client.
 * Needs mcp-app/kit/ (`just mcp-app-kit`).
 */
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { listen } from '../src/server.js';

const books = readFileSync(new URL('../../index-config/examples/books.export.ttl', import.meta.url), 'utf8');
const schema = (props, required) => ({ requestBody: { content: { 'application/json': { schema: { type: 'object', properties: props, required } } } } });
const OPENAPI = {
  openapi: '3.1.0',
  paths: {
    '/tools/index-config/put-field': { post: { description: 'Create a field', ...schema({ field: { type: 'string' }, fieldName: { type: 'string' }, backendId: { type: 'string' }, data: { type: 'string' } }, ['field', 'fieldName', 'backendId']) } },
    '/tools/index-config/export-definition': { post: { description: 'Export', ...schema({ index: { type: 'string' } }) } },
    '/tools/index-config/check-definition': { post: { description: 'Check', ...schema({ index: { type: 'string' } }) } },
    '/tools/index-config/export-assembler': { post: { description: 'Assembler', ...schema({ index: { type: 'string' }, serviceName: { type: 'string' } }, ['serviceName']) } },
  },
};

/** Calls the stand-in received, as [name, body]. */
const calls = [];
let sqlib, mcp, client;

before(async () => {
  sqlib = createServer(async (req, res) => {
    if (req.url === '/tools/index-config/openapi.json') { res.end(JSON.stringify(OPENAPI)); return; }
    const chunks = [];
    for await (const c of req) chunks.push(c);
    const name = req.url.split('/').pop();
    calls.push([name, JSON.parse(Buffer.concat(chunks).toString() || '{}')]);
    if (name === 'put-field') {
      if (calls.at(-1)[1].fieldName === 'taken') { res.writeHead(409).end(JSON.stringify({ refused: [{ flag: 'nameFree', message: 'fieldName is taken' }] })); return; }
      res.writeHead(204).end(); return;
    }
    if (name === 'export-definition') { res.end(books); return; }
    if (name === 'check-definition') { res.end(JSON.stringify({ head: { vars: ['rule'] }, results: { bindings: [] } })); return; }
    if (name === 'export-assembler') { res.end('<#service> a <http://jena.apache.org/fuseki#Service> .'); return; }
    res.writeHead(404).end();
  });
  await new Promise(r => sqlib.listen(0, r));
  mcp = await listen({ port: 0, sqlibUrl: `http://127.0.0.1:${sqlib.address().port}`, library: 'index-config' });
  client = new Client({ name: 'test', version: '0' });
  await client.connect(new StreamableHTTPClientTransport(new URL(`http://127.0.0.1:${mcp.address().port}/mcp`)));
});

after(async () => { await client?.close(); mcp?.close(); sqlib?.close(); });

test('lists the library\'s tools without the arguments that pick a backend, and the view tool', async () => {
  const { tools } = await client.listTools();
  const put = tools.find(t => t.name === 'put-field');
  assert.deepEqual(Object.keys(put.inputSchema.properties), ['field', 'fieldName']);
  assert.deepEqual(put.inputSchema.required, ['field', 'fieldName']);
  const show = tools.find(t => t.name === 'show-index-design');
  assert.match(show._meta.ui.resourceUri, /^ui:\/\/jena-lucene-demo\/index-design-[0-9a-f]{12}\.html$/);
  assert.equal(show._meta['ui/resourceUri'], show._meta.ui.resourceUri);
});

test('forwards a call, and reports a refusal as an error with sqlib\'s message', async () => {
  const ok = await client.callTool({ name: 'put-field', arguments: { field: 'urn:f', fieldName: 'f', backendId: 'urn:other' } });
  assert.equal(ok.isError, false);
  assert.deepEqual(calls.findLast(c => c[0] === 'put-field')[1], { field: 'urn:f', fieldName: 'f' });
  const refused = await client.callTool({ name: 'put-field', arguments: { field: 'urn:f', fieldName: 'taken' } });
  assert.equal(refused.isError, true);
  assert.equal(refused.structuredContent.statusCode, 409);
  assert.match(refused.content[0].text, /fieldName is taken/);
});

test('shows an index as text and as structured content for the view', async () => {
  const r = await client.callTool({ name: 'show-index-design', arguments: { index: 'urn:index:books' } });
  assert.match(r.content[0].text, /^Index books \(urn:index:books\): 1 shapes, 2 fields, 0 check breaches\./);
  assert.equal(r.structuredContent.shapes[0].iri, 'urn:example:shape:Book');
  assert.equal(r.structuredContent.toolInput.index, 'urn:index:books');
  assert.match(r.structuredContent.configTtl, /fuseki#Service/);
  assert.equal(calls.findLast(c => c[0] === 'export-assembler')[1].serviceName, 'books');
});

test('serves the view under its hashed URI and the stable one, with no placeholder left', async () => {
  const { resources } = await client.listResources();
  const uri = resources[0].uri;
  for (const u of [uri, 'ui://jena-lucene-demo/index-design']) {
    const { contents } = await client.readResource({ uri: u });
    assert.equal(contents[0].mimeType, 'text/html;profile=mcp-app');
    assert.deepEqual(contents[0]._meta.ui.permissions, {});
    assert.doesNotMatch(contents[0].text, /<!--@(kit|view):/);
    assert.match(contents[0].text, /window\.sqlibApp|global\.sqlibApp/);
  }
});

test('answers a browser on this machine with CORS headers, and refuses any other origin', async () => {
  const url = `http://127.0.0.1:${mcp.address().port}/mcp`;
  const pre = await fetch(url, { method: 'OPTIONS', headers: { origin: 'http://localhost:3006' } });
  assert.equal(pre.status, 204);
  assert.equal(pre.headers.get('access-control-allow-origin'), 'http://localhost:3006');
  const other = await fetch(url, { method: 'POST', headers: { origin: 'https://example.com', 'content-type': 'application/json' }, body: '{}' });
  assert.equal(other.status, 403);
});
