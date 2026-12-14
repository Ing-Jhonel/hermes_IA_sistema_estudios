const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const fromRoot = name => path.join(__dirname, '..', name);
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const docId = '19nyefWckICRN9q6nK-HB-5bvlZ4NBG5rL_2lBfqHHck';
const fileUrl = 'https://aula.unjbg.edu.pe/pluginfile.php/5/mod_resource/content/1/file.zip';
const png = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRT0AAAAASUVORK5CYII=';
const image = hash(Buffer.from(png, 'base64'));

function fixture() {
  return {version: 1, courseId: 25471, destination: {documentId: docId, tabId: 't.0'},
    format: JSON.parse(fs.readFileSync(fromRoot('config/docs-formato.json'), 'utf8')),
    entries: [{entryId: 5, key: 'moodle_25471_5', title: 'Título nuevo',
      entryUrl: 'https://aula.unjbg.edu.pe/mod/resource/view.php?id=5', sources: [{name: 'file.zip', url: fileUrl}],
      blocks: [{kind: 'tema', text: 'Tema'}, {kind: 'list', ordered: false, items: ['uno', 'dos']},
        {kind: 'table', rows: [['A','B'],['C','D']]}, {kind: 'figure', caption: 'Qué mirar: aquí.', image},
        {kind: 'subtema', text: 'Subtema'}, {kind: 'explicacion', text: 'Explicación'}]}],
    images: {[image]: {mimeType: 'image/png', data: png}}};
}

class Element {
  constructor(type, text = '', children = []) {
    this.type = type; this.text = text; this.children = children; this.attributes = {};
  }
  getType() { return this.type; }
  getText() { return this.text || this.children.map(c => c.getText()).join('\n'); }
  getAttributes(offset) { return {...this.attributes, ...(this.getLinkUrl(offset) ? {LINK_URL: this.getLinkUrl(offset)} : {})}; }
  getTextAttributeIndices() {
    return [...new Set([0, ...(this.lateLink ? [1] : []), ...(this.links || []).flatMap(([start, end]) =>
      end+1 < this.text.length ? [start, end+1] : [start])])].sort((a,b) => a-b);
  }
  getLinkUrl(offset) {
    return (this.links || []).find(([start,end]) => start <= offset && offset <= end)?.[2] ||
      (offset === 1 ? this.lateLink : this.link);
  }
  getNumChildren() { return this.children.length; }
  getChild(i) { return this.children[i]; }
  editAsText() { return this.children[0] || this; }
  asText() { return this; }
  asInlineImage() { return this; }
  asParagraph() { return this; }
  asTableRow() { return this; }
  asTableCell() { return this; }
  getParent() { return this.parent; }
  getWidth() { return this.attributes.width || 1; }
  getHeight() { return this.attributes.height || 1; }
  getAltDescription() { return this.alt || ''; }
  getBlob() { return this.blob; }
  setLinkUrl(start, end, url) {
    if (typeof start === 'string') this.link = start;
    else (this.links ||= []).push([start, end, url]);
    return this;
  }
  setAltDescription(s) { this.alt = s; return this; }
  set(key, value) { this.attributes[key] = value; return this; }
  add(el) { el.parent = this; this.children.push(el); return el; }
}
for (const key of ['FontFamily','FontSize','ForegroundColor','Bold','Underline','LineSpacing','SpacingAfter','SpacingBefore',
  'BackgroundColor','PaddingTop','PaddingLeft','PaddingRight','PaddingBottom','GlyphType','NestingLevel','Width','Height','Heading']) {
  Element.prototype['set'+key] = function(value) { return this.set(key.toLowerCase(),value); };
}
function blob(bytes, mimeType, name) { return {mimeType, name, getBytes: () => bytes}; }
function environment(initial = 'Apuntes anteriores') {
  const body = new Element('BODY_SECTION');
  const append = (kind, text) => { const p = body.add(new Element(kind)); if (text) p.add(new Element('TEXT', text)); return p; };
  append('PARAGRAPH', initial);
  const original = body.children[0];
  body.appendParagraph = text => append('PARAGRAPH', text);
  body.appendListItem = text => append('LIST_ITEM', text);
  body.appendHorizontalRule = () => append('PARAGRAPH', '').add(new Element('HORIZONTAL_RULE'));
  body.appendTable = rows => {
    const table = body.add(new Element('TABLE'));
    for (const row of rows) {
      const tr = table.add(new Element('TABLE_ROW'));
      for (const value of row) tr.add(new Element('TABLE_CELL')).add(new Element('PARAGRAPH')).add(new Element('TEXT',value));
    }
    return table;
  };
  body.appendImage = data => { const img = append('PARAGRAPH', '').add(new Element('INLINE_IMAGE')); img.blob = data; return img; };
  body.getPageWidth = () => 792;
  body.getMarginLeft = body.getMarginRight = () => 42;
  const named = [];
  const properties = new Map();
  const tab = {
    getBody: () => body, newRange: () => { const els = []; return {
      addElement: el => els.push({getElement: () => el, isPartial: () => false}),
      build: () => ({getRangeElements: () => els})}; },
    addNamedRange: (name, range) => { const marker = {getName: () => name, getRange: () => range}; named.push(marker); return marker; },
    getNamedRanges: () => named,
  };
  const handle = {getId: () => 't.0', asDocumentTab: () => tab};
  const doc = {getId: () => docId, getName: () => 'Explicaciones de cada documento', getActiveTab: () => handle,
    getTab: id => id === 't.0' ? handle : null, saveAndClose: () => { env.saves++; }};
  const env = {doc, body, original, named, properties, saves: 0, paths: []};
  const context = vm.createContext({
    Utilities: {
      DigestAlgorithm: {SHA_256: 'SHA_256'}, Charset: {UTF_8: 'UTF_8'},
      computeDigest: (_, s) => [...crypto.createHash('sha256').update(typeof s === 'string' ? s : Buffer.from(s)).digest()],
      base64Decode: s => [...Buffer.from(s, 'base64')], newBlob: (data, type, name) => blob(typeof data === 'string' ? [...Buffer.from(data)] : data, type, name),
    },
    PropertiesService: {getScriptProperties: () => ({getProperty: k => properties.get(k) || null,
      setProperty: (k,v) => properties.set(k,v), deleteProperty: k => properties.delete(k)})},
    LockService: {getScriptLock: () => ({tryLock: () => env.locked !== true, releaseLock: () => { env.released = true; }})},
    DocumentApp: {ParagraphHeading: {HEADING1:'HEADING1', HEADING2:'HEADING2'},
      GlyphType: {NUMBER:'NUMBER', BULLET:'BULLET'}, getActiveDocument: () => { env.paths.push('bound'); return doc; },
      openById: id => { assert.equal(id, docId); env.paths.push('id'); return doc; }},
  });
  for (const file of ['Renderer', 'Bound', 'Remote']) vm.runInContext(fs.readFileSync(fromRoot('scripts/apps_script/'+file+'.gs'),'utf8'), context, {filename:file+'.gs'});
  return Object.assign(env, {api: context});
}
function approve(env, payload, ids = payload.entries.map(e => e.entryId)) {
  const json = JSON.stringify(payload);
  return [json, {sha256: hash(json), entryIds: ids, before: env.api.inspectStudyBound()}];
}

test('bound renderer appends native elements and bytes, preserves prefix and refuses repeated writes', () => {
  const e = environment();
  const args = approve(e, fixture());
  assert.equal(e.api.appendStudyBound(...args).status, 'saved_pending_readback');
  assert.equal(e.saves, 1);
  assert.equal(e.body.getChild(0), e.original);
  assert.equal(e.original.getText(), 'Apuntes anteriores');
  const all = e.body.children;
  assert.ok(all.some(el => el.getType() === 'LIST_ITEM' && el.attributes.glyphtype === 'BULLET'));
  assert.ok(all.some(el => el.getType() === 'TABLE' && el.getChild(0).getChild(0).attributes.backgroundcolor === '#DBE8F7'));
  const figure = all.flatMap(el => el.children).find(el => el.getType() === 'INLINE_IMAGE');
  assert.equal(hash(Buffer.from(figure.getBlob().getBytes())), image);
  assert.equal(figure.getBlob().mimeType, 'image/png');
  assert.equal(figure.getAltDescription(), 'Qué mirar: aquí.');
  assert.equal(all.find(el => el.getText() === 'Título nuevo').editAsText().attributes.fontsize, 20);
  assert.equal(all.find(el => el.getText() === 'Tema').editAsText().attributes.foregroundcolor, '#FF0000');
  assert.equal(all.find(el => el.getText() === 'file.zip').editAsText().getLinkUrl(), fileUrl);
  assert.equal(e.api.verifyStudyBound(...args).status, 'verified');
  const count = all.length;
  assert.equal(e.api.appendStudyBound(...args).status, 'already_present');
  assert.equal(all.length, count);
  assert.equal(e.saves, 1);
});

test('all blocks, source URLs, digest, selection, document and prefix are checked before mutation', () => {
  const variants = [
    (e,p) => { p.entries[0].sources[0].url += '?token=x'; },
    (e,p) => { p.entries[0].blocks.push({kind:'table', rows:[['a','b'],['c']]}); },
    (e,p) => { p.images[image].data = png.replace('w0K','w0M'); },
    (e,p) => { p.destination.tabId = 'x'; },
    (e,p) => { p.entries[0].key += '_other'; },
  ];
  for (const change of variants) {
    const e = environment(), p = fixture(); change(e,p);
    assert.throws(() => e.api.appendStudyBound(...approve(e,p)));
    assert.equal(e.body.getNumChildren(), 1); assert.equal(e.properties.size, 0);
  }
  for (const change of [
    (e,a) => { a[1].sha256 = '0'.repeat(64); },
    (e,a) => { a[1].entryIds = [6]; },
    (e,a) => { e.original.editAsText().setBold(true); },
    (e,a) => { e.doc.getActiveTab = () => ({getId: () => 't.other'}); },
    (e,a) => { e.doc.getId = () => 'different'; },
    (e,a) => { e.locked = true; },
  ]) {
    const e = environment(), args = approve(e, fixture()); change(e,args);
    assert.throws(() => e.api.appendStudyBound(...args));
    assert.equal(e.body.getNumChildren(), 1); assert.equal(e.properties.size, 0);
  }
});

test('exact links in pre-existing runs block the whole append; a suffix match does not', () => {
  const e = environment();
  e.original.editAsText().lateLink = fileUrl;
  assert.throws(() => e.api.appendStudyBound(...approve(e,fixture())), /enlace|duplicad/i);
  assert.equal(e.body.getNumChildren(), 1);
  e.original.editAsText().lateLink = fileUrl + '.old';
  assert.equal(e.api.appendStudyBound(...approve(e,fixture())).status, 'saved_pending_readback');
});

function folderFixture() {
  const p = fixture(), e = p.entries[0];
  e.entryUrl = e.entryUrl.replace('/resource/', '/folder/');
  e.sources = [
    {name:'Guía 🚀.pdf', url:'https://aula.unjbg.edu.pe/pluginfile.php/37/mod_folder/content/2/Gu%C3%ADa%20%F0%9F%9A%80.pdf'},
    {name:'tools.rar', url:'https://aula.unjbg.edu.pe/pluginfile.php/37/mod_folder/content/2/tools.rar'},
  ];
  return p;
}

test('folder renders one verified section with individual UTF-16 links, headings and no visible caption', () => {
  const e = environment(), payload = folderFixture(), args = approve(e, payload);
  assert.equal(e.api.appendStudyBound(...args).status, 'saved_pending_readback');
  const source = e.body.children.filter(el => el.getText().startsWith('Fuente:'));
  assert.equal(source.length, 1);
  assert.equal(source[0].getText(), 'Fuente: Guía 🚀.pdf, tools.rar');
  const line = source[0].editAsText(), names = payload.entries[0].sources;
  assert.equal(line.attributes.fontsize, 12);
  assert.equal(line.attributes.foregroundcolor, '#000000');
  assert.equal(line.getLinkUrl(0), undefined);
  assert.equal(line.getLinkUrl(line.text.indexOf(',')), undefined);
  assert.deepEqual(line.links.map(([start,end,url]) => [line.text.slice(start,end+1),url]), names.map(s => [s.name,s.url]));
  assert.equal(e.body.children.find(el => el.getText() === 'Título nuevo').attributes.heading, 'HEADING1');
  assert.equal(e.body.children.find(el => el.getText() === 'Tema').attributes.heading, 'HEADING2');
  assert.equal(e.body.children.find(el => el.getText() === 'Subtema').attributes.heading, undefined);
  assert.doesNotMatch(e.body.getText(), /Archivos analizados:|Qué mirar:/);
  const figure = e.body.children.flatMap(el => el.children).find(el => el.type === 'INLINE_IMAGE');
  assert.equal(hash(Buffer.from(figure.getBlob().getBytes())), image);
  assert.equal(e.named.length, 1);
  assert.equal(e.api.verifyStudyBound(...args).status, 'verified');
});

test('folder validates all links before mutation and detects a duplicate second attachment', () => {
  for (const change of [
    x => { x.entryUrl += '&section=1'; },
    x => { x.sources = []; },
    x => { x.sources[1] = x.sources[0]; },
    x => { x.sources[1].url += '?token=x'; },
    x => { x.sources[1].url = x.sources[1].url.replace('/37/', '/73/'); },
    x => { x.sources[1].url = x.sources[1].url.replace('mod_folder', 'mod_resource'); },
    x => { x.sources[1].url = x.sources[1].url.replace('tools.rar', '%74ools.rar'); },
  ]) {
    const e = environment(), p = folderFixture();
    change(p.entries[0]);
    assert.throws(() => e.api.appendStudyBound(...approve(e,p)));
    assert.equal(e.body.getNumChildren(), 1);
    assert.equal(e.properties.size, 0);
  }
  const e = environment(), p = folderFixture();
  e.original.editAsText().lateLink = p.entries[0].sources[1].url;
  assert.throws(() => e.api.appendStudyBound(...approve(e,p)), /duplicada/);
  assert.equal(e.body.getNumChildren(), 1);
});

test('folder readback refuses a missing second attachment link', () => {
  const e = environment(), args = approve(e, folderFixture());
  const append = e.body.appendParagraph;
  e.body.appendParagraph = text => {
    const p = append(text);
    if (text.startsWith('Fuente:')) {
      const run = p.editAsText(), link = run.setLinkUrl.bind(run);
      run.setLinkUrl = (start,end,url) => url.endsWith('tools.rar') ? run : link(start,end,url);
    }
    return p;
  };
  e.api.appendStudyBound(...args);
  assert.throws(() => e.api.verifyStudyBound(...args), /enlaces/);
});

test('partial append blocks retry and cannot be verified as complete', () => {
  const e = environment(), args = approve(e,fixture());
  e.body.appendTable = () => { throw new Error('interruption'); };
  assert.throws(() => e.api.appendStudyBound(...args), /parcial|pendiente/i);
  const count = e.body.getNumChildren();
  assert.ok(count > 1);
  assert.throws(() => e.api.appendStudyBound(...args), /parcial|pendiente/i);
  assert.throws(() => e.api.verifyStudyBound(...args), /parcial|pendiente/i);
  assert.equal(e.body.getNumChildren(), count);
  assert.ok(e.released);
});

test('a changed saved suffix blocks verification and retry', () => {
  const e = environment(), args = approve(e,fixture());
  e.api.appendStudyBound(...args);
  e.body.children.at(-1).editAsText().text = 'changed';
  assert.throws(() => e.api.verifyStudyBound(...args), /relectura|verifica/i);
  assert.throws(() => e.api.appendStudyBound(...args), /pendiente|parcial/i);
});

test('remote entry uses fixed ID, never the active document', () => {
  const e = environment(), args = approve(e,fixture()); e.paths.length = 0;
  e.api.inspectStudyRemote(); e.api.appendStudyRemote(...args); e.api.verifyStudyRemote(...args);
  assert.deepEqual(e.paths, ['id','id','id']);
});

test('real PRACTICA 01 folder renders both attachments and its private figures offline',
  {skip: !process.env.STUDY_PRACTICA01_FIXTURE}, () => {
    const e = environment(), raw = fs.readFileSync(process.env.STUDY_PRACTICA01_FIXTURE, 'utf8');
    const payload = JSON.parse(raw);
    const args = [raw, {sha256: hash(raw), entryIds: [366260], before: e.api.inspectStudyBound()}];
    assert.equal(e.api.appendStudyBound(...args).status, 'saved_pending_readback');
    assert.equal(e.api.verifyStudyBound(...args).status, 'verified');
    assert.equal(e.api.appendStudyBound(...args).status, 'already_present');
    assert.equal(e.saves, 1);
    assert.equal(e.original.getText(), 'Apuntes anteriores');
    const lines = e.body.children.filter(el => el.getText().startsWith('Fuente:'));
    assert.equal(lines.length, 1);
    assert.equal(lines[0].getText(), 'Fuente: P01Funcionamiento de un computador.pdf, practica1_tools.rar');
    assert.deepEqual(lines[0].editAsText().links.map(([, ,url]) => url), payload.entries[0].sources.map(s => s.url));
    assert.equal(e.body.children.filter(el => el.getType() === 'TABLE').length, 3);
    const figures = e.body.children.flatMap(el => el.children).filter(el => el.getType() === 'INLINE_IMAGE');
    assert.equal(figures.length, 6);
    assert.deepEqual(figures.map(fig => hash(Buffer.from(fig.getBlob().getBytes()))),
      payload.entries[0].blocks.filter(b => b.kind === 'figure').map(b => b.image));
    assert.doesNotMatch(e.body.getText(), /Archivos analizados:|Qué mirar:/);
  });

test('real Tema03 payload renders offline', { skip: !process.env.STUDY_TEMA03_FIXTURE }, () => {
  const e = environment(), raw = fs.readFileSync(process.env.STUDY_TEMA03_FIXTURE, 'utf8');
  const args = [raw, {sha256: hash(raw), entryIds: [370843], before: e.api.inspectStudyBound()}];
  assert.equal(e.api.appendStudyBound(...args).status, 'saved_pending_readback');
  assert.equal(e.api.verifyStudyBound(...args).status, 'verified');
  assert.equal(e.body.children.filter(el => el.getType() === 'TABLE').length, 5);
  assert.equal(e.body.children.flatMap(el => el.children).filter(el => el.getType() === 'INLINE_IMAGE').length, 13);
  assert.equal(e.original.getText(), 'Apuntes anteriores');
});
