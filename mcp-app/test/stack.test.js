// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

/**
 * Against the running compose stack: builds a small birds index through the forwarded tools,
 * shows it, changes a field as the view does, and removes it again. Runs when INDEX_DESIGN_URL
 * is set, as `just test` at the repository root sets it; skipped otherwise.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';

const url = process.env.INDEX_DESIGN_URL;
const B = 'https://example.org/birds/def/', F = 'urn:example:field:stack-test-', I = 'urn:jena:lucene:index#';
const SKOS = 'http://www.w3.org/2004/02/skos/core#';
const INDEX = 'urn:example:index:stack-test', SHAPE = 'urn:example:shape:stack-test-species';

test('designs, shows and edits an index on the stack', { skip: !url && 'INDEX_DESIGN_URL is not set' }, async () => {
  const c = new Client({ name: 'stack-test', version: '0' });
  await c.connect(new StreamableHTTPClientTransport(new URL(url)));
  const call = async (name, args) => {
    const r = await c.callTool({ name, arguments: args });
    assert.ok(!r.isError, `${name}: ${r.content?.[0]?.text}`);
    return r;
  };
  try {
    await call('put-index', { index: INDEX, directory: 'mem', indexId: 'stacktest' });
    await call('add-shape', { index: INDEX, shape: SHAPE, targetClass: `${B}Species` });
    await call('put-field', { field: `${F}name`, fieldName: 'stackTestName', fieldType: `${I}TextField`, defaultSearch: true });
    await call('bind-field', { shape: SHAPE, field: `${F}name`, path1: `${SKOS}prefLabel` });
    await call('put-field', { field: `${F}family`, fieldName: 'stackTestFamily', fieldType: `${I}KeywordField`, facetable: true });
    await call('bind-field', { shape: SHAPE, field: `${F}family`, path1: `${SKOS}broader`, path2: `${SKOS}broader` });

    let d = (await call('show-index-design', { index: INDEX })).structuredContent;
    assert.equal(d.shapes.length, 1);
    assert.equal(d.breaches.length, 0);
    assert.match(d.configTtl, /stacktest/);
    const family = d.fields.find(f => f.name === 'stackTestFamily');
    assert.deepEqual(d.shapes[0].occurrences.find(o => o.field === family.iri).path,
      [{ iri: `${SKOS}broader`, inverse: false }, { iri: `${SKOS}broader`, inverse: false }]);

    // What the view sends when Sort is ticked: the field's whole argument set, changed.
    await call('put-field', { ...family.args, sortable: true });
    d = (await call('show-index-design', { index: INDEX })).structuredContent;
    assert.equal(d.fields.find(f => f.name === 'stackTestFamily').flags.sortable, true);
    assert.equal(d.fields.find(f => f.name === 'stackTestFamily').flags.facetable, true);
  } finally {
    await c.callTool({ name: 'remove-shape', arguments: { shape: SHAPE } }).catch(() => {});
    for (const f of ['name', 'family']) await c.callTool({ name: 'remove-field', arguments: { field: `${F}${f}` } }).catch(() => {});
    await c.close();
  }
});
