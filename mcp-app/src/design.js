// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

/**
 * An index definition as the view shows it, read from the RDF that the index-config
 * library's export-definition tool returns.
 */
import { Parser } from 'n3';

const RDF = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#';
const SH = 'http://www.w3.org/ns/shacl#';
const TEXT = 'http://jena.apache.org/text#';
const IDX = 'urn:jena:lucene:index#';

/** @typedef {{ iri: string, inverse: boolean }} Step */

/**
 * A field's occurrence on a shape. `path` is 'self' for idx:self, and 'other' for a path the view cannot edit, such as an alternative path.
 * @typedef {{ field: string, path: Step[] | 'self' | 'other' }} Occurrence
 */

/**
 * @typedef {{ iri: string, targetClasses: string[], occurrences: Occurrence[], nested: number, hierarchies: number }} Shape
 * `nested` and `hierarchies` count idx:nested blocks and idx:facetHierarchy values, which are kept and shown as counts, not edited here.
 */

export const FLAGS = /** @type {const} */ (['stored', 'indexed', 'facetable', 'sortable', 'multiValued', 'defaultSearch']);

/**
 * A flag the definition does not state is false, except stored and indexed, which default to true.
 * `args` is the field as put-field arguments, which replace every property of the field; `editable` is false when the
 * field has something those arguments cannot carry, such as an analyzer with settings, so an edit would drop it.
 * @typedef {{ iri: string, name: string, type: string, flags: Record<string, boolean>, args: Record<string, unknown>, editable: boolean }} Field
 */

/** @typedef {{ rule: string, focus: string, detail: string }} Breach */

/**
 * @typedef {{ index: string, indexId?: string, directory?: string, shapes: Shape[], fields: Field[], breaches: Breach[], configTtl: string }} Design
 */

/**
 * @param {string} index the index IRI
 * @param {string} rdf the definition as Turtle or N-Triples
 */
export function designFrom(index, rdf) {
  const quads = new Parser().parse(rdf);
  const out = (s, p) => quads.filter(q => q.subject.equals(s) && q.predicate.value === p).map(q => q.object);
  const one = (s, p) => out(s, p)[0];
  const triples = s => quads.filter(q => q.subject.equals(s));
  const node = (iri) => quads.find(q => q.subject.value === iri)?.subject ?? quads.find(q => q.object.value === iri)?.object;

  const list = (head) => {
    const items = [];
    for (let n = head; n && n.value !== `${RDF}nil` && items.length < 1000; n = one(n, `${RDF}rest`)) {
      const first = one(n, `${RDF}first`);
      if (first) items.push(first);
    }
    return items;
  };

  const step = (t) => {
    if (t.termType === 'NamedNode') return { iri: t.value, inverse: false };
    const inv = one(t, `${SH}inversePath`);
    return inv?.termType === 'NamedNode' ? { iri: inv.value, inverse: true } : undefined;
  };

  const pathOf = (p) => {
    const single = step(p);
    if (single) return [single];
    if (one(p, `${RDF}first`)) {
      const steps = list(p).map(step);
      return steps.every(s => !!s) ? steps : 'other';
    }
    return 'other';
  };

  const ix = node(index);
  const shapes = (ix ? list(one(ix, `${TEXT}shapes`)) : []).map(s => ({
    iri: s.value,
    targetClasses: out(s, `${SH}targetClass`).map(t => t.value),
    occurrences: out(s, `${SH}property`).flatMap(p => {
      const field = one(p, `${IDX}field`);
      if (!field) return [];
      if (one(p, `${IDX}self`)?.value === 'true') return [{ field: field.value, path: 'self' }];
      const path = one(p, `${SH}path`);
      return [{ field: field.value, path: path ? pathOf(path) : 'other' }];
    }),
    nested: out(s, `${IDX}nested`).length,
    hierarchies: out(s, `${IDX}facetHierarchy`).length,
  }));

  const fieldIris = [...new Set(shapes.flatMap(s => s.occurrences.map(o => o.field)))];
  const fields = fieldIris.map(iri => fieldFrom(iri, node(iri), triples, one));

  return {
    index,
    indexId: ix ? one(ix, `${TEXT}indexId`)?.value : undefined,
    directory: ix ? one(ix, `${TEXT}directory`)?.value : undefined,
    shapes,
    fields,
  };
}


/** The idx: properties put-field takes, by argument name. */
const BOOLEANS = ['stored', 'indexed', 'facetable', 'sortable', 'multiValued', 'defaultSearch', 'storeLiteralMetadata'];
const ANALYZERS = ['analyzer', 'queryAnalyzer', 'normalizer'];
const PUT_FIELD = new Set(['fieldName', 'fieldType', ...BOOLEANS, ...ANALYZERS].map(k => `${IDX}${k}`));

/**
 * @param {string} iri
 * @param {import('n3').Term | undefined} f
 * @param {(s: import('n3').Term) => import('n3').Quad[]} triples
 * @param {(s: import('n3').Term, p: string) => import('n3').Term | undefined} one
 */
function fieldFrom(iri, f, triples, one) {
  /** @type {Record<string, unknown>} */
  const args = { field: iri };
  let editable = !!f;
  if (f) {
    const name = one(f, `${IDX}fieldName`);
    if (name) args.fieldName = name.value;
    const type = one(f, `${IDX}fieldType`);
    if (type) args.fieldType = type.value;
    for (const k of BOOLEANS) {
      const v = one(f, `${IDX}${k}`);
      if (v) args[k] = v.value === 'true';
    }
    for (const k of ANALYZERS) {
      const a = one(f, `${IDX}${k}`);
      if (!a) continue;
      if (a.termType === 'NamedNode') { args[k] = a.value; continue; }
      const cls = one(a, `${RDF}type`);
      if (cls) args[k] = cls.value;
      // An analyzer node with anything beyond its class would lose it in put-field.
      if (!cls || triples(a).length > 1) editable = false;
    }
    if (triples(f).some(q => q.predicate.value.startsWith(IDX) && !PUT_FIELD.has(q.predicate.value))) editable = false;
  }
  const flags = Object.fromEntries(FLAGS.map(k => [k, typeof args[k] === 'boolean' ? args[k] : k === 'stored' || k === 'indexed']));
  return { iri, name: String(args.fieldName ?? ''), type: String(args.fieldType ?? `${IDX}TextField`), flags, args, editable };
}
