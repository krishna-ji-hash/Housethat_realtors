"""Environment parsing and production fail-safes.

Imported by ``config.settings``. Tests call ``validate_runtime`` with a fake
environ so local DEBUG development is unchanged.
"""

from django.core.exceptions import ImproperlyConfigured

INSECURE_SECRET = "dev-only-change-this-before-deployment"
MIN_SECRET_LEN = 50


def env_flag(name, default="0", environ=None):
    import os

    env = environ if environ is not None else os.environ
    return env.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default="", environ=None):
    import os

    env = environ if environ is not None else os.environ
    return [part.strip() for part in env.get(name, default).split(",") if part.strip()]


def is_production(environ=None):
    import os

    env = environ if environ is not None else os.environ
    return env.get("DJANGO_ENV", "development").strip().lower() in {"production", "prod"}


def debug_enabled(environ=None):
    env_prod = is_production(environ)
    return env_flag("DJANGO_DEBUG", "0" if env_prod else "1", environ)


def debug_lan_hosts():
    """IPv4 addresses on this machine so phones on Wi-Fi can open runserver."""
    hosts = set()
    try:
        import socket

        hostname = socket.gethostname()
        if hostname:
            hosts.add(hostname)
        try:
            for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                ip = info[4][0]
                if ip and not ip.startswith("127."):
                    hosts.add(ip)
        except OSError:
            pass
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            ip = probe.getsockname()[0]
            if ip and not ip.startswith("127."):
                hosts.add(ip)
        finally:
            probe.close()
    except OSError:
        pass
    return sorted(hosts)


def validate_runtime(environ=None):
    """Raise ImproperlyConfigured when production/non-debug secrets are missing."""
    import os

    env = environ if environ is not None else os.environ
    production = is_production(env)
    debug = debug_enabled(env)
    secret = env.get("DJANGO_SECRET_KEY", "").strip()
    if debug and not production and not secret:
        secret = INSECURE_SECRET
    hosts_default = "127.0.0.1,localhost" if debug and not production else ""
    hosts = env_list("DJANGO_ALLOWED_HOSTS", hosts_default, env)
    origins = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "", env)
    ssl_redirect = env_flag("DJANGO_SSL_REDIRECT", "0", env)
    cookie_secure = env_flag("DJANGO_COOKIE_SECURE", "1" if ssl_redirect else "0", env)
    trust_proxy = env_flag("DJANGO_TRUST_PROXY", "0", env)
    hsts_seconds = int(env.get("DJANGO_HSTS_SECONDS", "0") or "0")
    hsts_subdomains = env_flag("DJANGO_HSTS_INCLUDE_SUBDOMAINS", "0", env)
    hsts_preload = env_flag("DJANGO_HSTS_PRELOAD", "0", env)
    # COOP is ignored (and warns) on non-HTTPS / untrustworthy origins such as
    # http://localhost. Only emit it outside DEBUG development.
    coop_raw = env.get("DJANGO_COOP", "").strip()
    if debug and not production:
        coop = None
    elif coop_raw.lower() in {"off", "none", "disable", "disabled"}:
        coop = None
    elif coop_raw:
        coop = coop_raw
    else:
        # Allow payment / OAuth popups while still isolating the top-level browsing context.
        coop = "same-origin-allow-popups"

    if production or not debug:
        errors = []
        if not secret or secret == INSECURE_SECRET or len(secret) < MIN_SECRET_LEN:
            errors.append(
                "DJANGO_SECRET_KEY must be a random value of at least 50 characters "
                "when DEBUG is off or DJANGO_ENV=production."
            )
        if not hosts:
            errors.append("DJANGO_ALLOWED_HOSTS must list the public hostnames.")
        if (ssl_redirect or cookie_secure) and not origins:
            errors.append(
                "DJANGO_CSRF_TRUSTED_ORIGINS must list HTTPS origins when SSL redirect "
                "or Secure cookies are enabled."
            )
        for origin in origins:
            if "://" not in origin:
                errors.append(f"Each CSRF trusted origin must include a scheme: {origin}")
        if errors:
            raise ImproperlyConfigured(" ".join(errors))

    if debug and not production:
        for host in ("127.0.0.1", "localhost", "testserver", ".trycloudflare.com", *debug_lan_hosts()):
            if host not in hosts:
                hosts.append(host)
        # Quick tunnels get a new hostname each run; trust the current origin when provided.
        tunnel_origin = env.get("DJANGO_TUNNEL_ORIGIN", "").strip()
        if tunnel_origin and tunnel_origin not in origins:
            origins.append(tunnel_origin)

    return {
        "DEBUG": debug,
        "PRODUCTION": production,
        "SECRET_KEY": secret or INSECURE_SECRET,
        "ALLOWED_HOSTS": hosts,
        "CSRF_TRUSTED_ORIGINS": origins,
        "SECURE_SSL_REDIRECT": ssl_redirect and not debug,
        "SESSION_COOKIE_SECURE": cookie_secure and not debug,
        "CSRF_COOKIE_SECURE": cookie_secure and not debug,
        "TRUST_PROXY": trust_proxy and not debug,
        "SECURE_HSTS_SECONDS": 0 if debug else max(0, hsts_seconds),
        "SECURE_HSTS_INCLUDE_SUBDOMAINS": (not debug) and hsts_subdomains and hsts_seconds > 0,
        "SECURE_HSTS_PRELOAD": (not debug) and hsts_preload and hsts_seconds > 0,
        # None disables the header (Django SecurityMiddleware skips falsy values).
        "SECURE_CROSS_ORIGIN_OPENER_POLICY": coop,
    }
