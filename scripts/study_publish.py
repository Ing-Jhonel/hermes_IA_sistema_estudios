"""Publish one explicitly approved, already reviewed pilot artifact."""
import argparse
import json
import os
import re
from pathlib import Path

from scripts import local_state, study_docs, study_pilot


def run(root, config, key, course, approved, open_session, publish=study_docs.publish):
    if not approved or not re.fullmatch(r'[0-9a-f]{64}', key) or not course.strip():
        raise ValueError('Se requiere curso exacto, clave de artefacto y aprobación explícita.')
    artifact = local_state.read_state(root / f'{key}.json')
    if artifact.get('key') != key or artifact.get('course') != course:
        raise ValueError('No hay un análisis revisado con esa clave para ese curso.')
    folders = local_state.read_state(config)
    folder = folders.get(course)
    if not isinstance(folder, str) or not folder.strip():
        raise ValueError('Falta el enlace de la carpeta del curso en config/drive-cursos.json.')
    with local_state.sync_lock(root / 'publicacion-docs.lock'):
        with open_session() as session:
            return publish(session, folder, artifact)


def open_google_session():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials

    path = os.getenv('STUDIES_DOCS_CREDENTIALS_FILE')
    if not path:
        raise ValueError('Falta configurar la ruta local STUDIES_DOCS_CREDENTIALS_FILE para Drive/Docs.')
    try:
        return AuthorizedSession(Credentials.from_authorized_user_file(path))
    except (OSError, ValueError):
        raise ValueError('No se pudo cargar la autorización local de Drive/Docs.') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--curso', required=True, help='Nombre exacto guardado en el análisis')
    parser.add_argument('--analisis', required=True, help='Clave del análisis revisado')
    parser.add_argument('--confirmar', action='store_true', help='Autoriza escribir ese análisis en el destino configurado')
    args = parser.parse_args()
    try:
        root = Path(os.environ['LOCALAPPDATA']) / 'hermes_IA_sistema_estudios' / 'estudio'
        config = study_pilot.ROOT / 'config' / 'drive-cursos.json'
        print(json.dumps(run(root, config, args.analisis, args.curso, args.confirmar, open_google_session), ensure_ascii=False))
    except (OSError, KeyError, ValueError, RuntimeError, ImportError) as exc:
        parser.exit(1, f'{exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
