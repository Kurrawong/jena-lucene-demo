/**
 * The index-design View. It shows the result of show-index-design and edits a field's
 * type and flags (put-field) or removes a binding (unbind-field) through the host bridge,
 * then calls show-index-design again. It reaches nothing else: the View has no network.
 */
(function () {
  var app = window.sqlibApp;
  var IDX = 'urn:jena:lucene:index#';
  var TYPES = [
    ['TextField', 'Text'], ['KeywordField', 'Keyword'], ['IntField', 'Integer'], ['LongField', 'Long'],
    ['DoubleField', 'Decimal'], ['TemporalField', 'Date'], ['LatLonField', 'Geometry'],
  ];
  var FLAGS = [
    ['facetable', 'Facet', 'idx:facetable: count values'],
    ['sortable', 'Sort', 'idx:sortable'],
    ['multiValued', 'Multi', 'idx:multiValued: keep every value'],
    ['defaultSearch', 'Search', 'idx:defaultSearch: searched when a query names no field'],
    ['stored', 'Stored', 'idx:stored: returned by luc:match'],
  ];
  var design = null;
  var busy = false;

  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  };
  /** The last segment of an IRI, shown in place of the IRI, which is on hover. */
  var local = function (iri) {
    var s = String(iri || '').replace(/[/#]+$/, '');
    return s.slice(Math.max(s.lastIndexOf('/'), s.lastIndexOf('#'), s.lastIndexOf(':')) + 1) || s;
  };
  var term = function (iri) { return '<span title="' + esc(iri) + '">' + esc(local(iri)) + '</span>'; };
  var pathText = function (p) {
    if (p === 'self') return '<span title="idx:self">the instance itself</span>';
    if (p === 'other') return '<span title="Not editable here">other path</span>';
    return p.map(function (s) { return (s.inverse ? '^' : '') + term(s.iri); }).join(' / ');
  };

  function status(text, kind) {
    var el = $('status');
    el.textContent = text || '';
    el.className = 'status' + (kind ? ' ' + kind : '');
  }

  function render() {
    var d = design;
    $('title').innerHTML = 'Index ' + esc(d.indexId || local(d.index));
    $('title').title = d.index;
    var fieldsBy = {};
    d.fields.forEach(function (f) { fieldsBy[f.iri] = f; });

    var checks = d.breaches.length
      ? '<span class="pill bad">' + d.breaches.length + (d.breaches.length === 1 ? ' breach' : ' breaches') + '</span>'
      : '<span class="pill ok">Checks pass</span>';

    var shapes = d.shapes.map(function (s) {
      var extra = [];
      if (s.nested) extra.push(s.nested + ' nested');
      if (s.hierarchies) extra.push(s.hierarchies + (s.hierarchies === 1 ? ' hierarchy' : ' hierarchies'));
      var rows = s.occurrences.map(function (o) {
        var f = fieldsBy[o.field] || { name: local(o.field), type: IDX + 'TextField', flags: {}, editable: false };
        var off = busy || !f.editable ? ' disabled' : '';
        var type = '<select data-type="' + esc(o.field) + '" aria-label="Type of ' + esc(f.name) + '"' + off + '>'
          + TYPES.map(function (t) {
            return '<option value="' + IDX + t[0] + '"' + (f.type === IDX + t[0] ? ' selected' : '') + '>' + t[1] + '</option>';
          }).join('') + '</select>';
        var flags = '<div class="flags">' + FLAGS.map(function (k) {
          return '<label title="' + esc(k[2]) + '"><input type="checkbox" data-flag="' + k[0] + '" data-field="' + esc(o.field) + '"'
            + (f.flags[k[0]] ? ' checked' : '') + off + '>' + k[1] + '</label>';
        }).join('') + '</div>';
        return '<tr>'
          + '<td><strong title="' + esc(o.field) + '">' + esc(f.name) + '</strong>'
          + (f.editable ? '' : ' <span class="pill" title="Has settings these controls do not show">fixed</span>') + '</td>'
          + '<td class="path">' + pathText(o.path) + '</td>'
          + '<td>' + type + '</td><td>' + flags + '</td>'
          + '<td><button type="button" class="link" data-unbind="' + esc(o.field) + '" data-shape="' + esc(s.iri) + '"'
          + (busy ? ' disabled' : '') + '>Remove</button></td></tr>';
      }).join('');
      return '<div class="section"><div class="shape-head"><h2>' + s.targetClasses.map(term).join(', ') + '</h2>'
        + '<span class="muted small" title="' + esc(s.iri) + '">' + s.occurrences.length + ' fields'
        + (extra.length ? ' · ' + extra.join(' · ') : '') + '</span></div>'
        + '<div class="scroll"><table class="fields"><thead><tr><th>Field</th><th>Path</th><th>Type</th><th>Settings</th><th></th></tr></thead>'
        + '<tbody>' + rows + '</tbody></table></div></div>';
    }).join('');

    var breaches = d.breaches.length
      ? '<div class="section"><ul class="breaches">' + d.breaches.map(function (b) {
        return '<li><span class="mono">' + esc(b.rule) + '</span> ' + term(b.focus) + ': ' + esc(b.detail) + '</li>';
      }).join('') + '</ul></div>'
      : '';

    $('body').innerHTML = '<div class="section">' + checks + '</div>' + breaches + shapes
      + '<div class="section"><details><summary>config.ttl</summary><pre>' + esc(d.configTtl) + '</pre></details></div>';
    app.reportSize();
  }

  /** Runs one forwarded tool, then reads the index again. */
  async function edit(tool, args, note) {
    if (busy) return;
    busy = true;
    render();
    status('Saving…', 'running');
    try {
      var answer = await app.callTool(tool, args);
      if (answer && answer.statusCode >= 400) {
        status(refusal(answer.body), 'error');
      } else {
        status('Saved', 'ok');
        app.updateModelContext(note);
      }
      var fresh = await app.callTool('show-index-design', { index: design.index });
      if (fresh && fresh.shapes) design = fresh;
    } catch (e) {
      status(e && e.message ? e.message : 'Failed', 'error');
    }
    busy = false;
    render();
  }

  function refusal(body) {
    try {
      var j = JSON.parse(body);
      if (j.refused) return j.refused.map(function (r) { return r.message || r.flag || String(r); }).join('; ');
      return j.error || body;
    } catch (e) { return String(body || 'Refused'); }
  }

  function fieldArgs(iri) {
    var f = design.fields.find(function (x) { return x.iri === iri; });
    return f ? Object.assign({}, f.args) : null;
  }

  document.addEventListener('change', function (e) {
    var t = e.target;
    if (!design || busy) return;
    if (t.dataset.type) {
      var a = fieldArgs(t.dataset.type);
      if (!a) return;
      a.fieldType = t.value;
      // The fork requires literal metadata on a temporal field.
      if (t.value === IDX + 'TemporalField') a.storeLiteralMetadata = true;
      else delete a.storeLiteralMetadata;
      void edit('put-field', a, 'The user set field ' + a.fieldName + ' to ' + local(t.value) + ' in the index design view.');
    } else if (t.dataset.flag) {
      var b = fieldArgs(t.dataset.field);
      if (!b) return;
      b[t.dataset.flag] = t.checked;
      void edit('put-field', b, 'The user set ' + t.dataset.flag + ' to ' + t.checked + ' on field ' + b.fieldName + ' in the index design view.');
    }
  });

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-unbind]');
    if (!t || !design || busy) return;
    var field = t.dataset.unbind;
    var name = (fieldArgs(field) || {}).fieldName || local(field);
    void edit('unbind-field', { shape: t.dataset.shape, field: field },
      'The user removed field ' + name + ' from shape ' + t.dataset.shape + ' in the index design view.');
  });

  function show(result) {
    var d = result && (result.structuredContent || result);
    if (d && d.shapes) { design = d; status(''); render(); }
  }

  app.on('ui/notifications/tool-result', function (params) { show((params && params.result) || params); });
  app.on('ui/notifications/host-context-changed', function (params) {
    app.applyHostStyles((params && params.hostContext) || params);
  });
  app.initialize({ availableDisplayModes: ['inline', 'fullscreen'] }).then(function (result) {
    app.applyHostStyles(result && result.hostContext);
    app.reportSize();
  });
})();
