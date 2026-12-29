import http.server
import urllib.request
import urllib.error
import urllib.parse
import re
import json
import sys
import os
import time
import base64
import hashlib
import hmac
import secrets
import threading
import mimetypes

PORT = 8000

FF_BIO_KEY = os.environ.get('FF_BIO_KEY', '').strip()
EAT_RUN_API = 'https://apis-temp.lovable.app/api/public/run?eat_token='
JWT_API = 'https://apis-temp.lovable.app/api/public/token?access_token='
JWT_API_BACKUP = 'https://bhuwan-access-to-jwt.vercel.app/token?access_token='
XNF_BIO_API = 'https://xnf-bio-api.vercel.app/bio'
WZ_API = 'https://wzlongsign.vercel.app/updatebio'
FFTOOLS_BIO_API = 'https://www.fftools.site/api/update-bio'
FFUTILS_BIO_API = 'https://bio.ffutils.tech/api/update_bio'
BACKUP_API = 'https://access.killersharmabot.online/access'
PLAYER_INFO_API = 'https://info.xnflive.in/api/public/player-info?uid='
MAX_BIO_LEN = 280
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'

# ---------------------------------------------------------------- paths / store
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(BASE_DIR, 'settings.json')
USERS_FILE = os.path.join(BASE_DIR, 'users.json')
USAGE_FILE = os.path.join(BASE_DIR, 'usage.json')
UPLOADS_DIR = os.path.join(BASE_DIR, 'uploads')
LOCK = threading.Lock()

SESSIONS = {}
SESSION_TTL = 8 * 3600

DEFAULT_LOGO = 'https://plain-apac-prod-public.komododecks.com/202609/10/UJcvrE1pPPPV6GGGwVXK/image.jpg'

DEFAULT_PLATFORMS = [
    {
        'id': 'google',
        'name': 'Google',
        'link': 'https://auth.garena.com/universal/oauth?platform=8&response_type=code&locale=en-SG&client_id=100067&redirect_uri=https%3A%2F%2Fapi.ff.garena.co.id%2Fauth%2Fauth%2Fcallback_n%3Fsite%3Dhttps%3A%2F%2Fapi-discountstore.kiosgamer.gameid.garena.co.id%2Foauth%2Fcallback_redirect%2F',
    },
    {
        'id': 'facebook',
        'name': 'Facebook',
        'link': 'https://auth.garena.com/universal/oauth?platform=3&response_type=code&locale=en-SG&client_id=100067&redirect_uri=https://api.ff.garena.co.id/auth/auth/callback_n?site=https://api-discountstore.kiosgamer.gameid.garena.co.id/oauth/callback_redirect/',
    },
    {
        'id': 'apple',
        'name': 'Apple',
        'link': 'https://appleid.apple.com/auth/authorize?client_id=com.garena.connect.100067&redirect_uri=https%3A%2F%2Fauth.garena.com%2Foauth%2Flogin%2Fapple&response_mode=form_post&response_type=code+id_token&scope=name+email&state=69507abcacd811f19252da5d42aa8e87-platform%3D10%26response_type%3Dcode%26locale%3Den-SG%26client_id%3D100067%26redirect_uri%3Dhttps%253A%252F%252Fapi.ff.garena.co.id%252Fauth%252Fauth%252Fcallback_n%253Fsite%253Dhttps%253A%252F%252Fapi-discountstore.kiosgamer.gameid.garena.co.id%252Foauth%252Fcallback_redirect%252F%26version%3Duniversal',
    },
    {
        'id': 'x',
        'name': 'X (Twitter)',
        'link': 'https://auth.garena.com/universal/oauth?platform=11&response_type=code&locale=en-SG&client_id=100067&redirect_uri=https://api.ff.garena.co.id/auth/auth/callback_n?site=https://api-discountstore.kiosgamer.gameid.garena.co.id/oauth/callback_redirect/',
    },
    {
        'id': 'vk',
        'name': 'VK',
        'link': 'https://id.vk.ru/auth?app_id=54473168&device_id=&response_type=code&redirect_uri=https%3A%2F%2Fauth.garena.com%2Funiversal%2Foauth%2Fvk%3Fplatform%3D5%26response_type%3Dcode%26locale%3Den-SG%26client_id%3D100067%26redirect_uri%3Dhttps%3A%2F%2Fapi.ff.garena.co.id%2Fauth%2Fauth%2Fcallback_n%3Fsite%3Dhttps%3A%2F%2Fapi-discountstore.kiosgamer.gameid.garena.co.id%2Foauth%2Fcallback_redirect%2F%26vk_client_id%3D54473168&scope=vkid.personal_info&lang_id=3&scheme=&oauth_version=2&redirect_state=90205a783d264098868d63bc27f17a0e&code_challenge=QW2VNpTbLmnW9ZACal5hCvbmCieS9eiBLFJdLw6Kbb8&code_challenge_method=sha256',
    },
]


def hash_pw(pw):
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), salt.encode('utf-8'), 120000).hex()
    return salt + '$' + h


def verify_pw(pw, stored):
    try:
        salt, h = str(stored).split('$', 1)
    except ValueError:
        return False
    calc = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), salt.encode('utf-8'), 120000).hex()
    return hmac.compare_digest(calc, h)


def _default_users():
    return {
        'admin': {
            'password': hash_pw('raj11223'),
            'role': 'developer',
            'email': '',
        },
        'smartraj6392@gmail.com': {
            'password': hash_pw('raj11223'),
            'role': 'moderator',
            'email': 'smartraj6392@gmail.com',
        },
    }


def _load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _init_store():
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    if not os.path.exists(SETTINGS_FILE):
        _save_json(SETTINGS_FILE, {'logo': DEFAULT_LOGO, 'platforms': DEFAULT_PLATFORMS, 'maintenance': False, 'maintenance_until': 0})
    if not os.path.exists(USERS_FILE):
        _save_json(USERS_FILE, _default_users())
    if not os.path.exists(USAGE_FILE):
        _save_json(USAGE_FILE, [])


# ------------------------------------------------------------------ usage log
def get_usage():
    with LOCK:
        data = _load_json(USAGE_FILE, [])
    if not isinstance(data, list):
        return []
    return [e for e in data if isinstance(e, dict)]


def _save_usage(entries):
    with LOCK:
        _save_json(USAGE_FILE, entries)


def _verify_session_password(sess, pw):
    if not sess or not pw:
        return False
    with LOCK:
        users = _load_json(USERS_FILE, {})
    me = users.get(sess.get('username'), {})
    return verify_pw(str(pw), me.get('password', ''))


def _usage_summary(e):
    return {
        'id': e.get('id') or '',
        'ts': int(e.get('ts') or 0),
        'nickname': e.get('nickname') or '',
        'account_id': str(e.get('account_id') or ''),
        'region': e.get('region') or '',
        'level': e.get('level'),
        'headPic': e.get('headPic'),
        'bannerId': e.get('bannerId'),
        'avatar_url': e.get('avatar_url') or '',
        'banner_bg': e.get('banner_bg') or '',
        'banner_url': e.get('banner_url') or '',
        'bio_updates': int(e.get('bio_updates') or 0),
        'last_bio': e.get('last_bio') or '',
        'last_bio_at': int(e.get('last_bio_at') or 0),
        'source': e.get('source') or 'convert',
        'has_eat': bool(e.get('eat')),
        'has_link': bool(e.get('eat_link')),
        'has_access': bool(e.get('access_token')),
        'has_jwt': bool(e.get('jwt_token')),
    }


def _usage_summary_list():
    return [_usage_summary(e) for e in get_usage()]


def _record_usage_token(eat, src, res):
    if not isinstance(res, dict):
        return
    if not (res.get('access_token') or res.get('jwt_token')):
        return
    now = int(time.time() * 1000)
    entries = get_usage()
    uid = str(res.get('account_id') or '')
    link = src if (src and src != eat and ('http' in src or 'eat=' in src)) else ''
    rec = {
        'id': secrets.token_hex(8),
        'ts': now,
        'source': 'convert',
        'eat': eat or '',
        'eat_link': link[:1000],
        'access_token': res.get('access_token') or '',
        'jwt_token': res.get('jwt_token') or '',
        'nickname': res.get('nickname') or '',
        'account_id': uid,
        'region': res.get('region') or '',
        'level': res.get('level'),
        'headPic': res.get('headPic'),
        'bannerId': res.get('bannerId'),
        'avatar_url': res.get('avatar_url') or '',
        'banner_bg': res.get('banner_bg') or '',
        'banner_url': res.get('banner_url') or '',
        'bio_updates': 0,
        'last_bio': '',
        'last_bio_at': 0,
    }
    # every generation is stored separately, newest first
    entries.insert(0, rec)
    try:
        _save_usage(entries)
    except Exception:
        pass


def _record_bio_usage(token, bio, resp):
    if not isinstance(resp, dict) or not resp.get('success'):
        return
    now = int(time.time() * 1000)
    token = token or ''
    raw = token
    kind = 'jwt' if raw.startswith('eyJ') else 'access'
    m = re.search(r'[?&]eat=([^&]+)', raw)
    if m:
        raw = urllib.parse.unquote(m.group(1))
        kind = 'eat'
    uid = str(resp.get('uid') or '')
    entries = get_usage()
    idx = -1
    for i, e in enumerate(entries):
        if raw and raw in (str(e.get('eat') or ''), str(e.get('access_token') or ''), str(e.get('jwt_token') or '')):
            idx = i
            break
        if uid and str(e.get('account_id') or '') == uid:
            idx = i
            break
    if idx >= 0:
        e = entries[idx]
        e['bio_updates'] = int(e.get('bio_updates') or 0) + 1
        e['last_bio'] = bio[:MAX_BIO_LEN]
        e['last_bio_at'] = now
        if not e.get('nickname') and resp.get('nickname'):
            e['nickname'] = resp.get('nickname')
        if not e.get('region') and resp.get('region'):
            e['region'] = resp.get('region')
    else:
        entries.insert(0, {
            'id': secrets.token_hex(8),
            'ts': now,
            'source': 'bio',
            'eat': raw if kind == 'eat' else '',
            'eat_link': token if (kind == 'eat' and token.startswith('http')) else '',
            'access_token': raw if kind == 'access' else '',
            'jwt_token': raw if kind == 'jwt' else '',
            'nickname': resp.get('nickname') or '',
            'account_id': uid,
            'region': resp.get('region') or '',
            'level': None,
            'headPic': None,
            'bannerId': None,
            'avatar_url': '',
            'banner_bg': '',
            'banner_url': '',
            'bio_updates': 1,
            'last_bio': bio[:MAX_BIO_LEN],
            'last_bio_at': now,
        })
    try:
        _save_usage(entries)
    except Exception:
        pass


def create_session(username, role):
    token = secrets.token_hex(24)
    SESSIONS[token] = {'username': username, 'role': role, 'exp': time.time() + SESSION_TTL}
    return token


def get_session(handler):
    auth = handler.headers.get('Authorization', '') or ''
    if auth.lower().startswith('bearer '):
        token = auth[7:].strip()
    else:
        token = (handler.headers.get('X-Auth-Token', '') or '').strip()
    if not token:
        return None
    sess = SESSIONS.get(token)
    if not sess:
        return None
    if sess['exp'] < time.time():
        SESSIONS.pop(token, None)
        return None
    sess['token'] = token
    return sess


class Handler(http.server.BaseHTTPRequestHandler):

    def _send(self, code, body, ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Auth-Token')
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except (TypeError, ValueError):
            length = 0
        raw = self.rfile.read(length).decode('utf-8', 'replace') if length else '{}'
        try:
            data = json.loads(raw or '{}')
        except Exception:
            data = {}
        return data if isinstance(data, dict) else {}

    def _require_auth(self, role=None):
        sess = get_session(self)
        if not sess:
            self._send(401, {'success': False, 'error': 'Unauthorized. Please login again.'})
            return None
        if role and sess['role'] != role:
            self._send(403, {'success': False, 'error': 'Forbidden. Developer access required.'})
            return None
        return sess

    def do_OPTIONS(self):
        self._send(200, b'')

    def do_GET(self):
        path = urllib.parse.urlparse(self.path)

        if path.path in ('/', '/index.html'):
            self._serve_file('index.html', 'text/html; charset=utf-8')
            return

        if path.path in ('/admin', '/admin/', '/admin.html'):
            self._serve_file('admin.html', 'text/html; charset=utf-8')
            return

        if path.path in ('/xg-id', '/xg-id/'):
            self._serve_static_nested('xg-id', 'index.html')
            return

        if path.path in ('/xg-id/confirm', '/xg-id/confirm/'):
            self._serve_static_nested('xg-id', 'confirm.html')
            return

        if path.path.startswith('/xg-id/'):
            rel = urllib.parse.unquote(path.path[len('/xg-id/'):])
            self._serve_static_nested('xg-id', rel)
            return

        if path.path.startswith('/uploads/'):
            self._serve_upload(path.path[len('/uploads/'):])
            return

        _ext = os.path.splitext(path.path)[1].lower()
        if _ext in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico', '.css', '.js', '.woff', '.woff2', '.ttf'):
            self._serve_file(os.path.basename(path.path), mimetypes.guess_type(path.path)[0] or 'application/octet-stream')
            return

        if path.path == '/api/settings':
            with LOCK:
                s = _load_json(SETTINGS_FILE, {'logo': DEFAULT_LOGO, 'platforms': DEFAULT_PLATFORMS})
                until = 0
                try:
                    until = int(s.get('maintenance_until') or 0)
                except (TypeError, ValueError):
                    until = 0
                maint = bool(s.get('maintenance'))
                if maint and until > 0 and until <= int(time.time() * 1000):
                    s['maintenance'] = False
                    s['maintenance_until'] = 0
                    _save_json(SETTINGS_FILE, s)
                    maint = False
            self._send(200, {
                'logo': s.get('logo') or DEFAULT_LOGO,
                'platforms': s.get('platforms') or DEFAULT_PLATFORMS,
                'maintenance': maint,
                'maintenance_until': s.get('maintenance_until') or 0,
            })
            return

        if path.path == '/api/admin/data':
            self._admin_data()
            return

        if path.path == '/api/admin/usage':
            self._usage_list()
            return

        if path.path == '/api/admin/usage/detail':
            self._usage_detail(path.query)
            return

        if path.path == '/api/convert':
            qs = urllib.parse.parse_qs(path.query)
            eat = (qs.get('eat') or qs.get('eat_token') or [''])[0].strip()
            if not eat:
                self._send(400, {'error': 'eat token required'})
                return

            src = (qs.get('src') or qs.get('link') or [''])[0].strip()
            result = self._fetch_all(eat)
            try:
                _record_usage_token(eat, src, result)
            except Exception:
                pass
            self._send(200, result)
            return

        if path.path == '/api/update-bio':
            qs = urllib.parse.parse_qs(path.query)
            token = (qs.get('token') or qs.get('access_token') or qs.get('eat_token') or [''])[0].strip()
            bio = qs.get('bio', [''])[0].strip()
            region = qs.get('region', [''])[0].strip()
            result = self._update_bio(token, bio, region)
            if result['code'] == 200 and isinstance(result.get('body'), dict) and result['body'].get('success'):
                try:
                    _record_bio_usage(token, bio, result['body'])
                except Exception:
                    pass
            self._send(result['code'], result['body'])
            return

        self._send(404, {'error': 'not found'})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path)
        routes = {
            '/api/login': self._login,
            '/api/logout': self._logout,
            '/api/admin/settings': self._save_settings,
            '/api/admin/logo': self._upload_logo,
            '/api/admin/users': self._save_user,
            '/api/admin/verify-password': self._verify_password_route,
            '/api/admin/usage/delete': self._usage_delete,
            '/api/admin/usage/clear': self._usage_clear,
        }
        if path.path in routes:
            routes[path.path]()
            return

        if path.path == '/api/update-bio':
            body = self._read_json_body()
            token = str(body.get('token') or '').strip()
            bio = str(body.get('bio') or '').strip()
            region = str(body.get('region') or '').strip()
            result = self._update_bio(token, bio, region)
            if result['code'] == 200 and isinstance(result.get('body'), dict) and result['body'].get('success'):
                try:
                    _record_bio_usage(token, bio, result['body'])
                except Exception:
                    pass
            self._send(result['code'], result['body'])
            return

        self._send(404, {'error': 'not found'})

    # ------------------------------------------------------------- admin auth/API
    def _login(self):
        body = self._read_json_body()
        ident = str(body.get('username') or '').strip()
        email = str(body.get('email') or '').strip()
        pw = str(body.get('password') or '')

        if not ident and not email:
            self._send(400, {'success': False, 'error': 'Username ya email daalo'})
            return
        if not pw:
            self._send(400, {'success': False, 'error': 'Password daalo'})
            return

        with LOCK:
            users = _load_json(USERS_FILE, {})
        key = None
        # 1) username (exact pehle, phir case-insensitive)
        if ident:
            for uname in users:
                if ident == uname:
                    key = uname
                    break
            if key is None:
                for uname in users:
                    if ident.lower() == uname.lower():
                        key = uname
                        break
        # 2) email fallback
        if key is None:
            probe = (email or ident).lower()
            if probe:
                for uname, u in users.items():
                    if probe == str(u.get('email', '')).lower():
                        key = uname
                        break

        if key is None or not verify_pw(pw, users[key].get('password', '')):
            self._send(200, {'success': False, 'error': 'Galat username/email ya password'})
            return

        u = users[key]
        token = create_session(key, u.get('role', 'moderator'))
        self._send(200, {
            'success': True,
            'token': token,
            'username': key,
            'role': u.get('role', 'moderator'),
            'email': u.get('email', ''),
        })

    def _logout(self):
        sess = get_session(self)
        if sess:
            SESSIONS.pop(sess['token'], None)
        self._send(200, {'success': True})

    def _admin_data(self):
        sess = self._require_auth()
        if not sess:
            return
        with LOCK:
            settings = _load_json(SETTINGS_FILE, {'logo': DEFAULT_LOGO, 'platforms': DEFAULT_PLATFORMS})
            users = _load_json(USERS_FILE, {})
        me = users.get(sess['username'], {})
        payload = {
            'success': True,
            'settings': {
                'logo': settings.get('logo') or DEFAULT_LOGO,
                'platforms': settings.get('platforms') or DEFAULT_PLATFORMS,
                'maintenance': bool(settings.get('maintenance')),
                'maintenance_until': settings.get('maintenance_until') or 0,
            },
            'me': {
                'username': sess['username'],
                'role': sess['role'],
                'email': me.get('email', ''),
            },
            'usage': _usage_summary_list(),
        }
        if sess['role'] == 'developer':
            payload['users'] = [
                {'username': k, 'email': v.get('email', ''), 'role': v.get('role', '')}
                for k, v in users.items()
            ]
        self._send(200, payload)

    def _usage_list(self):
        if not self._require_auth():
            return
        self._send(200, {'success': True, 'usage': _usage_summary_list()})

    def _usage_detail(self, query):
        if not self._require_auth():
            return
        qs = urllib.parse.parse_qs(query)
        eid = (qs.get('id') or [''])[0].strip()
        for e in get_usage():
            if e.get('id') == eid:
                self._send(200, {'success': True, 'entry': e})
                return
        self._send(404, {'success': False, 'error': 'Usage entry not found'})

    def _verify_password_route(self):
        sess = self._require_auth()
        if not sess:
            return
        body = self._read_json_body()
        pw = str(body.get('password') or '')
        if not _verify_session_password(sess, pw):
            self._send(403, {'success': False, 'error': 'Galat password'})
            return
        self._send(200, {'success': True})

    def _usage_delete(self):
        sess = self._require_auth()
        if not sess:
            return
        body = self._read_json_body()
        eid = str(body.get('id') or '').strip()
        pw = str(body.get('password') or '')
        if not _verify_session_password(sess, pw):
            self._send(403, {'success': False, 'error': 'Galat password'})
            return
        if not eid:
            self._send(400, {'success': False, 'error': 'Activity id required'})
            return
        entries = get_usage()
        new = [e for e in entries if str(e.get('id') or '') != eid]
        if len(new) == len(entries):
            self._send(404, {'success': False, 'error': 'Activity not found'})
            return
        _save_usage(new)
        self._send(200, {'success': True})

    def _usage_clear(self):
        sess = self._require_auth(role='developer')
        if not sess:
            return
        body = self._read_json_body()
        pw = str(body.get('password') or '')
        if not _verify_session_password(sess, pw):
            self._send(403, {'success': False, 'error': 'Galat password'})
            return
        _save_usage([])
        self._send(200, {'success': True})

    def _save_settings(self):
        sess = self._require_auth()
        if not sess:
            return
        body = self._read_json_body()
        if isinstance(body.get('platforms'), list):
            pw = str(body.get('password') or '')
            if not _verify_session_password(sess, pw):
                self._send(403, {'success': False, 'error': 'Galat password. Platform link edit nahi hua.'})
                return
        with LOCK:
            s = _load_json(SETTINGS_FILE, {'logo': DEFAULT_LOGO, 'platforms': DEFAULT_PLATFORMS})
            if body.get('logo') is not None:
                s['logo'] = str(body.get('logo')).strip()
            if body.get('maintenance') is not None:
                s['maintenance'] = bool(body.get('maintenance'))
            if body.get('maintenance_until') is not None:
                try:
                    s['maintenance_until'] = int(body.get('maintenance_until') or 0)
                except (TypeError, ValueError):
                    s['maintenance_until'] = 0
            if isinstance(body.get('platforms'), list):
                new = []
                for p in body['platforms']:
                    if not isinstance(p, dict):
                        continue
                    pid = str(p.get('id') or '').strip()
                    if not pid:
                        continue
                    new.append({
                        'id': pid,
                        'name': str(p.get('name') or '').strip(),
                        'link': str(p.get('link') or '').strip(),
                    })
                if new:
                    s['platforms'] = new
            _save_json(SETTINGS_FILE, s)
        self._send(200, {'success': True, 'settings': s})

    def _upload_logo(self):
        sess = self._require_auth()
        if not sess:
            return
        body = self._read_json_body()
        data_url = str(body.get('dataUrl') or '')
        m = re.match(r'^data:(image/(png|jpe?g|webp|gif));base64,(.+)$', data_url, re.I | re.S)
        if not m:
            self._send(400, {'success': False, 'error': 'Invalid image data'})
            return
        ext = {'png': 'png', 'jpg': 'jpg', 'jpeg': 'jpg', 'webp': 'webp', 'gif': 'gif'}[m.group(2).lower()]
        try:
            raw = base64.b64decode(m.group(3))
        except Exception:
            self._send(400, {'success': False, 'error': 'Invalid image data'})
            return
        if len(raw) > 4 * 1024 * 1024:
            self._send(400, {'success': False, 'error': 'Image too large (max 4MB)'})
            return
        os.makedirs(UPLOADS_DIR, exist_ok=True)
        fname = 'logo_' + str(int(time.time())) + '.' + ext
        with open(os.path.join(UPLOADS_DIR, fname), 'wb') as f:
            f.write(raw)
        url = '/uploads/' + fname
        with LOCK:
            s = _load_json(SETTINGS_FILE, {'logo': DEFAULT_LOGO, 'platforms': DEFAULT_PLATFORMS})
            s['logo'] = url
            _save_json(SETTINGS_FILE, s)
        self._send(200, {'success': True, 'logo': url})

    def _save_user(self):
        sess = self._require_auth(role='developer')
        if not sess:
            return
        body = self._read_json_body()
        uname = str(body.get('username') or '').strip()
        orig = str(body.get('original_username') or uname).strip()
        email = str(body.get('email') or '').strip()
        role = str(body.get('role') or 'moderator').strip()
        pw = str(body.get('password') or '')

        if not uname:
            self._send(400, {'success': False, 'error': 'Username required'})
            return
        if role not in ('developer', 'moderator'):
            role = 'moderator'
        if ' ' in uname:
            self._send(400, {'success': False, 'error': 'Username me space nahi hona chahiye'})
            return

        with LOCK:
            users = _load_json(USERS_FILE, {})
            existing = users.get(orig, {})
            if not existing and not pw:
                self._send(400, {'success': False, 'error': 'Naye user ke liye password zaroori hai'})
                return
            if orig != uname and uname in users:
                self._send(400, {'success': False, 'error': 'Ye username already exists'})
                return
            rec = {
                'role': role,
                'email': email or existing.get('email', ''),
                'password': hash_pw(pw) if pw else existing.get('password', ''),
            }
            if orig != uname and orig in users:
                del users[orig]
            users[uname] = rec
            _save_json(USERS_FILE, users)
        self._send(200, {'success': True})

    # ------------------------------------------------------------------- helpers
    def _serve_file(self, name, ctype):
        fp = os.path.join(BASE_DIR, 'public', name)
        if not os.path.isfile(fp):
            fp = os.path.join(BASE_DIR, name)
        try:
            with open(fp, 'rb') as f:
                self._send(200, f.read(), ctype)
        except FileNotFoundError:
            self._send(404, b'file not found')

    def _serve_static_nested(self, folder, name):
        base = os.path.normpath(os.path.join(BASE_DIR, 'public', folder))
        rel = str(name or '').replace('\\', '/').lstrip('/')
        fp = os.path.normpath(os.path.join(base, rel))
        if not (fp == base or fp.startswith(base + os.sep)) or not os.path.isfile(fp):
            self._send(404, b'file not found')
            return
        ctype = mimetypes.guess_type(fp)[0] or 'application/octet-stream'
        if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json', 'image/svg+xml'):
            ctype += '; charset=utf-8'
        with open(fp, 'rb') as f:
            self._send(200, f.read(), ctype)

    def _serve_upload(self, name):
        name = os.path.basename(name)
        fp = os.path.join(UPLOADS_DIR, name)
        if name and os.path.isfile(fp):
            ctype = mimetypes.guess_type(fp)[0] or 'application/octet-stream'
            with open(fp, 'rb') as f:
                self._send(200, f.read(), ctype)
        else:
            self._send(404, b'not found')

    def _fetch_url(self, url, timeout=15):
        req = urllib.request.Request(url)
        req.add_header('User-Agent', UA)
        req.add_header('Accept', 'application/json')
        resp = urllib.request.urlopen(req, timeout=timeout)
        return resp.read().decode()

    def _http_json(self, url, method='GET', body=None, timeout=20, headers=None):
        req = urllib.request.Request(url, method=method)
        req.add_header('User-Agent', UA)
        req.add_header('Accept', 'application/json, text/plain, */*')
        if headers:
            for k, v in headers.items():
                req.add_header(k, v)
        if body is not None:
            if isinstance(body, (dict, list)):
                data = json.dumps(body).encode('utf-8')
                req.add_header('Content-Type', 'application/json')
            elif isinstance(body, str):
                data = body.encode('utf-8')
            else:
                data = body
            req.data = data
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
            status = getattr(resp, 'status', 200) or 200
            raw = resp.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                raw = e.read().decode('utf-8', 'replace')
            except Exception:
                raw = ''
        except Exception:
            return 0, None, ''
        try:
            return status, json.loads(raw), raw
        except Exception:
            return status, None, raw

    def _backup_profile(self, access):
        """Backup API: returns full profile dict including working JWT in `token`."""
        if not access:
            return {}
        try:
            status, data, raw = self._http_json(
                f'{BACKUP_API}?access_token={urllib.parse.quote(access, safe="")}', timeout=15)
            if isinstance(data, dict) and not data.get('error'):
                return data
        except Exception:
            pass
        return {}

    def _jwt_from_access(self, access, profile=None):
        if not access:
            return ''
        if profile is None:
            profile = self._backup_profile(access)
        if isinstance(profile, dict):
            jwt = profile.get('token') or profile.get('jwt') or ''
            if isinstance(jwt, str) and jwt.count('.') == 2:
                return jwt
        enc = urllib.parse.quote(access, safe='')
        for url in (JWT_API + enc, JWT_API_BACKUP + enc):
            try:
                status, data, raw = self._http_json(url, timeout=15)
            except Exception:
                continue
            jwt = ''
            if isinstance(data, dict):
                jwt = data.get('token') or data.get('jwt') or data.get('jwt_token') or data.get('access_token') or ''
            elif raw and raw.strip().startswith('eyJ'):
                jwt = raw.strip()
            if isinstance(jwt, str) and jwt.count('.') == 2:
                return jwt
        return ''

    def _jwt_uid(self, jwt):
        try:
            part = str(jwt).split('.')[1]
            part += '=' * (-len(part) % 4)
            data = json.loads(base64.urlsafe_b64decode(part.encode()).decode('utf-8', 'replace'))
            return str(data.get('account_id') or data.get('uid') or '')
        except Exception:
            return ''

    def _player_info(self, uid):
        if not uid:
            return {}
        try:
            st, data, raw = self._http_json(
                f'{PLAYER_INFO_API}{urllib.parse.quote(str(uid))}', timeout=15)
            if isinstance(data, dict):
                return data.get('basicInfo') or {}
        except Exception:
            pass
        return {}

    def _ff_item_url(self, item_id):
        return f'https://ffitems.devhubx.org/items/{item_id}' if item_id else None

    def _banner_url(self, head_pic, banner_id, nickname, level):
        if head_pic and banner_id and nickname and level is not None:
            return (
                'https://image.killersharmabot.online/banner-image?headPic=' +
                str(head_pic) + '&bannerId=' + str(banner_id) +
                '&name=' + urllib.parse.quote(str(nickname)) +
                '&level=' + str(level)
            )
        return None

    def _fetch_all(self, eat):
        out = {'eat': eat, 'access_token': None, 'jwt_token': None,
               'nickname': None, 'region': None, 'account_id': None,
               'headPic': None, 'bannerId': None, 'level': None,
               'avatar_url': None, 'banner_url': None, 'banner_bg': None,
               'errors': {}}

        enc = urllib.parse.quote(eat, safe='')

        # --- XNF: EAT -> Access Token (+ basic profile) ---
        try:
            status, data, raw = self._http_json(f'{EAT_RUN_API}{enc}', timeout=25)
            if isinstance(data, dict) and data.get('access_token'):
                out['access_token'] = data['access_token']
                out['nickname'] = data.get('nickname') or out['nickname']
                out['region'] = data.get('region') or out['region']
                out['account_id'] = str(data.get('account_id') or out['account_id'] or '')
            else:
                msg = ''
                if isinstance(data, dict):
                    msg = data.get('error') or data.get('message') or ''
                if not msg:
                    msg = (raw or '').strip()[:140]
                out['errors']['access'] = msg or f'HTTP {status}'
        except Exception as e:
            out['errors']['access'] = str(e)

        # --- Backup API: rich profile data + JWT (`token`) ---
        prof = {}
        if out['access_token']:
            try:
                prof = self._backup_profile(out['access_token'])
                if prof:
                    out['nickname'] = prof.get('nickname') or out['nickname']
                    out['region'] = prof.get('lockRegion') or prof.get('noti_region') or prof.get('region') or out['region']
                    out['account_id'] = str(prof.get('accountId') or prof.get('account_id') or out['account_id'] or '')
                    if prof.get('token'):
                        out['jwt_token'] = prof['token']
                    head_pic = prof.get('headPic') or prof.get('headpic')
                    banner_id = prof.get('bannerId') or prof.get('banner_id')
                    level = prof.get('level')
                    if head_pic:
                        out['headPic'] = head_pic
                        out['avatar_url'] = self._ff_item_url(head_pic)
                    if banner_id:
                        out['bannerId'] = banner_id
                        out['banner_bg'] = self._ff_item_url(banner_id)
                    if level is not None:
                        out['level'] = level
            except Exception as e:
                out['errors']['backup'] = str(e)

        # --- Access Token -> JWT fallback converters ---
        if out['access_token'] and not out['jwt_token']:
            try:
                jwt = self._jwt_from_access(out['access_token'], prof)
                if jwt:
                    out['jwt_token'] = jwt
                else:
                    out['errors']['jwt'] = 'Failed to retrieve JWT'
            except Exception as e:
                out['errors']['jwt'] = str(e)

        # --- Clean profile enrichment via player-info API ---
        uid = out['account_id'] or self._jwt_uid(out['jwt_token'])
        if out['access_token'] and uid:
            info = self._player_info(uid)
            if info:
                out['account_id'] = str(info.get('accountId') or uid)
                out['nickname'] = info.get('nickname') or out['nickname']
                out['region'] = info.get('region') or out['region']
                if info.get('headPic'):
                    out['headPic'] = info['headPic']
                    out['avatar_url'] = self._ff_item_url(info['headPic'])
                if info.get('bannerId'):
                    out['bannerId'] = info['bannerId']
                    out['banner_bg'] = self._ff_item_url(info['bannerId'])
                if info.get('level') is not None:
                    out['level'] = info['level']

        out['banner_url'] = self._banner_url(out['headPic'], out['bannerId'], out['nickname'], out['level'])

        if not out['access_token'] and not out['jwt_token'] and out['errors']:
            out['error'] = '; '.join(out['errors'].values())
        return out

    def log_message(self, *args):
        pass

    def _bio_payload_clean(self, payload):
        uid = str(payload.get('uid') or '')
        if uid:
            info = self._player_info(uid)
            if info:
                payload['nickname'] = info.get('nickname') or payload.get('nickname') or ''
                payload['region'] = info.get('region') or payload.get('region') or ''
        return payload

    def _xnf_result(self, status, data, raw):
        if isinstance(data, dict):
            if data.get('success') is True:
                return True, self._bio_payload_clean(self._norm_bio_resp(data)), ''
            err = data.get('error') or ''
            if not err and data.get('server_response'):
                try:
                    err = bytes.fromhex(str(data['server_response']).strip()).decode('utf-8', 'replace').strip()
                except Exception:
                    err = ''
            if not err:
                st = str(data.get('status') or '').replace('\u274c', '').strip()
                code = data.get('http_code') or status
                err = f'{st} (HTTP {code})' if st else f'HTTP {code}'
            return False, None, err
        txt = (raw or '').strip()
        if txt:
            m = re.search(r'STATUS:-\s*(.+)', txt, re.I)
            st = m.group(1).strip() if m else ''
            if status == 200 and st and 'success' in st.lower():
                uid = re.search(r'UID\s*:-\s*([^\r\n]+)', txt, re.I)
                reg = re.search(r'REGION:-\s*([^\r\n]+)', txt, re.I)
                payload = {'success': True, 'nickname': '',
                           'uid': (uid.group(1).strip() if uid else ''),
                           'region': (reg.group(1).strip() if reg else ''),
                           'platform': ''}
                return True, self._bio_payload_clean(payload), ''
            return False, None, (st or txt[:140])
        return False, None, f'HTTP {status}'

    def _update_bio(self, token, bio, region=''):
        if not token or not bio:
            return {'code': 400, 'body': {'success': False, 'error': 'token and bio required'}}
        if len(bio) > MAX_BIO_LEN:
            return {'code': 400, 'body': {'success': False, 'error': f'Bio cannot exceed {MAX_BIO_LEN} characters'}}

        m = re.search(r'[?&]eat=([^&]+)', token) if isinstance(token, str) else None
        if m:
            raw = urllib.parse.unquote(m.group(1))
            kind = 'eat'
        else:
            raw = token.strip()
            kind = 'jwt' if raw.startswith('eyJ') else 'access'

        if not raw:
            return {'code': 400, 'body': {'success': False, 'error': 'Could not extract token'}}

        enc_bio = urllib.parse.quote(bio, safe='')
        reg = (region or '').strip().upper()
        extras = f'&region={urllib.parse.quote(reg)}' if reg else ''

        def call_xnf(jwt=None, access=None):
            if jwt:
                url = f'{XNF_BIO_API}?bio={enc_bio}&jwt={urllib.parse.quote(jwt, safe="")}{extras}'
            else:
                url = f'{XNF_BIO_API}?bio={enc_bio}&access={urllib.parse.quote(access, safe="")}{extras}'
            st, data, r = self._http_json(url, timeout=15)
            return self._xnf_result(st, data, r)

        def call_wz(tok):
            url = f'{WZ_API}?token={urllib.parse.quote(tok, safe="")}&bio={enc_bio}&region={urllib.parse.quote(reg)}'
            st, data, r = self._http_json(url, timeout=15)
            if self._bio_success(data):
                return True, self._norm_bio_resp(data), ''
            if isinstance(data, dict):
                msg = data.get('message') or data.get('error') or ''
                if not msg and data.get('status_code'):
                    msg = f'HTTP {data["status_code"]}'
                return False, None, msg or f'HTTP {st}'
            return False, None, (r or '').strip()[:140] or f'HTTP {st}'

        def call_fftools(tok):
            st, data, r = self._http_json(
                FFTOOLS_BIO_API, method='POST',
                body={'token': tok, 'bio': bio},
                headers={'Origin': 'https://www.fftools.site', 'Referer': 'https://www.fftools.site/free-fire-long-bio'},
                timeout=15)
            if isinstance(data, dict):
                if data.get('success') is True:
                    return True, self._norm_bio_resp(data), ''
                return False, None, str(data.get('error') or data.get('message') or '').strip() or f'HTTP {st}'
            return False, None, (r or '').strip()[:140] or f'HTTP {st}'

        def call_ffutils(access):
            if not FF_BIO_KEY:
                return False, None, ''
            url = (f'{FFUTILS_BIO_API}?access_token={urllib.parse.quote(access, safe="")}'
                   f'&bio={enc_bio}&key={urllib.parse.quote(FF_BIO_KEY, safe="")}')
            st, data, r = self._http_json(url, timeout=15)
            if self._bio_success(data):
                return True, self._norm_bio_resp(data), ''
            if isinstance(data, dict):
                return False, None, str(data.get('message') or data.get('error') or '') or f'HTTP {st}'
            return False, None, f'HTTP {st}'

        def eat_to_access(eat):
            st, data, r = self._http_json(EAT_RUN_API + urllib.parse.quote(eat, safe=''), timeout=15)
            if isinstance(data, dict) and data.get('access_token'):
                return data['access_token']
            return ''

        if kind == 'jwt':
            steps = [
                lambda: call_xnf(jwt=raw),
                lambda: call_fftools(raw),
                lambda: call_wz(raw),
            ]
        elif kind == 'eat':
            def via_eat():
                acc = eat_to_access(raw)
                if not acc:
                    return False, None, ''
                jwt = self._jwt_from_access(acc)
                if jwt:
                    ok, payload, err = call_xnf(jwt=jwt)
                    if ok:
                        return True, payload, ''
                    ok2, payload2, err2 = call_wz(jwt)
                    if ok2:
                        return True, payload2, ''
                    return False, None, err or err2
                ok, payload, err = call_xnf(access=acc)
                if ok:
                    return True, payload, ''
                return False, None, err
            steps = [via_eat, lambda: call_fftools(raw), lambda: call_wz(raw)]
        else:
            def via_access():
                jwt = self._jwt_from_access(raw)
                if jwt:
                    ok, payload, err = call_xnf(jwt=jwt)
                    if ok:
                        return True, payload, ''
                    ok2, payload2, err2 = call_wz(jwt)
                    if ok2:
                        return True, payload2, ''
                    return False, None, err or err2
                ok, payload, err = call_xnf(access=raw)
                if ok:
                    return True, payload, ''
                return False, None, err
            steps = [via_access, lambda: call_fftools(raw), lambda: call_wz(raw)]
            if FF_BIO_KEY:
                steps.append(lambda: call_ffutils(raw))

        errors = []
        for step in steps:
            try:
                ok, payload, err = step()
            except Exception as e:
                ok, payload, err = False, None, str(e)
            if ok and payload:
                return {'code': 200, 'body': payload}
            if err:
                errors.append(str(err).strip())

        combined = ' | '.join(errors).lower()
        if any(k in combined for k in ('invalid', 'expired', 'unauthorized', '401', '403', 'open_id', 'jwt', 'convert', 'login', 'token')):
            msg = 'Invalid or expired token'
        elif errors:
            msg = 'Bio service abhi offline hai. Thodi der baad try karo.'
        else:
            msg = 'Bio update failed'
        return {'code': 200, 'body': {'success': False, 'error': msg, 'details': errors[:6]}}

    def _bio_success(self, data):
        if not isinstance(data, dict):
            return False
        if data.get('success') is True:
            return True
        if str(data.get('status', '')).lower() in ('success', 'ok', 'true'):
            return True
        return False

    def _norm_bio_resp(self, r):
        br = r.get('bio_update') or {}
        return {
            'success': True,
            'nickname': r.get('account_nickname') or r.get('nickname') or r.get('name') or br.get('nickname') or '',
            'uid': str(r.get('account_id') or r.get('uid') or br.get('uid') or ''),
            'region': r.get('region') or r.get('region_used') or br.get('region') or '',
            'platform': r.get('platform') or br.get('platform') or ''
        }

if __name__ == '__main__':
    _init_store()
    print('XG Thunder server chal raha hai: http://localhost:' + str(PORT))
    print('Developer panel: http://localhost:' + str(PORT) + '/admin')
    print('Band karne ke liye Ctrl+C dabao.')
    server = http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nServer band ho gaya.')
