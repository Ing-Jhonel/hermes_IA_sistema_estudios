// Shared V8 core. No Drive, UrlFetch, triggers, credentials or image URLs.
const STUDY_TARGET_ = Object.freeze({documentId: '19nyefWckICRN9q6nK-HB-5bvlZ4NBG5rL_2lBfqHHck', tabId: 't.0'});
const STUDY_PENDING_ = 'study_v1_pending_' + STUDY_TARGET_.documentId + '_' + STUDY_TARGET_.tabId;
const STUDY_HEX_ = /^[a-f0-9]{64}$/;
const STUDY_BASE_ = 'https://aula.unjbg.edu.pe';
const STUDY_ATTACHMENT_ = /^https:\/\/aula\.unjbg\.edu\.pe\/pluginfile\.php\/[0-9]+\/mod_resource\/content\/[0-9]+\/([A-Za-z0-9_.~%-]+)$/;
const STUDY_FOLDER_ATTACHMENT_ = /^https:\/\/aula\.unjbg\.edu\.pe\/pluginfile\.php\/([1-9][0-9]*)\/mod_folder\/content\/(0|[1-9][0-9]*)\/([A-Za-z0-9_.~%-]+)$/;

function studyIsFolder_(entry) {
  return entry.entryUrl === STUDY_BASE_ + '/mod/folder/view.php?id=' + entry.entryId;
}

function studyRequire_(yes, reason) {
  if (!yes) throw new Error(reason);
}

function studyHash_(value) {
  const u = Utilities;
  const bytes = typeof value === 'string' ? u.computeDigest(u.DigestAlgorithm.SHA_256, value, u.Charset.UTF_8) :
    u.computeDigest(u.DigestAlgorithm.SHA_256, value);
  return bytes.map(b => (b & 255).toString(16).padStart(2, '0')).join('');
}

function studyText_(s, blank) {
  studyRequire_(typeof s === 'string' && (blank || s.trim()) && s.length <= 40000 &&
    !/[\u0000-\u0008\u000a-\u001f\u007f\ue000-\uf8ff]/.test(s) && !/[\ud800-\udfff]/u.test(s), 'Texto de bloque inválido.');
}

function studyFormat_(f) {
  const req = studyRequire_;
  const between = (n, lo, hi) => Number.isFinite(n) && lo <= n && n <= hi;
  const boolean = n => typeof n === 'boolean';
  const color = c => typeof c === 'string' && /^#[0-9A-Fa-f]{6}$/.test(c);
  req(f && f.fuente === 'Arial' && f.mostrar_sintaxis_markdown === false && f.parrafo &&
    between(f.parrafo.interlineado, 0.5, 3) && between(f.parrafo.espacio_despues_pt, 0, 40), 'Formato de párrafo inválido.');
  for (const key of ['titulo_analisis','archivos_analizados','enlace_original','tema','subtema','explicacion']) {
    const s = f.estilos && f.estilos[key];
    req(s && Number.isInteger(s.tamano_pt) && between(s.tamano_pt, 6, 36) && color(s.color) &&
      (!('negrita' in s) || boolean(s.negrita)) && (!('subrayado' in s) || boolean(s.subrayado)), 'Formato de texto inválido.');
  }
  const t = f.tablas;
  req(t && t.nativas === true && Number.isInteger(t.tamano_pt) && between(t.tamano_pt, 6, 36) &&
    between(t.interlineado, 0.5, 3) && between(t.espacio_despues_pt, 0, 40) && boolean(t.encabezado_negrita) &&
    color(t.encabezado_color_fondo) && color(t.fila_alterna_color_fondo) && between(t.relleno_celda_pt, 0, 20), 'Formato de tabla inválido.');
  req(f.pagina && Number.isInteger(f.pagina.columnas) && between(f.pagina.columnas, 1, 3) &&
    between(f.pagina.separacion_columnas_pt, 0, 72), 'Configuración de columnas inválida.');
  const a = f.separador_analisis, s = f.separador_fuentes;
  req(a && s && boolean(a.activo) && boolean(s.activo) && boolean(a.antes_del_primero) &&
    between(a.separacion_del_titulo_pt, 0, 40) && between(s.separacion_pt, 0, 40), 'Configuración de separadores inválida.');
}

function studyValidate_(raw, approval) {
  const req = studyRequire_;
  req(approval && typeof approval.sha256 === 'string' && STUDY_HEX_.test(approval.sha256) &&
    Array.isArray(approval.entryIds) && approval.before && Number.isSafeInteger(approval.before.children) &&
    approval.before.children >= 0 && typeof approval.before.sha256 === 'string' && STUDY_HEX_.test(approval.before.sha256) &&
    approval.before.documentId === STUDY_TARGET_.documentId && approval.before.tabId === STUDY_TARGET_.tabId,
    'Falta aprobación explícita de selección y huella previa.');
  const max = 16 * 1024 * 1024;
  req(typeof raw === 'string' && raw.length <= max && Utilities.newBlob(raw).getBytes().length <= max &&
    studyHash_(raw) === approval.sha256, 'El digest del paquete no coincide o el paquete es demasiado grande.');
  const p = JSON.parse(raw);
  req(p && p.version === 1 && p.courseId === 25471 && p.destination &&
    p.destination.documentId === STUDY_TARGET_.documentId && p.destination.tabId === STUDY_TARGET_.tabId,
    'Curso, versión o destino del paquete no autorizado.');
  studyFormat_(p.format);
  req(Array.isArray(p.entries) && p.entries.length > 0 && p.entries.length <= 20 && p.entries.length === approval.entryIds.length &&
    p.images && typeof p.images === 'object' && !Array.isArray(p.images), 'Selección o inventario de figuras inválido.');
  const ids = new Set(), urls = new Set(), used = new Set();
  for (const [i,e] of p.entries.entries()) {
    const folder = e && studyIsFolder_(e);
    req(e && Number.isSafeInteger(e.entryId) && e.entryId > 0 && !ids.has(e.entryId) && e.entryId === approval.entryIds[i] &&
      e.key === 'moodle_25471_' + e.entryId && (folder || e.entryUrl === STUDY_BASE_ + '/mod/resource/view.php?id=' + e.entryId),
      'Selección no autorizada o duplicada.');
    ids.add(e.entryId);
    urls.add(e.entryUrl);
    studyText_(e.title);
    req(Array.isArray(e.sources) && (folder ? e.sources.length >= 2 : e.sources.length === 1), 'Cantidad de adjuntos inválida.');
    const sourceNames = new Set();
    let folderContext;
    for (const source of e.sources) {
      req(source && typeof source === 'object', 'Adjunto inválido.');
      studyText_(source.name);
      const link = typeof source.url === 'string' && (folder ? STUDY_FOLDER_ATTACHMENT_ : STUDY_ATTACHMENT_).exec(source.url);
      req(link && link[0] === source.url && !urls.has(source.url) && !/[\\/:<>"|?*]/.test(source.name) &&
        !['.', '..'].includes(source.name) && decodeURIComponent(link[folder ? 3 : 1]) === source.name,
        'Enlace de original inválido o duplicado.');
      if (folder) {
        const context = link[1] + '/' + link[2];
        const encoded = encodeURIComponent(source.name).replace(/[!'()*]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());
        const name = source.name.toLowerCase();
        req(source.name === source.name.trim() && !source.name.endsWith('.') && !source.name.includes('\t') &&
          !/^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?$/i.test(source.name) &&
          encoded === link[3] && !sourceNames.has(name) && (folderContext === undefined || folderContext === context),
          'Enlace de carpeta no canónico, duplicado o de otro contexto.');
        folderContext = context;
        sourceNames.add(name);
      }
      urls.add(source.url);
    }
    req(Array.isArray(e.blocks) && e.blocks.length > 1 && e.blocks.length <= 600 && e.blocks[0].kind === 'tema', 'Bloques inválidos.');
    for (const b of e.blocks) {
      switch (b.kind) {
        case 'tema': case 'subtema': case 'explicacion': studyText_(b.text); break;
        case 'figure':
          studyText_(b.caption);
          req(typeof b.image === 'string' && STUDY_HEX_.test(b.image) &&
            Object.prototype.hasOwnProperty.call(p.images, b.image), 'Figura sin bytes.');
          used.add(b.image);
          break;
        case 'list':
          req(typeof b.ordered === 'boolean' && Array.isArray(b.items) && b.items.length > 0 && b.items.length <= 150, 'Lista inválida.');
          b.items.forEach(item => studyText_(item));
          break;
        case 'table': {
          req(Array.isArray(b.rows) && b.rows.length > 0 && b.rows.length <= 100 && Array.isArray(b.rows[0]) &&
            b.rows[0].length > 0 && b.rows[0].length <= 10, 'Tabla inválida.');
          for (const row of b.rows) {
            req(Array.isArray(row) && row.length === b.rows[0].length, 'Tabla irregular.');
            row.forEach(cell => studyText_(cell, true));
          }
          break;
        }
        default: throw new Error('Tipo de bloque no admitido.');
      }
    }
  }
  req(used.size === Object.keys(p.images).length, 'Inventario contiene figuras no referenciadas.');
  const blobs = new Map();
  for (const id of used) {
    const img = p.images[id];
    req(img && img.mimeType === 'image/png' && typeof img.data === 'string' &&
      img.data.length <= Math.ceil(4 * 1024 * 1024 / 3) * 4 && img.data.length % 4 === 0 &&
      /^[A-Za-z0-9+/]*={0,2}$/.test(img.data), 'Datos de figura inválidos.');
    const bytes = Utilities.base64Decode(img.data);
    const matches = (offset, signature) => signature.every((v,i) => (bytes[offset+i] & 255) === v);
    req(bytes.length >= 45 && bytes.length <= 4 * 1024 * 1024 &&
      matches(0, [137,80,78,71,13,10,26,10,0,0,0,13,73,72,68,82]) &&
      matches(bytes.length - 12, [0,0,0,0,73,69,78,68,174,66,96,130]) && studyHash_(bytes) === id,
      'Integridad o tipo de figura inválido.');
    const dim = at => bytes.slice(at,at+4).reduce((n,b) => n*256+(b&255),0);
    const pixels = dim(16) * dim(20);
    req(pixels > 0 && pixels <= 16000000, 'Dimensiones de figura inválidas.');
    blobs.set(id, Utilities.newBlob(bytes, 'image/png', id + '.png'));
  }
  return {p, blobs, urls};
}

function studyTarget_(doc, handle) {
  studyRequire_(doc && handle && doc.getId() === STUDY_TARGET_.documentId &&
    doc.getName() === 'Explicaciones de cada documento' && handle.getId() === STUDY_TARGET_.tabId,
    'Documento, título o pestaña no autorizados.');
  const tab = handle.asDocumentTab();
  return {doc, tab, body: tab.getBody()};
}

function studyStableAttributes_(attrs) {
  return Object.keys(attrs).sort().map(key => {
    const value = attrs[key];
    return [key, value == null ? null : String(value)];
  });
}

function studyDescribe_(el, links) {
  const type = String(el.getType());
  const d = [type, el.getAttributes ? studyStableAttributes_(el.getAttributes()) : null];
  if (type === 'TEXT') {
    const t = el.asText();
    d.push(t.getText(), t.getTextAttributeIndices().map(i => {
      const url = t.getLinkUrl(i);
      if (url) links.add(url);
      return [i, url, studyStableAttributes_(t.getAttributes(i))];
    }));
  } else if (type === 'INLINE_IMAGE') {
    const img = el.asInlineImage();
    const url = img.getLinkUrl();
    if (url) links.add(url);
    d.push(img.getAltDescription(), img.getWidth(), img.getHeight(), url, studyHash_(img.getBlob().getBytes()));
  } else if (el.getNumChildren) {
    d.push(Array.from({length: el.getNumChildren()}, (_, i) => studyDescribe_(el.getChild(i), links)));
  } else if (el.getText) {
    d.push(el.getText());
  }
  return d;
}

function studySnapshot_(body, start, end) {
  studyRequire_(start <= end && end <= body.getNumChildren(), 'El cuerpo cambió desde la inspección.');
  const links = new Set();
  const items = Array.from({length: end - start}, (_, i) => studyHash_(JSON.stringify(studyDescribe_(body.getChild(start+i), links))));
  const geometry = [body.getPageWidth(), body.getMarginLeft(), body.getMarginRight()];
  return {sha256: studyHash_(JSON.stringify([geometry, items])), links};
}

function studyInspect_(target) {
  const children = target.body.getNumChildren();
  return {...STUDY_TARGET_, children, sha256: studySnapshot_(target.body, 0, children).sha256};
}

function studyWithLock_(fn) {
  const lock = LockService.getScriptLock();
  studyRequire_(lock.tryLock(10000), 'El publicador está ocupado; no se escribió nada.');
  try { return fn(PropertiesService.getScriptProperties()); } finally { lock.releaseLock(); }
}

function studyPrefix_(target, approval) {
  const s = studySnapshot_(target.body, 0, approval.before.children);
  studyRequire_(s.sha256 === approval.before.sha256, 'La huella del prefijo no coincide con la inspección aprobada.');
  return s;
}

function studyStyle_(paragraph, f, style, spacing = f.parrafo) {
  paragraph.setLineSpacing(spacing.interlineado).setSpacingAfter(spacing.espacio_despues_pt);
  if (paragraph.getText()) {
    paragraph.editAsText().setFontFamily(f.fuente).setFontSize(style.tamano_pt).setForegroundColor(style.color)
      .setBold(Boolean(style.negrita)).setUnderline(Boolean(style.subrayado));
  }
  return paragraph;
}

function studyRender_(target, payload, blobs) {
  const {body, tab} = target;
  const f = payload.format;
  const es = f.estilos;
  const p = (s,k,heading) => {
    const paragraph = body.appendParagraph(s);
    if (heading) paragraph.setHeading(DocumentApp.ParagraphHeading[heading]);
    return studyStyle_(paragraph, f, es[k]);
  };
  const rule = gap => body.appendHorizontalRule().getParent().asParagraph().setSpacingAfter(gap);
  const pageBody = body.getPageWidth() - body.getMarginLeft() - body.getMarginRight();
  const points = (pageBody - (f.pagina.columnas-1)*f.pagina.separacion_columnas_pt) / f.pagina.columnas;
  const maxWidth = Number.isFinite(points) && points > 64 ? Math.min(560, Math.floor((points-10)*96/72)) : 230;
  for (const e of payload.entries) {
    if (f.separador_analisis.activo && (body.getText().trim() || f.separador_analisis.antes_del_primero)) {
      rule(f.separador_analisis.separacion_del_titulo_pt);
    }
    const folder = studyIsFolder_(e);
    const title = p(e.title, 'titulo_analisis', folder && 'HEADING1');
    if (folder) {
      const prefix = 'Fuente: ', separator = ', ';
      const line = body.appendParagraph(prefix + e.sources.map(s => s.name).join(separator));
      const run = line.editAsText();
      let start = prefix.length;
      for (const source of e.sources) {
        run.setLinkUrl(start, start + source.name.length - 1, source.url);
        start += source.name.length + separator.length;
      }
      studyStyle_(line, f, es.enlace_original);
    } else {
      p('Archivos analizados:', 'archivos_analizados');
      for (const source of e.sources) {
        const line = body.appendParagraph(source.name);
        line.editAsText().setLinkUrl(source.url);
        studyStyle_(line, f, es.enlace_original);
      }
    }
    if (f.separador_fuentes.activo) rule(f.separador_fuentes.separacion_pt);
    for (const block of e.blocks) {
      switch (block.kind) {
        case 'tema': p(block.text, block.kind, folder && 'HEADING2'); break;
        case 'subtema': case 'explicacion': p(block.text,block.kind); break;
        case 'figure': {
          const image = body.appendImage(blobs.get(block.image));
          const width = image.getWidth(), height = image.getHeight();
          if (width > maxWidth) image.setWidth(maxWidth).setHeight(Math.max(1, Math.round(height*maxWidth/width)));
          image.setAltDescription(block.caption);
          if (!folder) p(block.caption,'explicacion');
          break;
        }
        case 'list': {
          let first = null;
          for (const s of block.items) {
            const item = body.appendListItem(s).setNestingLevel(0);
            if (first && item.setListId) item.setListId(first);
            item.setGlyphType(block.ordered ? DocumentApp.GlyphType.NUMBER : DocumentApp.GlyphType.BULLET);
            studyStyle_(item, f, es.explicacion);
            if (!first) first = item;
          }
          break;
        }
        case 'table': {
          const t = body.appendTable(block.rows);
          const cfg = f.tablas;
          for (const [r,row] of block.rows.entries()) {
            for (let c=0; c<row.length; c++) {
              const cell = t.getChild(r).asTableRow().getChild(c).asTableCell();
              if (r === 0 || r % 2 === 0) cell.setBackgroundColor(r === 0 ? cfg.encabezado_color_fondo : cfg.fila_alterna_color_fondo);
              cell.setPaddingTop(cfg.relleno_celda_pt).setPaddingBottom(cfg.relleno_celda_pt)
                .setPaddingLeft(cfg.relleno_celda_pt).setPaddingRight(cfg.relleno_celda_pt);
              studyStyle_(cell.getChild(0).asParagraph(), f, {tamano_pt: cfg.tamano_pt, color: es.explicacion.color,
                negrita: r === 0 && cfg.encabezado_negrita}, cfg);
            }
          }
          break;
        }
      }
    }
    const mark = tab.newRange();
    const titleText = title.getChild(0).asText();
    mark.addElement(titleText, 0, titleText.getText().length - 1);
    tab.addNamedRange('study_v1_' + e.key, mark.build());
  }
}

function studyResultMatches_(target, data, approval, receipt) {
  studyRequire_(receipt && receipt.package === approval.sha256 && receipt.from === approval.before.children &&
    receipt.before === approval.before.sha256 && receipt.to > receipt.from, 'Operación parcial o pendiente; no se reintenta.');
  studyPrefix_(target, approval);
  const suffix = studySnapshot_(target.body, receipt.from, receipt.to);
  studyRequire_(suffix.sha256 === receipt.after, 'La relectura no verifica el anexo guardado; no se reintenta.');
  const names = target.tab.getNamedRanges().map(r => r.getName());
  for (const e of data.p.entries) {
    studyRequire_(names.filter(n => n === 'study_v1_' + e.key).length === 1 &&
      e.sources.every(s => suffix.links.has(s.url)), 'Relectura: no se verifican claves o enlaces de origen.');
  }
}

function studyAppend_(openTarget, raw, approval) {
  const data = studyValidate_(raw, approval);
  return studyWithLock_(props => {
    const target = openTarget();
    studyRequire_(!props.getProperty(STUDY_PENDING_), 'Hay una operación parcial o pendiente de relectura.');
    const receiptKey = 'study_v1_verified_' + approval.sha256;
    const receipt = props.getProperty(receiptKey);
    if (receipt) {
      studyResultMatches_(target, data, approval, JSON.parse(receipt));
      return {status: 'already_present', entryIds: approval.entryIds};
    }
    studyRequire_(target.body.getNumChildren() === approval.before.children, 'Cambió la longitud del cuerpo aprobado.');
    const prefix = studyPrefix_(target, approval);
    const names = new Set(target.tab.getNamedRanges().map(r => r.getName()));
    studyRequire_(!data.p.entries.some(e => names.has('study_v1_' + e.key)) &&
      ![...data.urls].some(u => prefix.links.has(u)), 'Entrada duplicada por clave o enlace exacto; no se añadieron bloques.');
    const pending = {package: approval.sha256, from: approval.before.children, before: approval.before.sha256};
    props.setProperty(STUDY_PENDING_, JSON.stringify(pending));
    try {
      studyRender_(target, data.p, data.blobs);
      studyPrefix_(target, approval);
      pending.to = target.body.getNumChildren();
      pending.after = studySnapshot_(target.body, pending.from, pending.to).sha256;
      props.setProperty(STUDY_PENDING_, JSON.stringify(pending));
      target.doc.saveAndClose();
    } catch (error) {
      // No rollback/retry: the platform may already have written some blocks.
      throw new Error('Operación parcial o pendiente. Detenga el publicador y haga una relectura antes de intervenir.');
    }
    return {status: 'saved_pending_readback', entryIds: approval.entryIds};
  });
}

function studyVerify_(openTarget, raw, approval) {
  const data = studyValidate_(raw, approval);
  return studyWithLock_(props => {
    const target = openTarget();
    const receiptKey = 'study_v1_verified_' + approval.sha256;
    const pending = props.getProperty(STUDY_PENDING_);
    const receipt = JSON.parse(pending || props.getProperty(receiptKey) || 'null');
    studyResultMatches_(target, data, approval, receipt);
    if (pending) {
      props.setProperty(receiptKey, pending);
      props.deleteProperty(STUDY_PENDING_);
    }
    return {status: 'verified', entryIds: approval.entryIds};
  });
}
