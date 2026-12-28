"""Genera diagramas SVG por función; los trazos y textos se editan aquí."""
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent
W, H = 1420, 660
COLORES = {
    'canal': ('#008ba6', '#ffffff', '#ffffff', 'none'),
    'hermes': ('#525252', '#ffffff', '#ffffff', 'none'),
    'skill': ('#8751f7', '#ffffff', '#ffffff', 'none'),
    'script': ('#2106a6', '#ffffff', '#ffe06a', 'none'),
    'evento': ('#ff8021', '#171717', '#171717', 'none'),
    'estado': ('#b6b6b6', '#171717', '#171717', 'none'),
    'api': ('#ffffff', '#171717', '#c54c06', '#6b6b6b'),
}


def text(x, y, value, size=18, color='#171717', bold=False, anchor='middle', extra=''):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'fill="{color}" font-weight="{700 if bold else 400}" {extra}>{escape(value)}</text>')


def box(x,y,w,h,kind,title,sub,body=()):
    fill, ink, accent, stroke = COLORES[kind]
    mid=x+w/2
    parts=[f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{stroke}"/>']
    parts += [text(mid,y+31,title,22,ink,True),text(mid,y+56,sub,19,accent,True)]
    parts += [text(mid,y+82+19*i,s,14,ink) for i,s in enumerate(body)]
    return ''.join(parts)


def arrow(d, x, y, label, dashed=False, anchor='middle'):
    path=f'<path d="{d}" fill="none" stroke="#171717" stroke-width="3.4" stroke-linejoin="round" stroke-linecap="round" marker-end="url(#punta)"'
    path += ' stroke-dasharray="13 8"' if dashed else ''
    labels=''.join(text(x,y+18*i,line,16,'#171717',anchor=anchor,extra='class="etiqueta"') for i,line in enumerate(label.split('|')))
    return path+'/>'+labels


def draw(title, subtitle, boxes, arrows, footer, extra=''):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="titulo">'
            f'<title id="titulo">{escape(title)}</title>'
            '<style>text{font-family:system-ui,Segoe UI,Arial,sans-serif}.etiqueta{paint-order:stroke;stroke:white;stroke-width:6;stroke-linejoin:round}</style>'
            '<defs><marker id="punta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L10 5L0 10z" fill="#171717"/></marker></defs>'
            f'<rect width="{W}" height="{H}" fill="white"/>'
            +text(28,42,title,31,bold=True,anchor='start')+text(30,72,subtitle,16,color='#525252',anchor='start')
            +''.join(arrow(*a) for a in arrows)+extra+''.join(box(*b) for b in boxes)
            +'<path d="M30 608H1390" stroke="#d6d6d6"/>'
            +text(30,638,footer,15,color='#3a3a3a',anchor='start')+'</svg>')


FIGURES = {
'01-consulta-aula': draw('Mostrar tareas, archivos e información general del aula virtual',
    '01  ·  Consulta desde Telegram  ·  Solo lectura',
    [(28,205,180,135,'canal','Estudiante','Telegram',('Envía una pregunta','y recibe el listado.')),
     (300,205,190,135,'hermes','Hermes AI','Agente',('Interpreta lo pedido','y elige argumentos.')),
     (600,205,190,135,'script','Consulta del aula','aula.py',('Aplica filtros y','compone el reporte.')),
     (885,205,210,135,'script','Cliente de Moodle','moodle_client.py',('Pide cursos, secciones,','tareas y estados.')),
     (1190,205,202,135,'api','API de Moodle','Aula virtual UNJBG',('Devuelve los datos','autorizados.')),
     (288,450,214,110,'skill','Instrucciones','estudios-aula',('Define los filtros y la salida.',)),
     (581,450,228,110,'estado','Formato editable','aula-formato.json',('Iconos, títulos y enlaces.',))],
    [('M208 238H300',254,223,'Solicitud'),('M300 307H208',254,333,'Reporte'),
     ('M490 238H600',545,223,'Ejecuta CLI'),('M600 307H490',545,333,'Texto listo'),
     ('M790 238H885',837,223,'Pide datos'),('M885 307H790',837,333,'Datos'),
     ('M1095 238H1190',1142,223,'Consulta'),('M1190 307H1095',1142,333,'Responde'),
     ('M395 340V450',453,395,'Lee la skill'),('M695 340V450',759,395,'Lee la plantilla')],
    'Hermes interpreta la solicitud. Python filtra y arma el reporte sin llamar a Gemini ni enviar entregas.',
    '<circle cx="395" cy="156" r="36" fill="#525252"/>'),
'02-detectar-archivos': draw('Detectar archivos nuevos o actualizados en el aula virtual',
    '02  ·  Revisión programada  ·  Inventario y comparación',
    [(28,160,188,132,'evento','Programador','Tarea de Windows',('Revisa cada hora, con','sesión abierta y red.')),
     (325,160,214,132,'script','Sincronizador','notebook_sync.py',('Enumera archivos','y sus versiones.')),
     (660,160,222,132,'script','Cliente de Moodle','moodle_client.py',('Recursos, carpetas y','adjuntos de tareas.')),
     (1060,160,290,132,'api','API de Moodle','Aula virtual UNJBG',('Devuelve inventario publicado','y metadatos de cada archivo.')),
     (55,450,230,120,'estado','Registro local','fuentes.json',('Versión → IDs de cuaderno','y fuente ya registrada.')),
     (350,450,252,120,'script','Comparar versión','version_key · match_source',('Comprueba el ID registrado','o el nombre estable.')),
     (740,450,235,120,'api','API de NotebookLM','Cuadernos y fuentes',('Lista las fuentes del','cuaderno del curso.')),
     (1090,450,265,120,'evento','Resultado','Enviar solo si falta',('Si ya existe, se omite la carga.','Si falta y es compatible → 03.'))],
    [('M216 223H325',270,207,'Ejecuta'),('M539 199H660',600,184,'Pide archivos'),
     ('M660 259H539',598,282,'Inventario'),('M882 199H1060',971,184,'Solicita inventario'),
     ('M1060 259H882',970,282,'Devuelve metadatos'),
     ('M430 292V448',516,362,'Identifica curso, URL|y versión del archivo'),
     ('M350 510H285',318,493,'Lee'),
     ('M602 480H740',670,464,'Busca fuente'),('M740 538H602',670,561,'Devuelve fuente'),
     ('M520 450V404Q520 384 540 384H1202Q1222 384 1222 404V450',885,370,'Decide si debe subirlo',True)],
    'No hay webhook ni watcher en el flujo nuevo: si la PC estuvo apagada, el archivo se detecta al completar otra revisión.'),
'03-preparar-y-subir': draw('Preparar y subir cada archivo al cuaderno de su curso',
    '03  ·  Importación a NotebookLM  ·  Carga y verificación',
    [(32,140,215,126,'api','API de Moodle','Descarga autorizada',('Entrega el archivo','publicado en el curso.')),
     (360,140,242,126,'script','Preparar archivo','notebook_sync.py',('Descarga el archivo','compatible y decide el formato.')),
     (740,140,230,126,'estado','Carpeta temporal','Archivo de trabajo',('No es una biblioteca local.','Se limpia al terminar.')),
     (1100,140,286,126,'script','Conversión de Excel','preparar_archivo()',('XLSX/XLSM → Markdown.','Solo hojas visibles; sin macros.')),
     (360,424,242,135,'script','Cliente de carga','notebook_client.py',('Reutiliza o crea el cuaderno','con el nombre exacto del curso.')),
     (740,424,230,135,'script','Verificación','sources_of()',('Comprueba ID de fuente','y su estado remoto.')),
     (32,424,215,135,'api','API de NotebookLM','Fuentes del cuaderno',('Recibe el archivo.','Devuelve ID y estado.')),
     (1100,424,286,135,'estado','Registro de resultados','JSON local',('fuentes.json guarda los IDs.','ultima-ejecucion.json da el resumen.'))],
    [('M360 174H247',302,157,'Solicita'),('M247 231H360',302,254,'Entrega'),
     ('M602 205H740',671,189,'Guarda temporal'),('M970 175H1100',1034,157,'Si es Excel',True),
     ('M1100 239H970',1035,263,'Devuelve .md',True),
     ('M828 266V321Q828 340 809 340H500Q480 340 480 360V424',654,324,'Usa el archivo preparado'),
     ('M360 463H247',304,445,'Sube fuente'),('M247 522H360',303,544,'Devuelve ID'),
     ('M602 494H740',669,478,'ID recibido'),('M970 494H1100',1035,477,'Registra'),
     ('M855 559V570Q855 589 836 589H159Q140 589 140 570V559',500,581,'Vuelve a consultar el estado de la fuente',True)],
    'Se registra la fuente si NotebookLM la confirma activa o en procesamiento. ZIP/RAR: se importa su contenido legible, no el archivo comprimido.'),
 '04-piloto-estudio': draw(
    '04  ·  Análisis de materiales  ·  Piloto manual',
    'Un curso, PDFs explícitos y publicación aprobada. Sin activar el automático.',
    [(32,130,240,125,'api','PDFs del curso','Moodle o archivos locales',('Solo la selección','autorizada.')),
     (375,130,265,125,'script','Piloto manual','Agrupa por actividad',('Prepara manifiesto','y prompts editables.')),
     (850,130,260,125,'api','Gemini','Tres llamadas aisladas',('Extrae, explica','y revisa.')),
     (375,420,265,125,'estado','Artefacto local','Un árbol revisado',('Esquema y explicaciones','alineados.')),
     (850,420,260,125,'api','Google Docs','Carpeta del curso',('Escribe y verifica','solo tras aprobación.'))],
    [('M272 192H375',324,174,'PDFs'),('M640 165H850',745,147,'Prompts y PDF'),
     ('M850 222H640',745,246,'Resultado revisado'),('M507 255V420',507,335,'Valida y guarda'),
     ('M640 483H850',745,465,'Si se confirma',True)],
    'NotebookLM no recibe cargas. El contexto complementario puede suministrarse como extracto manual.'),
 '05-preparacion-hibrida-local': draw(
    '05  ·  Preparar una entrada de estudio sin IA',
    'ADR 0011  ·  Ejecución manual  ·  Solo lectura de Moodle, si se selecciona',
    [(30,135,240,120,'canal','Estudiante','Selecciona una entrada',('Curso + módulo, o curso,','título y originales locales.')),
     (390,135,275,120,'script','Preparador','study_prepare.py',('Reúne originales y valida','el inventario ZIP/RAR.')),
     (805,135,245,120,'script','Extracción local','PDF · WinRT · texto',('Capa PDF o OCR si falta.','OCR directo en imágenes.')),
     (390,416,275,135,'estado','Paquete local','Manifiesto + Markdown',('Originales, incidencias,','plantilla visual y tres prompts.')),
     (805,416,245,135,'hermes','A · Redactor','Paso manual posterior',('Índice y borrador; fichas','desde los originales.')),
     (1170,416,220,135,'hermes','B · Revisor','Contexto separado',('Coteja el borrador','sin acceso al cuaderno.'))],
    [('M270 195H390',330,178,'CLI explícita'),('M665 195H805',735,178,'Unidades seguras'),
     ('M930 255V318H527V416',742,302,'Texto, método e incidencias'),
     ('M665 482H805',735,466,'Entrega manual',True),('M1050 482H1170',1110,448,'Borrador +|originales + texto',True)],
    'A puede cotejar una figura difícil con el cuaderno exacto del curso. B revisa visuales informativos y extracciones dudosas en el original.'),
 '06-publicacion-bajo-demanda': draw(
    '06  ·  Publicación de apuntes bajo demanda',
    'ADR 0020  ·  Publicador único  ·  Registro por hash y recibo',
    [(25,135,220,130,'canal','Estudiante','Sistemas Operativos',('Elige módulos','explícitamente.')),
     (340,135,270,130,'script','Publicador único','publicador_unico.py',('Plan, apply y verificación','con recibo corto.')),
     (725,135,265,130,'hermes','A y B','Sesiones separadas',('A puede usar NotebookLM.','B coteja originales.')),
     (725,410,265,130,'script','Empaquetador','study_package.py',('Recursos y carpetas;','figuras privadas.')),
     (1095,410,290,130,'api','Google Docs','REST + registro',('Inserta con revisión,','relee y registra ancla.'))],
    [('M245 200H340',292,181,'Selección'),('M610 200H725',668,181,'Entrega manual',True),
     ('M857 265V410',857,332,'Revisión validada',True),('M990 475H1095',1042,445,'Anexo',True)],
    'Sin disparadores ni otros cursos. El registro evita releer el documento cuando el hash no cambió.'),
 '07-classroom-semanas': draw(
    '07  ·  Google Classroom: cuadernos y semanas SXX',
    'ADR 0021  ·  Solo lectura de Classroom  ·  Un paquete por semana',
    [(28,150,250,130,'api','Google Classroom','Tareas + Materiales',('Trabajo en clase publicado;','anuncios excluidos.')),
     (320,150,230,130,'script','Cliente Classroom','classroom_client.py',('Agrupa por SXX y','deduplica adjuntos.')),
     (630,150,250,130,'script','Cuadernos','classroom_notebooks.py',('Un NotebookLM por curso;','las fuentes son manuales.')),
     (960,150,240,130,'script','Preparador','classroom_semanas.py',('study_prepare + exportación','de Docs a .docx.')),
     (960,430,240,135,'hermes','A y B','Redactor · Revisor',('Mismos prompts de Moodle.','B coteja contra originales.')),
     (560,430,250,135,'script','Publicador único','publicador_unico.py',('Clave entry_key;','relee y registra ancla.')),
     (140,430,290,135,'api','Google Docs','Doc privado de apuntes',('Anexa la semana','y verifica por relectura.'))],
    [('M278 215H320',299,200,'Lee'),
     ('M550 195H630',590,180,'Curso'),
     ('M435 280V330H1080V280',757,352,'Adjuntos de la semana SXX'),
     ('M1080 280V430',1145,385,'Paquete'),
     ('M960 497H810',885,480,'Revisión aprobada'),
     ('M560 497H430',495,480,'Publica')],
    'Los cuadernos se crean vacíos; las fuentes se añaden a mano. El análisis A/B, el cotejo y la publicación siguen el flujo de Moodle.'),
}


def generar():
    for name, svg in FIGURES.items():
        (OUT / (name+'.svg')).write_text(svg+'\n',encoding='utf-8')


if __name__=='__main__':
    generar()
