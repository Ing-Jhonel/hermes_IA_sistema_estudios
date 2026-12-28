"""Autoriza escritura de Drive (scope `drive`) para la cuenta institucional y guarda el token.

Adapta el patrón de `classroom_auth.py` (skill google-classroom) cambiando los scopes.
Escribe la URL de consentimiento en drive_write_url.txt (junto a este script) e imprime
URL_READY; espera el código en http://localhost:8765 y guarda el token en
drive-write-jgapazap.json. Requiere google-auth-oauthlib en el mismo intérprete.
"""
import json, os, sys, threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

os.environ['OAUTHLIB_RELAX_TOKEN_SCOPE'] = '1'
from google_auth_oauthlib.flow import InstalledAppFlow

PORT = 8765
SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/userinfo.email',
    'openid',
]

base = Path(os.environ['LOCALAPPDATA']) / 'hermes_IA_sistema_estudios' / 'auth'
src = json.loads((base / 'drive-docs-jgapazap-picker.json').read_text(encoding='utf-8'))
client = {
    'installed': {
        'client_id': src['client_id'],
        'client_secret': src['client_secret'],
        'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
        'token_uri': src.get('token_uri', 'https://oauth2.googleapis.com/token'),
        'redirect_uris': [f'http://localhost:{PORT}/'],
    }
}
flow = InstalledAppFlow.from_client_config(client, SCOPES)
flow.redirect_uri = f'http://localhost:{PORT}/'
url, state = flow.authorization_url(access_type='offline', prompt='consent')
Path(__file__).with_name('drive_write_url.txt').write_text(url, encoding='utf-8')
print('URL_READY', flush=True)

result = {}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        result['code'] = (q.get('code') or [None])[0]
        result['error'] = (q.get('error') or [None])[0]
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        msg = ('Acceso concedido. Ya puedes cerrar esta ventana.' if result['code']
               else 'No se concedio el acceso.')
        self.wfile.write(('<html><body><h3>' + msg + '</h3></body></html>').encode('utf-8'))
        threading.Thread(target=self.server.shutdown).start()

    def log_message(self, *a):
        pass


srv = HTTPServer(('127.0.0.1', PORT), H)
srv.timeout = 1
while not result.get('code') and not result.get('error'):
    srv.handle_request()
srv.server_close()
if not result.get('code'):
    print('ERROR', result.get('error'), flush=True)
    sys.exit(1)

flow.fetch_token(code=result['code'])
creds = flow.credentials
dest = base / 'drive-write-jgapazap.json'
dest.write_text(json.dumps({
    'account': '',
    'client_id': src['client_id'],
    'client_secret': src['client_secret'],
    'refresh_token': creds.refresh_token,
    'token': creds.token,
    'token_uri': 'https://oauth2.googleapis.com/token',
    'scopes': list(creds.scopes or SCOPES),
    'universe_domain': 'googleapis.com',
    'expiry': creds.expiry.isoformat() if creds.expiry else None,
}, ensure_ascii=False, indent=2), encoding='utf-8')
print('TOKEN_SAVED', dest.name, flush=True)
