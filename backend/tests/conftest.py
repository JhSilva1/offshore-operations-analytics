"""Settings shared by every test.

Tests sign tokens with a random key of their own, so they never depend on (or reveal) the
JWT_SECRET_KEY in .env. Environment variables take precedence over the .env file.
"""

import os
import secrets

os.environ["JWT_SECRET_KEY"] = "test-only-" + secrets.token_urlsafe(48)
