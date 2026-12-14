"""Apply an editable paragraph, table and analysis-divider layout to a Docs body."""
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'docs-formato.json'


def load_layout(path=CONFIG):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def pt(value):
    return {'magnitude': value, 'unit': 'PT'}


def divider(style):
    hex_color = style['color']
    if not re.fullmatch(r'#[a-fA-F0-9]{6}', hex_color):
        raise ValueError('Color del separador no válido.')
    rgb = {k: int(hex_color[i:i+2], 16) / 255 for k, i in zip(('red','green','blue'), (1,3,5))}
    return {'color': {'color': {'rgbColor': rgb}}, 'width': pt(style['grosor_pt']),
            'padding': pt(style['separacion_del_titulo_pt']), 'dashStyle': 'SOLID'}


def paragraphs(nodes, in_table=False):
    for node in nodes:
        if 'paragraph' in node:
            yield node, in_table
        elif 'table' in node:
            for row in node['table']['tableRows']:
                for cell in row['tableCells']:
                    yield from paragraphs(cell['content'], True)


def text(node):
    return ''.join(x.get('textRun', {}).get('content', '') for x in node['paragraph']['elements']).removesuffix('\n')


def requests(nodes, titles, settings):
    """Change only presentation; exact ordered titles identify the analysis boundaries."""
    pars = list(paragraphs(nodes))
    headings = [i for i,(n,cell) in enumerate(pars) if not cell and text(n) in titles]
    if [text(pars[i][0]) for i in headings] != list(titles) or not headings:
        raise ValueError('Los títulos publicados no coinciden con los análisis esperados.')
    sep = settings['separador_analisis']
    out = []
    for i,(node,cell) in enumerate(pars):
        cfg = settings['tablas' if cell else 'parrafo']
        start, end = node.get('startIndex', 1), node['endIndex']
        rng = {'startIndex': start, 'endIndex': end}
        style = {'lineSpacing': round(cfg['interlineado'] * 100, 8), 'spaceBelow': pt(cfg['espacio_despues_pt'])}
        fields = list(style)
        if i in headings:
            fields.append('borderTop')
            if sep['activo'] and (i != headings[0] or sep['antes_del_primero']):
                style['borderTop'] = divider(sep)
        out.append({'updateParagraphStyle': {'range': rng, 'paragraphStyle': style, 'fields': ','.join(fields)}})
        if cell and start < end - 1:
            out.append({'updateTextStyle': {'range': {**rng, 'endIndex': end-1},
                                           'textStyle': {'fontSize': pt(cfg['tamano_pt'])}, 'fields': 'fontSize'}})
    return out
