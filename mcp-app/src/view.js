// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

/**
 * The index-design View: one HTML document with its CSS and JS inlined, because an MCP
 * Apps host gives a View no network access (SEP-1865's default CSP). The bridge and base
 * styles are sqlib's (packages/mcp-app/src/kit), copied into ../kit by `just mcp-app-kit`.
 */
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

export const VIEW_URI = 'ui://jena-lucene-demo/index-design';
export const MIME_TYPE = 'text/html;profile=mcp-app';

/**
 * The _meta.ui a View carries. Every allowlist is empty: the View reads and writes only
 * through the host bridge. `permissions` is a map; an empty one grants nothing.
 */
export const VIEW_META = {
  ui: {
    csp: { connectDomains: [], resourceDomains: [], frameDomains: [], baseUriDomains: [] },
    permissions: {},
    prefersBorder: true,
  },
};

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

/** The assembled View. Throws when a kit file is missing, so a server without the kit fails at start, not in a chat. */
export function renderView() {
  const html = read('../view/index-design.html')
    .replace('<!--@kit:css-->', () => `<style>\n${read('../kit/base.css')}\n${read('../view/index-design.css')}</style>`)
    .replace('<!--@kit:bridge-->', () => `<script>\n${read('../kit/bridge.js')}</script>`)
    .replace('<!--@view:script-->', () => `<script>\n${read('../view/index-design.js').replace(/<\/script/gi, '<\\/script')}</script>`);
  if (/<!--@(kit|view):/.test(html)) throw new Error('The index-design view has an unresolved placeholder');
  return html;
}

let canonical;

/**
 * The URI the View is published under: the stable URI with a hash of the document, so a
 * host that caches resources by URI fetches the View again after any change to it.
 */
export function viewUri() {
  canonical ??= `${VIEW_URI}-${createHash('sha256').update(renderView()).digest('hex').slice(0, 12)}.html`;
  return canonical;
}

/** Whether a requested URI is this View: the stable URI, or it with any hash and .html, as hosts remember it. */
export const isViewUri = uri => typeof uri === 'string' && uri.replace(/\/+$/, '').replace(/\.html$/i, '').replace(/-[0-9a-f]{6,64}$/i, '') === VIEW_URI;
