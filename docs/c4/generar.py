"""Genera arquitectura-c4.html con Python estándar. Edita VISTAS para actualizar los diagramas."""
from html import escape
from pathlib import Path

# Caja: (x, y, ancho, alto, clase, título, líneas de detalle).
# Flecha: (polilínea, x del texto, y del texto, etiqueta).
# Límite: (x, y, ancho, alto, título).
VISTAS = [
    dict(id='contexto', nivel='C4 · Nivel 1', titulo='Contexto', alto=420,
         intro='Quién usa el sistema y con qué servicios se comunica.',
         cajas=[(35,160,180,90,'persona','Estudiante','Consulta el aula|Estudia con las fuentes'),
                (315,60,270,84,'externo','Telegram','Canal de consulta y respuesta'),
                (315,205,270,108,'interno','Sistema de estudios','Reportes de aula|Sincronización de materiales|Preparación de estudio local'),
                (770,100,225,90,'externo','Moodle UNJBG','Cursos, tareas y archivos publicados'),
                (770,285,225,90,'externo','NotebookLM','Cuaderno por curso y fuentes')],
         flechas=[('215,178 250,178 250,105 315,105',242,95,'Pregunta y lee'),
                  ('450,144 450,205',533,178,'Consulta / reporte'),
                  ('585,230 690,230 690,145 770,145',676,132,'Consulta y descarga'),
                  ('585,275 690,275 690,330 770,330',681,354,'Sube y verifica fuentes'),
                  ('215,221 315,221',264,208,'Prepara por CLI'),
                  ('125,250 125,388 880,388 880,375',445,377,'Abre los cuadernos para estudiar')],
         limites=[], notas=['El profesor publica en Moodle. No hay un aviso de Moodle a la PC: el sistema vuelve a consultar el inventario.',
                             'La preparación local no llama a Gemini, NotebookLM ni Google Docs. El piloto de PDF es independiente.']),
    dict(id='contenedores', nivel='C4 · Nivel 2', titulo='Contenedores', alto=565,
         intro='Programas y almacenes que participan. Aquí «contenedor» no implica Docker.',
         limites=[(240,45,520,482,'SISTEMA DE ESTUDIOS · PROYECTO LOCAL')],
         cajas=[(20,100,190,80,'externo','Hermes Gateway','Telegram + skill estudios-aula'),
                (20,345,190,80,'externo','Programador de Windows','Tarea cada hora · pythonw.exe'),
                (280,100,220,80,'interno','Consulta del aula','Python · aula.py'),
                (535,100,185,80,'datos','Formato del reporte','JSON editable'),
                (280,200,220,72,'interno','Preparación manual','Python · study_prepare.py'),
                (535,200,200,72,'datos','Paquete de estudio','Originales + Markdown + JSON'),
                (280,345,220,80,'interno','Sincronizador','Python · notebook_sync.py'),
                (530,345,200,80,'datos','Estado local','JSON + directorios temporales'),
                (800,90,215,90,'externo','Moodle UNJBG','HTTPS / servicios web'),
                (800,435,215,90,'externo','NotebookLM','HTTPS / OAuth de Google')],
         flechas=[('210,140 280,140',245,128,'CLI'),('500,140 535,140',518,128,'Lee'),
                  ('210,385 280,385',245,373,'Inicia'),('500,385 530,385',515,371,'JSON'),
                  ('490,100 490,79 780,79 780,120 800,120',639,69,'Consulta por adaptador Moodle'),
                  ('500,234 535,234',517,223,'Escribe'),
                  ('392,272 392,287 868,287 868,180',635,282,'Solo con módulo Moodle'),
                  ('450,345 450,315 930,315 930,180',680,305,'Inventaría y descarga por adaptador Moodle'),
                  ('390,425 390,480 800,480',633,468,'Administra cuadernos y verifica fuentes')],
         notas=['Los scripts usan clientes HTTP del propio proyecto. No necesitan un servidor MCP para consultar Moodle.',
                 'La consulta normal de Telegram es en vivo. El estado local del sincronizador no es una caché de reportes.']),
    dict(id='consulta', nivel='C4 · Nivel 3A', titulo='Componentes de la consulta', alto=430,
         intro='Zoom dentro de aula.py: consultar el estado no modifica Moodle.',
         limites=[(205,48,590,355,'CONTENEDOR · AULA.PY')],
         cajas=[(23,121,155,76,'externo','Skill en Hermes','Argumentos CLI'),
                (230,121,170,76,'interno','Entrada','main · argparse'),
                (460,121,275,76,'interno','Consulta y filtros','query · curso, estado, fecha, tipo'),
                (230,282,170,76,'interno','Reporte','line · material_lines'),
                (460,282,275,76,'datos','Formato','config/aula-formato.json'),
                (825,121,190,76,'externo','Adaptador Moodle','Cursos, secciones y estados')],
         flechas=[('178,158 230,158',205,146,'CLI'),('400,158 460,158',430,146,'Filtros'),
                  ('735,158 825,158',780,146,'Pide datos'),
                  ('315,282 315,197',360,248,'Devuelve texto'),
                  ('520,197 520,248 350,248 350,282',456,235,'Filas filtradas'),
                  ('460,320 400,320',430,307,'Plantilla')],
         notas=['Solo una vista con tareas consulta estados de entrega. Para vencimientos se usa la fecha de Moodle en hora de Perú, no el título.',
                 'El reporte vuelve al chat. Los filtros y la composición del reporte se ejecutan en Python, no en el modelo.']),
    dict(id='sync', nivel='C4 · Nivel 3B', titulo='Componentes de la sincronización', alto=610,
         intro='Zoom dentro de notebook_sync.py: qué decide el script y dónde deja evidencia.',
         limites=[(215,45,565,518,'CONTENEDOR · NOTEBOOK_SYNC.PY')],
         cajas=[(20,100,170,76,'externo','Programador','Inicio de la ejecución'),
                (250,100,215,76,'interno','Orquestación','sync · bloqueo contra solapamiento'),
                (550,100,195,76,'interno','Inventario','inventory · archivos visibles'),
                (250,265,215,76,'interno','Versión y cotejo','version_key · match_source'),
                (550,265,195,76,'interno','Preparación y carga','Temporal · MIME · cuaderno'),
                (250,435,215,76,'datos','Registro local','fuentes.json · última ejecución'),
                (550,435,195,76,'interno','Verificación','sources_of · estado de fuente'),
                (820,100,192,76,'externo','Adaptador Moodle','Archivos y adjuntos publicados'),
                (820,345,192,76,'externo','Adaptador NotebookLM','Cuadernos y fuentes · OAuth')],
         flechas=[('190,138 250,138',219,125,'Lanza'),('465,138 550,138',508,125,'Revisa'),
                  ('745,138 820,138',783,125,'Consulta'),
                  ('647,176 647,222 360,222 360,265',512,209,'Inventario del curso'),
                  ('465,303 550,303',508,290,'Solo nuevas'),
                  ('745,303 785,303 785,368 820,368',836,293,'Sube'),
                  ('647,341 647,435',700,396,'ID recibido'),
                  ('745,474 806,474 806,397 820,397',833,492,'Lee fuentes'),
                  ('550,474 465,474',507,461,'Persiste'),
                  ('325,435 325,341',293,394,'IDs')],
         notas=['No se crea un cuaderno para un curso sin material compatible preparado. Los ZIP/RAR se abren en temporales: imágenes a PDF y texto técnico a Markdown.',
                 'Una fuente existente se contrasta con NotebookLM. Si falta la referencia local, se busca por su nombre estable en el cuaderno.']),
    dict(id='preparacion', nivel='C4 · Nivel 3C', titulo='Componentes de la preparación local', alto=445,
         intro='Zoom dentro de study_prepare.py: una entrada, un paquete, sin modelo.',
         limites=[(220,45,565,355,'CONTENEDOR · STUDY_PREPARE.PY')],
         cajas=[(20,105,170,80,'persona','Estudiante','CLI manual'),
                (240,105,220,80,'interno','Seleccionar entrada','main · local_input · moodle_entry'),
                (540,105,220,80,'interno','Inventariar y copiar','prepare · archive_units'),
                (540,283,220,80,'interno','Extraer por unidad','read_units · pdf_pages · ocr_image'),
                (240,283,220,80,'datos','Paquete local','JSON, Markdown y prompts'),
                (815,105,205,80,'externo','Adaptador Moodle','Solo modo módulo · lectura'),
                (815,283,205,80,'externo','Lectores locales','PyMuPDF · WinRT OCR')],
         flechas=[('190,145 240,145',215,134,'CLI'),('460,145 540,145',500,134,'Originales'),
                  ('345,105 345,90 900,90 900,105',630,86,'Resuelve y descarga solo el módulo'),
                  ('650,185 650,283',688,238,'Unidades'),('760,320 815,320',787,307,'Lee'),
                  ('540,320 460,320',500,307,'Registra')],
         notas=['Conserva nombres, posiciones de archivo y orden de lectura natural de miembros. Marca lo no extraído; no certifica cobertura pedagógica.',
                'La entrega a A y B es manual. B recibe originales, extracción y borrador, no el cuaderno. No se activa el análisis periódico ni la publicación.']),
    dict(id='codigo', nivel='C4 · Nivel 4', titulo='Código: detección de una versión nueva', alto=312,
         intro='Vista de código acotada a la decisión de subir o reutilizar una fuente. Los nombres corresponden a funciones reales.',
         limites=[],
         cajas=[(20,130,190,80,'interno','inventory(...)','Lee archivos y metadatos'),
                (270,130,190,80,'interno','version_key(...)','SHA-256: curso, URL y versión'),
                (520,130,205,80,'interno','match_source(...)','Busca por ID o nombre estable'),
                (785,65,230,80,'datos','Reutilizar fuente','Si existe, registra referencia'),
                (785,203,230,80,'interno','subir(...) → sources_of(...)','Si falta, sube y verifica')],
         flechas=[('210,170 270,170',240,157,'Datos'),('460,170 520,170',490,157,'Clave'),
                  ('725,156 755,156 755,105 785,105',755,93,'Existe'),
                  ('725,187 755,187 755,242 785,242',754,261,'Falta')],
         notas=['La clave usa el hash de contenido si Moodle lo proporciona, además de fecha de modificación y tamaño. No descarga todo para comparar contenido.',
                 'El nombre de recuperación se deriva de la clave. Si una carga se interrumpe, la siguiente revisión puede localizar la fuente existente.']),
    dict(id='publicador', nivel='C4 · Nivel 3D', titulo='Componentes de la publicación', alto=400,
         intro='Zoom dentro de publicador_unico.py (ADR 0020): un solo módulo publica, verifica y registra, sin imprimir cuerpos.',
         limites=[(20,110,980,230,'Límite del publicador único')],
         cajas=[(40,145,200,80,'interno','leer_entrada(...)','Manifiesto, cotejo y SHA-256'),
                (280,145,200,80,'interno','construir_filas(...)','Markdown → filas tipadas'),
                (520,145,210,80,'interno','aplicar(...)','Inserta con requiredRevisionId'),
                (770,145,210,80,'datos','publicaciones.json','Ancla, hash y conteos'),
                (280,265,200,60,'interno','local_state.salida(...)','Recibo de 4 KB como máximo'),
                (520,265,210,60,'externo','Google Docs','Se relee para verificar')],
         flechas=[('240,185 280,185',254,172,'Lee'),('480,185 520,185',494,172,'Estila'),
                  ('730,185 770,185',744,172,'Registra'),('625,225 625,265',655,250,'Recibo'),
                  ('480,295 520,295',494,282,'Coteja')],
         notas=['No hay siete publicadores: los lotes antiguos se conservan solo como respaldo. Un cambio en docs-formato.json se aplica a todas las entradas.',
                'Si el hash y la huella de estilos coinciden con el registro, la operación responde «ya vigente» sin abrir el documento.']),
    dict(id='classroom', nivel='C4 · Nivel 3E', titulo='Componentes de Classroom', alto=470,
         intro='Zoom en el flujo de Google Classroom: un cuaderno por curso y un paquete por semana SXX.',
         limites=[(210,45,590,345,'CONTENEDOR · FLUJO CLASSROOM')],
         cajas=[(20,105,170,80,'persona','Estudiante','CLI manual'),
                (230,105,220,80,'interno','Cliente Classroom','courseWork + Materiales'),
                (500,105,250,80,'externo','Google Classroom','Cursos y publicaciones'),
                (230,285,220,80,'interno','Cuadernos','classroom_notebooks.py'),
                (500,285,250,80,'datos','Paquete semanal','entry_key classroom:curso:SXX'),
                (830,105,200,80,'externo','NotebookLM','Cuaderno por curso · sin fuentes'),
                (830,285,200,80,'externo','Drive','Exporta Docs, Slides y PDF')],
         flechas=[('190,145 230,145',210,133,''),('450,145 500,145',475,133,'Solo lectura'),
                  ('625,185 625,285',672,238,'Exporta adjuntos'),
                  ('340,185 340,285',385,238,'Nombre exacto'),
                  ('450,325 450,243 930,243 930,185',800,232,'Crea cuaderno'),
                  ('750,325 830,325',790,313,'Exporta')],
         notas=['Los anuncios y las publicaciones sin SXX se omiten; todos los adjuntos de una semana forman una sola entrada deduplicada por ID de Drive.',
                'El paquete se analiza con los mismos prompts A/B y se publica con publicador_unico; el registro usa entry_key. No hay tarea programada.'])
]

PALETA = {'persona': ('#112a3c', '#7dd3fc'), 'interno': ('#102b2a', '#6ee7b7'),
          'datos': ('#252142', '#c4b5fd'), 'externo': ('#212b3a', '#94a3b8')}


def diagrama(v):
    name = v['id']
    a = [f'<svg viewBox="0 0 1040 {v["alto"]}" role="img" aria-labelledby="svg-{name}">',
         f'<title id="svg-{name}">{escape(v["titulo"])}</title>',
         f'<defs><marker id="a-{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#a5bed5"/></marker></defs>']
    for x, y, w, h, title in v['limites']:
        a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" class="limite"/><text x="{x+17}" y="{y+26}" class="limtxt">{escape(title)}</text>')
    for pts, _, _, _ in v['flechas']:
        a.append(f'<polyline points="{pts}" class="flecha" marker-end="url(#a-{name})"/>')
    for x, y, w, h, kind, title, desc in v['cajas']:
        fill, stroke = PALETA[kind]
        mid = x + w / 2
        a.append(f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/><text x="{mid}" y="{y+31}" class="nodo">{escape(title)}</text>')
        for i, line in enumerate(desc.split('|')):
            a.append(f'<text x="{mid}" y="{y+52+17*i}" class="detalle">{escape(line)}</text>')
        a.append('</g>')
    for _, x, y, text in v['flechas']:
        a.append(f'<text x="{x}" y="{y}" class="relacion">{escape(text)}</text>')
    return ''.join(a) + '</svg>'


CSS = '''
:root{color-scheme:dark;--bg:#0b1220;--panel:#121c2d;--ink:#ebf4ff;--muted:#b2c4d9;--line:#30445f;--accent:#7dd3fc}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:1140px;margin:auto;padding:clamp(16px,4vw,44px)}h1,h2,h3,p{margin:0 0 .65em}h1{font-size:clamp(2rem,5vw,3.5rem);line-height:1.04;letter-spacing:-.05em}h2{font-size:1.57rem;line-height:1.2}nav{display:flex;flex-wrap:wrap;gap:.5rem;margin:1.3rem 0 1.8rem}nav a,.pill{border:1px solid var(--line);border-radius:30px;padding:.35rem .72rem;text-decoration:none}a{color:var(--accent)}a:hover{text-decoration:underline}.eyebrow{font-size:.78rem;font-weight:750;letter-spacing:.13em;text-transform:uppercase;color:var(--accent)}.muted,figcaption{color:var(--muted)}section{margin:0 0 1.5rem;padding:clamp(12px,2vw,24px);background:var(--panel);border:1px solid var(--line);border-radius:15px;scroll-margin:1rem}figure{margin:1rem 0 .5rem}.grafico{overflow:auto;border:1px solid #273852;border-radius:11px;background-color:#0b1424;background-image:linear-gradient(#263c5540 1px,transparent 1px),linear-gradient(90deg,#263c5540 1px,transparent 1px);background-size:26px 26px}svg{width:100%;min-width:760px;display:block}.limite{fill:#17304750;stroke:#7399bb;stroke-dasharray:7 5}.limtxt{fill:#9bc3e4;font-size:12px;font-weight:750;letter-spacing:.08em}.flecha{stroke:#a5bed5;stroke-width:1.65;fill:none;stroke-linejoin:round}.nodo,.detalle,.relacion{text-anchor:middle}.nodo{fill:#f3f8ff;font-size:15px;font-weight:720}.detalle{fill:#c7d5e6;font-size:12px}.relacion{fill:#d8e9fa;font-size:11px;paint-order:stroke;stroke:#0b1424;stroke-width:5;stroke-linejoin:round}.leyenda{display:flex;flex-wrap:wrap;gap:.5rem .9rem;margin:0 0 1.25rem}.pill{font-size:.81rem}.persona{color:#7dd3fc}.interno{color:#6ee7b7}.datos{color:#c4b5fd}.externo{color:#b8c6da}li{padding:.16rem 0}ol,ul{margin:.55rem 0;padding-left:1.3rem}figcaption{font-size:.9rem;margin-top:.65rem}code{overflow-wrap:anywhere;color:#d5c4fc}.doble{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:1rem}.doble article{border:1px solid var(--line);border-radius:10px;padding:1rem}footer{color:var(--muted);font-size:.87rem}summary{cursor:pointer;color:var(--accent)}:focus-visible{outline:2px solid var(--accent);outline-offset:3px}@media print{*{print-color-adjust:exact;-webkit-print-color-adjust:exact}main{max-width:none;padding:8mm}section{break-inside:avoid}svg{min-width:0}nav{display:none}}
'''


def render():
    nav = ''.join(f'<a href="#{v["id"]}">{escape(v["titulo"])}</a>' for v in VISTAS)
    sections = []
    for v in VISTAS:
        notes = ''.join(f'<li>{escape(x)}</li>' for x in v['notas'])
        flow = ('<p><a href="../flujos/05-preparacion-hibrida-local.svg">Flujo de preparación híbrida (ADR 0011)</a></p>'
                if v['id'] == 'preparacion' else '')
        sections.append(f'<section id="{v["id"]}"><p class="eyebrow">{v["nivel"]}</p><h2>{escape(v["titulo"])}</h2><p class="muted">{escape(v["intro"])}</p><figure><div class="grafico" role="region" aria-label="Diagrama; desplazamiento horizontal si es necesario" tabindex="0">{diagrama(v)}</div><figcaption><ul>{notes}</ul>{flow}</figcaption></figure></section>')
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Arquitectura C4 · Sistema de estudios</title><style>{CSS}</style><main>
<header><p class="eyebrow">Documentación · Estado implementado</p><h1>Arquitectura del sistema de estudios</h1><p class="muted">De la consulta en Telegram al archivo visible como fuente en NotebookLM. En pantallas pequeñas, desliza los diagramas horizontalmente.</p></header>
<nav aria-label="Vistas">{nav}<a href="#ejecucion">Ejecución y límites</a></nav>
<div class="leyenda" aria-label="Leyenda"><span class="pill persona">Persona</span><span class="pill interno">Software del proyecto</span><span class="pill datos">Archivo o estado</span><span class="pill externo">Herramienta o servicio externo al proyecto</span><span class="pill">→ Usa / envía · Marco punteado: alcance del zoom</span></div>
{''.join(sections)}
<section id="ejecucion"><p class="eyebrow">Vista complementaria</p><h2>Ejecución y límites</h2><div class="doble">
<article><h3>Consulta en Telegram</h3><ol><li>Hermes interpreta la solicitud.</li><li><code>aula.py</code> obtiene y filtra datos de Moodle.</li><li>El script arma el texto; Hermes lo devuelve al chat.</li></ol><p>El chat usa el modelo de Hermes. El script no llama a Gemini.</p></article>
<article><h3>Sincronización por hora</h3><ol><li>Windows arranca <code>notebook_sync.py</code> si la sesión y la red están disponibles.</li><li>El script compara, descarga en temporal y sube solo lo pendiente.</li><li>Verifica el estado remoto y escribe el informe local.</li></ol><p>Sin modelo de chat. Si la PC estuvo apagada, retoma al completarse una próxima revisión, siempre que el archivo siga visible.</p></article></div>
<details open><summary>Dónde mirar en el proyecto</summary><ul>
<li>Proyecto en Documentos: <code>scripts/</code>, <code>config/aula-formato.json</code> y <code>docs/</code>.</li>
<li>Perfil de Hermes: skill <code>estudios-aula</code> y acceso local configurado. Las credenciales no aparecen en este documento.</li>
<li>Clientes y persistencia propios: <code>scripts/moodle_client.py</code>, <code>scripts/notebook_client.py</code> y <code>scripts/local_state.py</code>. No se importa ni se lee el workspace anterior.</li>
<li>Fuera de OneDrive: <code>%LOCALAPPDATA%/hermes_IA_sistema_estudios/notebooklm</code> guarda <code>fuentes.json</code>, <code>ultima-ejecucion.json</code> y los temporales de descarga.</li>
</ul></details><article><h3>Piloto manual de estudio (ADR 0010)</h3><p>PDFs seleccionados de un curso → <code>study_pilot</code> → Gemini: extracción, explicación y revisión en solicitudes independientes → artefacto local revisado → <code>study_publish</code> con confirmación → Google Docs. Contexto complementario: extracto manual, sin consultar ni modificar NotebookLM. Código verificado localmente; falta prueba real.</p><p><a href="../flujos/04-piloto-estudio.svg">Diagrama del piloto</a></p></article><details open><summary>Qué no está implementado</summary><ul><li>La caché de consultas de aula sigue siendo una propuesta (ADR 0006).</li><li>El análisis automático, la consulta directa del contexto de NotebookLM y el soporte de otros formatos no están activos en el piloto.</li><li>La sincronización procesa ZIP/RAR sin ejecutar su contenido; no abre comprimidos anidados ni descarga archivos desde enlaces externos. No envía tareas ni elimina fuentes automáticamente.</li></ul></details>
<article><h3>Publicación bajo demanda (ADR 0012 y 0017)</h3><p>La cola local valida módulos explícitos de Sistemas Operativos y retoma cada etapa. A y B se lanzan por separado. El empaquetador y el renderizador local admiten recursos legados y carpetas con varios adjuntos, una sección por entrada y figuras privadas. La prueba de carpetas es offline; no actualiza el despliegue ni escribe en Google Docs.</p><p><a href="../flujos/06-publicacion-bajo-demanda.svg">Flujo de publicación</a> · <a href="../adr/0017-publicacion-carpetas-moodle.md">ADR 0017</a></p></article>
</section><footer>Fuente editable: <code>docs/c4/generar.py</code> · <a href="../adr/README.md">Índice de ADR</a> (desde el proyecto) · Lectura offline, sin scripts en el navegador.</footer></main></html>'''


if __name__ == '__main__':
    out = Path(__file__).with_name('arquitectura-c4.html')
    out.write_text(render(), encoding='utf-8')
    print(out)
