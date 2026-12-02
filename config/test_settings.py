import os

os.environ.setdefault("SECRET_KEY", "tests-only-never-use-in-production")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
from .settings import *

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ALLOWED_HOSTS = ["testserver", "127.0.0.1", "localhost"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
