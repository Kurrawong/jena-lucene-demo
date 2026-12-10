// Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0

import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { designFrom } from '../src/design.js';

const books = readFileSync(new URL('../../index-config/examples/books.export.ttl', import.meta.url), 'utf8');

test('reads the index, its shape, both fields and their paths', () => {
  const d = designFrom('urn:index:books', books);
  assert.equal(d.indexId, 'books');
  assert.equal(d.shapes.length, 1);
  const shape = d.shapes[0];
  assert.equal(shape.iri, 'urn:example:shape:Book');
  assert.deepEqual(shape.targetClasses, ['http://example.org/Book']);
  const byField = Object.fromEntries(shape.occurrences.map(o => [o.field, o.path]));
  assert.deepEqual(byField['urn:jena:lucene:field#title'], [{ iri: 'http://www.w3.org/2000/01/rdf-schema#label', inverse: false }]);
  assert.deepEqual(byField['urn:jena:lucene:field#authorName'], [
    { iri: 'http://example.org/author', inverse: false },
    { iri: 'http://example.org/name', inverse: false },
  ]);
  const author = d.fields.find(f => f.iri === 'urn:jena:lucene:field#authorName');
  assert.equal(author?.name, 'authorName');
  assert.equal(author?.type, 'urn:jena:lucene:index#KeywordField');
  assert.equal(author?.flags.facetable, true);
  assert.equal(author?.flags.multiValued, true);
  assert.equal(author?.flags.sortable, false);
});

test('marks a path the view cannot edit, and counts nested blocks', () => {
  const ttl = `
    PREFIX sh: <http://www.w3.org/ns/shacl#>  PREFIX idx: <urn:jena:lucene:index#>  PREFIX text: <http://jena.apache.org/text#>
    <urn:i> a text:TextIndexShacl ; text:shapes ( <urn:s> ) .
    <urn:s> sh:targetClass <urn:C> ;
      sh:property [ idx:field <urn:f> ; sh:path [ sh:alternativePath ( <urn:p> <urn:q> ) ] ] ;
      sh:property [ idx:field <urn:g> ; idx:self true ] ;
      idx:nested [ idx:joinPath <urn:r> ] .
    <urn:f> idx:fieldName "f" .  <urn:g> idx:fieldName "g" .`;
  const s = designFrom('urn:i', ttl).shapes[0];
  const f = s.occurrences.find(o => o.field === 'urn:f');
  const g = s.occurrences.find(o => o.field === 'urn:g');
  assert.equal(f?.path, 'other');
  assert.equal(g?.path, 'self');
  assert.equal(s.nested, 1);
});

test('gives each field the whole put-field argument set, and marks what put-field cannot express', () => {
  const ttl = `
    PREFIX sh: <http://www.w3.org/ns/shacl#>  PREFIX idx: <urn:jena:lucene:index#>  PREFIX text: <http://jena.apache.org/text#>
    PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
    <urn:i> a text:TextIndexShacl ; text:shapes ( <urn:s> ) .
    <urn:s> sh:targetClass <urn:C> ;
      sh:property [ idx:field <urn:plain> ; sh:path <urn:p> ] ;
      sh:property [ idx:field <urn:ngram> ; sh:path <urn:p> ] ;
      sh:property [ idx:field <urn:sorted> ; sh:path <urn:p> ] .
    <urn:plain> idx:fieldName "plain" ; idx:fieldType idx:KeywordField ; idx:facetable true ; idx:stored false ;
      idx:normalizer [ a text:LowerCaseKeywordAnalyzer ] .
    <urn:ngram> idx:fieldName "ngram" ; idx:fieldType idx:TextField ; idx:analyzer [ a text:EdgeNGramAnalyzer ; text:tokenized true ] .
    <urn:sorted> idx:fieldName "sorted" ; idx:sortable true ; idx:boost "2"^^xsd:decimal .`;
  const fields = Object.fromEntries(designFrom('urn:i', ttl).fields.map(f => [f.name, f]));
  assert.deepEqual(fields.plain.args, {
    field: 'urn:plain', fieldName: 'plain', fieldType: 'urn:jena:lucene:index#KeywordField',
    facetable: true, stored: false, normalizer: 'http://jena.apache.org/text#LowerCaseKeywordAnalyzer',
  });
  assert.equal(fields.plain.editable, true);
  assert.equal(fields.ngram.editable, false, 'an analyzer with settings would lose them');
  assert.equal(fields.sorted.editable, false, 'a property put-field does not take would be dropped');
});
