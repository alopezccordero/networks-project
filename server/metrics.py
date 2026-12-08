"""Read-only, LAN-only Roku metrics. Python standard library only."""
import datetime
import os
import http.client
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import shutil
import subprocess

try:
    from display_context import display_context
except ImportError:
    display_context = None

BIND = os.environ.get('DASHBOARD_BIND', '127.0.0.1')
PORT = 8789
ALLOWED_CLIENTS = frozenset(
    item.strip() for item in os.environ.get('DASHBOARD_ALLOWED_CLIENTS', BIND).split(',')
    if item.strip()
)
CONTENT_PATH = Path(__file__).resolve().parent / 'display-content.json'


def clean_text(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError('Invalid display text')
    lowered = value.lower()
    if any(token in lowered for token in ('://', 'www.', 'uid:', 'bearer ', 'password', 'token=')):
        raise ValueError('Links and secrets are not display content')
    if any(ord(char) < 32 and char != '\n' for char in value):
        raise ValueError('Control characters not allowed')
    return value


def validate_content(data):
    if not isinstance(data, dict):
        raise ValueError('Expected content object')
    source = data.get('source_updated_at')
    if source is not None:
        clean_text(source, 40)
        datetime.datetime.fromisoformat(source.replace('Z', '+00:00'))
    message = clean_text(data.get('message', ''), 240)
    result = {'state': 'ready', 'source_updated_at': source, 'message': message,
              'classes': [], 'assignments': []}
    for kind, fields, limits in (
        ('classes', ('course', 'schedule'), (48, 96)),
        ('assignments', ('course', 'title', 'due', 'status'), (48, 80, 40, 24)),
    ):
        entries = data.get(kind, [])
        if not isinstance(entries, list) or len(entries) > 30:
            raise ValueError('Too many entries or invalid list')
        for item in entries:
            if not isinstance(item, dict):
                raise ValueError('Invalid entry')
            result[kind].append({key: clean_text(item.get(key, ''), size) for key, size in zip(fields, limits)})
    return result


def load_content(path=CONTENT_PATH):
    empty = {'state': 'absent', 'source_updated_at': None, 'message': '', 'classes': [], 'assignments': []}
    try:
        with path.open('rb') as stream:
            raw = stream.read(32769)
        if len(raw) > 32768:
            raise ValueError('Oversized content')
        return validate_content(json.loads(raw))
    except FileNotFoundError:
        return empty
    except (OSError, ValueError, TypeError):
        return dict(empty, state='invalid')



def request_status(client, path):
    if client not in ALLOWED_CLIENTS:
        return 403
    return 200 if path in ('/health', '/metrics') else 404


def unit_health(unit, user):
    if (unit, user) not in (('docker.service', False), ('hermes-gateway.service', True)):
        raise ValueError('Unapproved unit')
    command = ['systemctl'] + (['--user'] if user else []) + ['is-active', unit]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=1, check=False)
        state = result.stdout.strip()
        return state if state in ('active', 'inactive', 'failed', 'activating', 'deactivating') else 'unknown'
    except (OSError, subprocess.TimeoutExpired):
        return 'unknown'


def home_assistant_health():
    connection = http.client.HTTPSConnection(
        os.environ.get('HA_HOST', 'home-assistant.example.invalid'),
        int(os.environ.get('HA_HTTPS_PORT', '8444')), timeout=3
    )
    try:
        connection.request('GET', '/')
        status = connection.getresponse().status
        if 200 <= status < 400:
            return 'reachable'
        return 'auth_required' if status in (401, 403) else 'unhealthy'
    except (OSError, http.client.HTTPException):
        return 'unreachable'
    finally:
        connection.close()


class Collector:
    def __init__(self):
        self.previous_cpu = parse_cpu(Path('/proc/stat').read_text())

    def collect(self):
        current = parse_cpu(Path('/proc/stat').read_text())
        cpu = cpu_percent(self.previous_cpu, current)
        self.previous_cpu = current
        memory = parse_memory(Path('/proc/meminfo').read_text())
        disk = shutil.disk_usage(Path.home())
        services = {
            'home_assistant': home_assistant_health(),
            'docker': unit_health('docker.service', False),
            'hermes_gateway': unit_health('hermes-gateway.service', True),
        }
        result = {
            'schema_version': 1,
            'updated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            'cpu_percent': cpu,
            'ram': memory,
            'disk': {'total_bytes': disk.total, 'used_bytes': disk.used,
                     'percent': round(100 * disk.used / disk.total, 1)},
            'uptime_seconds': int(float(Path('/proc/uptime').read_text().split()[0])),
            'services': services,
            'content': load_content(),
        }
        if display_context is not None:
            try:
                result['display_context'] = display_context()
            except (KeyError, ValueError, OSError):
                pass
        # Optional schedule and message data.
        try:
            from dashboard_extras import dashboard_extras
            result.update(dashboard_extras())
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            pass
        return result


class Handler(BaseHTTPRequestHandler):
    server_version = 'Metrics'
    sys_version = ''

    def log_message(self, format, *args):
        pass  # No request paths or addresses persisted.

    def respond(self, status, data):
        body = json.dumps(data, allow_nan=False, separators=(',', ':')).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def do_GET(self):
        status = request_status(self.client_address[0], self.path)
        if status != 200:
            self.respond(status, {'error': 'forbidden' if status == 403 else 'not_found'})
            return
        if self.path == '/health':
            self.respond(200, {'status': 'ok'})
            return
        try:
            self.respond(200, self.server.collector.collect())
        except (OSError, ValueError, IndexError):
            self.respond(503, {'error': 'metrics_unavailable'})

    def reject_method(self):
        status = 405 if self.client_address[0] in ALLOWED_CLIENTS else 403
        self.respond(status, {'error': 'method_not_allowed' if status == 405 else 'forbidden'})

    do_POST = reject_method
    do_PUT = reject_method
    do_DELETE = reject_method
    do_PATCH = reject_method
    do_OPTIONS = reject_method
    do_HEAD = reject_method


class MetricsServer(HTTPServer):
    allow_reuse_address = True
    request_queue_size = 4

    def __init__(self):
        self.collector = Collector()
        super().__init__((BIND, PORT), Handler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(3)
        return sock, address


def main():
    with MetricsServer() as server:
        print(f'Metrics listening on http://{BIND}:{PORT}', flush=True)
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass




def parse_cpu(text):
    fields = text.splitlines()[0].split()
    if not fields or fields[0] != 'cpu' or len(fields) < 5:
        raise ValueError('Missing aggregate CPU counters')
    values = [int(x) for x in fields[1:9]]
    if any(x < 0 for x in values):
        raise ValueError('Negative CPU counter')
    return sum(values), values[3] + (values[4] if len(values) > 4 else 0)


def parse_memory(text):
    entries = dict(line.split(':', 1) for line in text.splitlines() if ':' in line)
    try:
        total = int(entries['MemTotal'].split()[0]) * 1024
        available = int(entries['MemAvailable'].split()[0]) * 1024
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError('Missing memory counters') from exc
    if total <= 0 or not 0 <= available <= total:
        raise ValueError('Invalid memory counters')
    used = total - available
    return {'total_bytes': total, 'used_bytes': used, 'percent': round(100 * used / total, 1)}


def cpu_percent(previous, current):
    total = current[0] - previous[0]
    idle = current[1] - previous[1]
    if total <= 0 or idle < 0 or idle > total:
        return None
    return round(100 * (total - idle) / total, 1)


if __name__ == '__main__':
    main()
