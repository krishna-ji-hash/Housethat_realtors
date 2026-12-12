"""Isolated Phase 5A readiness checks (local only)."""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"D:\Housethat-Realtors")
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

results = {}

# 1) Isolated collectstatic
static_dest = OUT / "staticfiles_isolated"
if static_dest.exists():
    shutil.rmtree(static_dest)
static_dest.mkdir(parents=True)

env = os.environ.copy()
env["DJANGO_SETTINGS_MODULE"] = "config.settings"
# Keep local/dev safe for collectstatic
env.pop("DJANGO_ENV", None)
code = f"""
import os, django
from django.conf import settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
django.setup()
settings.STATIC_ROOT = r'{static_dest.as_posix()}'
from django.core.management import call_command
call_command('collectstatic', interactive=False, verbosity=1, clear=True)
from pathlib import Path
p=Path(settings.STATIC_ROOT)
files=sum(1 for f in p.rglob('*') if f.is_file())
bytes_=sum(f.stat().st_size for f in p.rglob('*') if f.is_file())
print(f'COLLECTSTATIC_OK files={{files}} bytes={{bytes_}}')
"""
proc = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env, capture_output=True, text=True)
results["collectstatic"] = {
    "returncode": proc.returncode,
    "stdout_tail": proc.stdout[-500:],
    "stderr_tail": proc.stderr[-500:],
    "output_dir": str(static_dest),
}

# 2) Production fail-safe: missing secret must raise
code_fail = """
import os
os.environ['DJANGO_ENV']='production'
os.environ['DJANGO_DEBUG']='0'
os.environ.pop('DJANGO_SECRET_KEY', None)
os.environ['DJANGO_ALLOWED_HOSTS']='example.com'
from django.core.exceptions import ImproperlyConfigured
from config.security import validate_runtime
try:
    validate_runtime(os.environ)
    print('UNEXPECTED_OK')
except ImproperlyConfigured as e:
    print('FAILSAFE_OK', str(e)[:120])
"""
proc2 = subprocess.run([sys.executable, "-c", code_fail], cwd=str(ROOT), env={**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings"}, capture_output=True, text=True)
results["production_secret_failsafe"] = {"returncode": proc2.returncode, "out": (proc2.stdout + proc2.stderr)[-400:]}

# 3) check --deploy with throwaway secret (no HTTPS host) — capture warnings
secret = secrets.token_urlsafe(48)
deploy_env = {
    **os.environ,
    "DJANGO_ENV": "production",
    "DJANGO_DEBUG": "0",
    "DJANGO_SECRET_KEY": secret,
    "DJANGO_ALLOWED_HOSTS": "housethat.co.in,www.housethat.co.in",
    "DJANGO_CSRF_TRUSTED_ORIGINS": "https://housethat.co.in,https://www.housethat.co.in",
    "DJANGO_SSL_REDIRECT": "1",
    "DJANGO_COOKIE_SECURE": "1",
    "DJANGO_TRUST_PROXY": "1",
    "DJANGO_HSTS_SECONDS": "0",
    "DJANGO_SETTINGS_MODULE": "config.settings",
    # Keep SQLite for local check; DATABASE_URL unset
}
proc3 = subprocess.run(
    [sys.executable, "manage.py", "check", "--deploy"],
    cwd=str(ROOT),
    env=deploy_env,
    capture_output=True,
    text=True,
)
results["check_deploy"] = {
    "returncode": proc3.returncode,
    "stdout": proc3.stdout[-2000:],
    "stderr": proc3.stderr[-2000:],
}

# 4) syntax-check gunicorn config import
try:
    import runpy
    runpy.run_path(str(ROOT / "deploy" / "gunicorn.conf.py"), run_name="gunicorn_conf_check")
    results["gunicorn_conf_import"] = {"ok": True}
except Exception as exc:
    results["gunicorn_conf_import"] = {"ok": False, "error": str(exc)}

(OUT / "phase5a_checks.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print(json.dumps({k: {kk: vv for kk, vv in (v.items() if isinstance(v, dict) else [])} for k, v in results.items()}, indent=2)[:2500])
print("WROTE", OUT / "phase5a_checks.json")
