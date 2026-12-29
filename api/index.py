import os
import re
import json
import time
import base64
import hashlib
import hmac
import secrets
import urllib.request
import urllib.error
import urllib.parse

from flask import Flask, request, jsonify, redirect, send_from_directory, abort
from itsdangerous import URLSafeTimedSerializer

try:
    from upstash_redis import Redis
except Exception:  # pragma: no cover
    Redis = None

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    app.json.ensure_ascii = False
except Exception:
    pass

# ------------------------------------------------------------------ config
REDIS_URL = (
    os.environ.get('UPSTASH_REDIS_REST_URL')
    or os.environ.get('KV_REST_API_URL')
    or os.environ.get('REDIS_REST_URL')
)
REDIS_TOKEN = (
    os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    or os.environ.get('KV_REST_API_TOKEN')
    or os.environ.get('REDIS_REST_TOKEN')
)
XG_SECRET = os.environ.get('XG_SECRET') or 'xg-thunder-set-XG_SECRET-env'
SESSION_TTL = 8 * 3600

# Token convert + bio update services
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

redis = Redis(url=REDIS_URL, token=REDIS_TOKEN) if (Redis and REDIS_URL and REDIS_TOKEN) else None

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

SETTINGS_KEY = 'xg:settings'
USERS_KEY = 'xg:users'
USAGE_KEY = 'xg:usage'


# ------------------------------------------------------------------ storage
def _rget(key, default=None):
    if not redis:
        return default
    try:
        v = redis.get(key)
        if v is None:
            return default
        if isinstance(v, (dict, list)):
            return v
        if isinstance(v, bytes):
            v = v.decode('utf-8', 'replace')
        return json.loads(v)
    except Exception:
        return default


def _rset(key, value):
    if not redis:
        return
    redis.set(key, json.dumps(value))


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


def _maint_expired(s):
    """True when maintenance was scheduled and its end time has already passed."""
    if not s.get('maintenance'):
        return False
    try:
        until = int(s.get('maintenance_until') or 0)
    except (TypeError, ValueError):
        until = 0
    return until > 0 and until <= int(time.time() * 1000)


def get_settings():
    s = _rget(SETTINGS_KEY)
    if not isinstance(s, dict) or not s.get('platforms'):
        s = {'logo': DEFAULT_LOGO, 'platforms': DEFAULT_PLATFORMS, 'maintenance': False, 'maintenance_until': 0}
        _rset(SETTINGS_KEY, s)
    # auto-expire maintenance so the site never stays stuck on the overlay
    if _maint_expired(s):
        s['maintenance'] = False
        s['maintenance_until'] = 0
        _rset(SETTINGS_KEY, s)
    return s


def get_users():
    u = _rget(USERS_KEY)
    if not isinstance(u, dict) or not u:
        u = _default_users()
        _rset(USERS_KEY, u)
    return u


# ------------------------------------------------------------------ usage log
def get_usage():
    data = _rget(USAGE_KEY)
    if not isinstance(data, list):
        return []
    return [e for e in data if isinstance(e, dict)]


def _save_usage(entries):
    _rset(USAGE_KEY, entries)


def _verify_session_password(sess, pw):
    if not sess or not pw:
        return False
    users = get_users()
    me = users.get(sess.get('u'), {})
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


# ------------------------------------------------------------------ auth
signer = URLSafeTimedSerializer(XG_SECRET, salt='xg-admin-v1')


def make_token(username, role):
    return signer.dumps({'u': username, 'r': role})


def read_session():
    auth = request.headers.get('Authorization', '') or ''
    if auth.lower().startswith('bearer '):
        token = auth[7:].strip()
    else:
        token = (request.headers.get('X-Auth-Token', '') or '').strip()
    if not token:
        return None
    try:
        data = signer.loads(token, max_age=SESSION_TTL)
    except Exception:
        return None
    if not isinstance(data, dict) or not data.get('u'):
        return None
    return data


def require_auth(role=None):
    sess = read_session()
    if not sess:
        return None, (jsonify(success=False, error='Unauthorized. Please login again.'), 401)
    if role and sess.get('r') != role:
        return None, (jsonify(success=False, error='Forbidden. Developer access required.'), 403)
    return sess, None


@app.after_request
def add_cors(resp):
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Auth-Token'
    return resp


# ------------------------------------------------------------------ pages
PUBLIC_DIR = os.path.join(BASE_DIR, 'public')


@app.route('/')
def home():
    return send_from_directory(PUBLIC_DIR, 'index.html')


@app.route('/admin')
@app.route('/admin/')
def admin_page():
    return send_from_directory(PUBLIC_DIR, 'admin.html')


XG_ID_DIR = os.path.join(PUBLIC_DIR, 'xg-id')


@app.route('/xg-id')
@app.route('/xg-id/')
def xg_id_page():
    return send_from_directory(XG_ID_DIR, 'index.html')


@app.route('/xg-id/confirm')
@app.route('/xg-id/confirm/')
def xg_id_confirm_page():
    return send_from_directory(XG_ID_DIR, 'confirm.html')


@app.route('/xg-id/<path:filename>')
def xg_id_static(filename):
    return send_from_directory(XG_ID_DIR, filename)


@app.route('/<path:filename>')
def static_files(filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico', '.css', '.js', '.woff', '.woff2', '.ttf', '.html'):
        abort(404)
    safe = os.path.basename(filename)
    for base in (os.path.join(BASE_DIR, 'public'), BASE_DIR):
        fp = os.path.join(base, safe)
        if os.path.isfile(fp):
            return send_from_directory(base, safe)
    abort(404)


@app.route('/api/health')
def health():
    return jsonify(ok=True, storage='redis' if redis else 'none')


# ------------------------------------------------------------------ public settings
@app.route('/api/settings')
def api_settings():
    s = get_settings()
    return jsonify(logo=s.get('logo') or DEFAULT_LOGO, platforms=s.get('platforms') or DEFAULT_PLATFORMS, maintenance=bool(s.get('maintenance')), maintenance_until=s.get('maintenance_until') or 0)


# ------------------------------------------------------------------ login / logout
@app.route('/api/login', methods=['POST'])
def api_login():
    body = request.get_json(silent=True) or {}
    ident = str(body.get('username') or '').strip()
    email = str(body.get('email') or '').strip()
    pw = str(body.get('password') or '')

    if not ident and not email:
        return jsonify(success=False, error='Username ya email daalo'), 400
    if not pw:
        return jsonify(success=False, error='Password daalo'), 400

    users = get_users()
    key = None
    if ident:
        if ident in users:
            key = ident
        else:
            for uname in users:
                if ident.lower() == uname.lower():
                    key = uname
                    break
    if key is None:
        probe = (email or ident).lower()
        if probe:
            for uname, u in users.items():
                if probe == str(u.get('email', '')).lower():
                    key = uname
                    break

    if key is None or not verify_pw(pw, users[key].get('password', '')):
        return jsonify(success=False, error='Galat username/email ya password')

    u = users[key]
    role = u.get('role', 'moderator')
    return jsonify(success=True, token=make_token(key, role), username=key, role=role, email=u.get('email', ''))


@app.route('/api/logout', methods=['POST'])
def api_logout():
    return jsonify(success=True)


# ------------------------------------------------------------------ admin data
@app.route('/api/admin/data')
def api_admin_data():
    sess, err = require_auth()
    if err:
        return err
    settings = get_settings()
    users = get_users()
    me = users.get(sess['u'], {})
    payload = {
        'success': True,
        'settings': {
            'logo': settings.get('logo') or DEFAULT_LOGO,
            'platforms': settings.get('platforms') or DEFAULT_PLATFORMS,
            'maintenance': bool(settings.get('maintenance')),
            'maintenance_until': settings.get('maintenance_until') or 0,
        },
        'me': {'username': sess['u'], 'role': sess.get('r'), 'email': me.get('email', '')},
        'usage': _usage_summary_list(),
    }
    if sess.get('r') == 'developer':
        payload['users'] = [
            {'username': k, 'email': v.get('email', ''), 'role': v.get('role', '')}
            for k, v in users.items()
        ]
    return jsonify(payload)


@app.route('/api/admin/usage')
def api_admin_usage():
    sess, err = require_auth()
    if err:
        return err
    return jsonify(success=True, usage=_usage_summary_list())


@app.route('/api/admin/usage/detail')
def api_admin_usage_detail():
    sess, err = require_auth()
    if err:
        return err
    eid = (request.args.get('id') or '').strip()
    for e in get_usage():
        if e.get('id') == eid:
            return jsonify(success=True, entry=e)
    return jsonify(success=False, error='Usage entry not found'), 404


@app.route('/api/admin/verify-password', methods=['POST'])
def api_admin_verify_password():
    sess, err = require_auth()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    pw = str(body.get('password') or '')
    if not _verify_session_password(sess, pw):
        return jsonify(success=False, error='Galat password'), 403
    return jsonify(success=True)


@app.route('/api/admin/usage/delete', methods=['POST'])
def api_admin_usage_delete():
    sess, err = require_auth()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    eid = str(body.get('id') or '').strip()
    pw = str(body.get('password') or '')
    if not _verify_session_password(sess, pw):
        return jsonify(success=False, error='Galat password'), 403
    if not eid:
        return jsonify(success=False, error='Activity id required'), 400
    entries = get_usage()
    new = [e for e in entries if str(e.get('id') or '') != eid]
    if len(new) == len(entries):
        return jsonify(success=False, error='Activity not found'), 404
    _save_usage(new)
    return jsonify(success=True)


@app.route('/api/admin/usage/clear', methods=['POST'])
def api_admin_usage_clear():
    sess, err = require_auth(role='developer')
    if err:
        return err
    body = request.get_json(silent=True) or {}
    pw = str(body.get('password') or '')
    if not _verify_session_password(sess, pw):
        return jsonify(success=False, error='Galat password'), 403
    _save_usage([])
    return jsonify(success=True)


@app.route('/api/admin/settings', methods=['POST'])
def api_save_settings():
    sess, err = require_auth()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    if isinstance(body.get('platforms'), list):
        pw = str(body.get('password') or '')
        if not _verify_session_password(sess, pw):
            return jsonify(success=False, error='Galat password. Platform link edit nahi hua.'), 403
    s = get_settings()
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
    _rset(SETTINGS_KEY, s)
    return jsonify(success=True, settings=s)


@app.route('/api/admin/logo', methods=['POST'])
def api_upload_logo():
    sess, err = require_auth()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    data_url = str(body.get('dataUrl') or '')
    m = re.match(r'^data:(image/(png|jpe?g|webp|gif));base64,(.+)$', data_url, re.I | re.S)
    if not m:
        return jsonify(success=False, error='Invalid image data'), 400
    if len(data_url) > 900000:
        return jsonify(success=False, error='Image too large. Chhoti image use karo (max ~650KB).'), 400
    s = get_settings()
    s['logo'] = data_url
    _rset(SETTINGS_KEY, s)
    return jsonify(success=True, logo=data_url)


@app.route('/api/admin/users', methods=['POST'])
def api_save_user():
    sess, err = require_auth(role='developer')
    if err:
        return err
    body = request.get_json(silent=True) or {}
    uname = str(body.get('username') or '').strip()
    orig = str(body.get('original_username') or uname).strip()
    email = str(body.get('email') or '').strip()
    role = str(body.get('role') or 'moderator').strip()
    pw = str(body.get('password') or '')

    if not uname:
        return jsonify(success=False, error='Username required'), 400
    if role not in ('developer', 'moderator'):
        role = 'moderator'
    if ' ' in uname:
        return jsonify(success=False, error='Username me space nahi hona chahiye'), 400

    users = get_users()
    existing = users.get(orig, {})
    if not existing and not pw:
        return jsonify(success=False, error='Naye user ke liye password zaroori hai'), 400
    if orig != uname and uname in users:
        return jsonify(success=False, error='Ye username already exists'), 400

    users[uname] = {
        'role': role,
        'email': email or existing.get('email', ''),
        'password': hash_pw(pw) if pw else existing.get('password', ''),
    }
    if orig != uname and orig in users:
        del users[orig]
    _rset(USERS_KEY, users)
    return jsonify(success=True)


# ------------------------------------------------------------------ token convert
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'


def _fetch_url(url, timeout=15):
    req = urllib.request.Request(url)
    req.add_header('User-Agent', UA)
    req.add_header('Accept', 'application/json')
    resp = urllib.request.urlopen(req, timeout=timeout)
    return resp.read().decode()


def _http_json(url, method='GET', body=None, timeout=20, headers=None):
    """HTTP request that always returns (status, parsed_json_or_None, raw_text)."""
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


def _backup_profile(access):
    """Backup API: returns full profile dict including working JWT in `token`."""
    if not access:
        return {}
    try:
        status, data, raw = _http_json(
            f'{BACKUP_API}?access_token={urllib.parse.quote(access, safe="")}', timeout=15)
        if isinstance(data, dict) and not data.get('error'):
            return data
    except Exception:
        pass
    return {}


def _jwt_from_access(access, profile=None):
    """Convert a Free Fire access token to JWT using live public APIs."""
    if not access:
        return ''
    if profile is None:
        profile = _backup_profile(access)
    if isinstance(profile, dict):
        jwt = profile.get('token') or profile.get('jwt') or ''
        if isinstance(jwt, str) and jwt.count('.') == 2:
            return jwt
    enc = urllib.parse.quote(access, safe='')
    for url in (JWT_API + enc, JWT_API_BACKUP + enc):
        try:
            status, data, raw = _http_json(url, timeout=15)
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


def _jwt_uid(jwt):
    try:
        part = str(jwt).split('.')[1]
        part += '=' * (-len(part) % 4)
        data = json.loads(base64.urlsafe_b64decode(part.encode()).decode('utf-8', 'replace'))
        return str(data.get('account_id') or data.get('uid') or '')
    except Exception:
        return ''


def _player_info(uid):
    if not uid:
        return {}
    try:
        st, data, raw = _http_json(
            f'{PLAYER_INFO_API}{urllib.parse.quote(str(uid))}', timeout=15)
        if isinstance(data, dict):
            return data.get('basicInfo') or {}
    except Exception:
        pass
    return {}


def _ff_item_url(item_id):
    return f'https://ffitems.devhubx.org/items/{item_id}' if item_id else None


def _banner_url(head_pic, banner_id, nickname, level):
    if head_pic and banner_id and nickname and level is not None:
        return (
            'https://image.killersharmabot.online/banner-image?headPic=' +
            str(head_pic) + '&bannerId=' + str(banner_id) +
            '&name=' + urllib.parse.quote(str(nickname)) +
            '&level=' + str(level)
        )
    return None


def _fetch_all(eat):
    out = {'eat': eat, 'access_token': None, 'jwt_token': None,
           'nickname': None, 'region': None, 'account_id': None,
           'headPic': None, 'bannerId': None, 'level': None,
           'avatar_url': None, 'banner_url': None, 'banner_bg': None,
           'errors': {}}

    enc = urllib.parse.quote(eat, safe='')

    # --- XNF: EAT -> Access Token (+ basic profile) ---
    try:
        status, data, raw = _http_json(f'{EAT_RUN_API}{enc}', timeout=25)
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
            prof = _backup_profile(out['access_token'])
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
                    out['avatar_url'] = _ff_item_url(head_pic)
                if banner_id:
                    out['bannerId'] = banner_id
                    out['banner_bg'] = _ff_item_url(banner_id)
                if level is not None:
                    out['level'] = level
        except Exception as e:
            out['errors']['backup'] = str(e)

    # --- Access Token -> JWT fallback converters ---
    if out['access_token'] and not out['jwt_token']:
        try:
            jwt = _jwt_from_access(out['access_token'], prof)
            if jwt:
                out['jwt_token'] = jwt
            else:
                out['errors']['jwt'] = 'Failed to retrieve JWT'
        except Exception as e:
            out['errors']['jwt'] = str(e)

    # --- Clean profile enrichment via player-info API ---
    uid = out['account_id'] or _jwt_uid(out['jwt_token'])
    if out['access_token'] and uid:
        info = _player_info(uid)
        if info:
            out['account_id'] = str(info.get('accountId') or uid)
            out['nickname'] = info.get('nickname') or out['nickname']
            out['region'] = info.get('region') or out['region']
            if info.get('headPic'):
                out['headPic'] = info['headPic']
                out['avatar_url'] = _ff_item_url(info['headPic'])
            if info.get('bannerId'):
                out['bannerId'] = info['bannerId']
                out['banner_bg'] = _ff_item_url(info['bannerId'])
            if info.get('level') is not None:
                out['level'] = info['level']

    out['banner_url'] = _banner_url(out['headPic'], out['bannerId'], out['nickname'], out['level'])

    if not out['access_token'] and not out['jwt_token'] and out['errors']:
        out['error'] = '; '.join(out['errors'].values())
    return out


@app.route('/api/convert')
def api_convert():
    eat = (request.args.get('eat') or request.args.get('eat_token') or '').strip()
    if not eat:
        return jsonify(error='eat token required'), 400
    src = (request.args.get('src') or request.args.get('link') or '').strip()
    res = _fetch_all(eat)
    try:
        _record_usage_token(eat, src, res)
    except Exception:
        pass
    return jsonify(res)


# ------------------------------------------------------------------ bio update
def _bio_success(data):
    if not isinstance(data, dict):
        return False
    if data.get('success') is True:
        return True
    if str(data.get('status', '')).lower() in ('success', 'ok', 'true'):
        return True
    return False


def _norm_bio_resp(r):
    br = r.get('bio_update') or {}
    return {
        'success': True,
        'nickname': r.get('account_nickname') or r.get('nickname') or r.get('name') or br.get('nickname') or '',
        'uid': str(r.get('account_id') or r.get('uid') or br.get('uid') or ''),
        'region': r.get('region') or r.get('region_used') or br.get('region') or '',
        'platform': r.get('platform') or br.get('platform') or '',
    }


def _bio_payload_clean(payload):
    """Replace garbled XNF name/region with clean player-info data when possible."""
    uid = str(payload.get('uid') or '')
    if uid:
        info = _player_info(uid)
        if info:
            payload['nickname'] = info.get('nickname') or payload.get('nickname') or ''
            payload['region'] = info.get('region') or payload.get('region') or ''
    return payload


def _xnf_result(status, data, raw):
    """Parse xnf-bio-api response -> (ok, payload, err)."""
    if isinstance(data, dict):
        if data.get('success') is True:
            return True, _bio_payload_clean(_norm_bio_resp(data)), ''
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
            return True, _bio_payload_clean(payload), ''
        return False, None, (st or txt[:140])
    return False, None, f'HTTP {status}'


def _update_bio(token, bio, region=''):
    if not token or not bio:
        return 400, {'success': False, 'error': 'token and bio required'}
    if len(bio) > MAX_BIO_LEN:
        return 400, {'success': False, 'error': f'Bio cannot exceed {MAX_BIO_LEN} characters'}

    m = re.search(r'[?&]eat=([^&]+)', token) if isinstance(token, str) else None
    if m:
        raw = urllib.parse.unquote(m.group(1))
        kind = 'eat'
    else:
        raw = token.strip()
        kind = 'jwt' if raw.startswith('eyJ') else 'access'

    if not raw:
        return 400, {'success': False, 'error': 'Could not extract token'}

    enc_bio = urllib.parse.quote(bio, safe='')
    reg = (region or '').strip().upper()
    extras = f'&region={urllib.parse.quote(reg)}' if reg else ''

    def call_xnf(jwt=None, access=None):
        if jwt:
            url = f'{XNF_BIO_API}?bio={enc_bio}&jwt={urllib.parse.quote(jwt, safe="")}{extras}'
        else:
            url = f'{XNF_BIO_API}?bio={enc_bio}&access={urllib.parse.quote(access, safe="")}{extras}'
        st, data, r = _http_json(url, timeout=15)
        return _xnf_result(st, data, r)

    def call_wz(tok):
        url = f'{WZ_API}?token={urllib.parse.quote(tok, safe="")}&bio={enc_bio}&region={urllib.parse.quote(reg)}'
        st, data, r = _http_json(url, timeout=15)
        if _bio_success(data):
            return True, _norm_bio_resp(data), ''
        if isinstance(data, dict):
            msg = data.get('message') or data.get('error') or ''
            if not msg and data.get('status_code'):
                msg = f'HTTP {data["status_code"]}'
            return False, None, msg or f'HTTP {st}'
        return False, None, (r or '').strip()[:140] or f'HTTP {st}'

    def call_fftools(tok):
        st, data, r = _http_json(
            FFTOOLS_BIO_API, method='POST',
            body={'token': tok, 'bio': bio},
            headers={'Origin': 'https://www.fftools.site', 'Referer': 'https://www.fftools.site/free-fire-long-bio'},
            timeout=15)
        if isinstance(data, dict):
            if data.get('success') is True:
                return True, _norm_bio_resp(data), ''
            return False, None, str(data.get('error') or data.get('message') or '').strip() or f'HTTP {st}'
        return False, None, (r or '').strip()[:140] or f'HTTP {st}'

    def call_ffutils(access):
        if not FF_BIO_KEY:
            return False, None, ''
        url = (f'{FFUTILS_BIO_API}?access_token={urllib.parse.quote(access, safe="")}'
               f'&bio={enc_bio}&key={urllib.parse.quote(FF_BIO_KEY, safe="")}')
        st, data, r = _http_json(url, timeout=15)
        if _bio_success(data):
            return True, _norm_bio_resp(data), ''
        if isinstance(data, dict):
            return False, None, str(data.get('message') or data.get('error') or '') or f'HTTP {st}'
        return False, None, f'HTTP {st}'

    def eat_to_access(eat):
        st, data, r = _http_json(EAT_RUN_API + urllib.parse.quote(eat, safe=''), timeout=15)
        if isinstance(data, dict) and data.get('access_token'):
            return data['access_token']
        return ''

    steps = []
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
            jwt = _jwt_from_access(acc)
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
            jwt = _jwt_from_access(raw)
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
            return 200, payload
        if err:
            errors.append(str(err).strip())

    combined = ' | '.join(errors).lower()
    if any(k in combined for k in ('invalid', 'expired', 'unauthorized', '401', '403', 'open_id', 'jwt', 'convert', 'login', 'token')):
        msg = 'Invalid or expired token'
    elif errors:
        msg = 'Bio service abhi offline hai. Thodi der baad try karo.'
    else:
        msg = 'Bio update failed'
    return 200, {'success': False, 'error': msg, 'details': errors[:6]}


@app.route('/api/update-bio', methods=['GET', 'POST'])
def api_update_bio():
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        token = str(body.get('token') or '').strip()
        bio = str(body.get('bio') or '').strip()
        region = str(body.get('region') or '').strip()
    else:
        token = (request.args.get('token') or request.args.get('access_token') or request.args.get('eat_token') or '').strip()
        bio = (request.args.get('bio') or '').strip()
        region = (request.args.get('region') or '').strip()
    code, body = _update_bio(token, bio, region)
    if code == 200 and isinstance(body, dict) and body.get('success'):
        try:
            _record_bio_usage(token, bio, body)
        except Exception:
            pass
    return jsonify(body), code


# Local dev entrypoint (Vercel uses `app` automatically)
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', '5000')), debug=True)
