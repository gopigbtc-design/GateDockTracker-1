"""Fixed licensing values for this application (section 2 of the license integration prompt).

The public key is compiled into the application. A private key, shared secret or any code that can
create license or activation keys must NEVER be placed in this project.
"""

BASE_URL = "https://hive.gbtechcorp.cloud"
API_BASE = BASE_URL + "/api/v1"

APP_ID = "07PAZ-1NGC4"
PUBLIC_KEY_B64 = "ROePKa+afdch/GxYf0J+iitYI/1Nr636Q0pzYAUgWRc="  # Ed25519, 32 bytes, base64
CHECK_DAYS = 7               # online re-check interval / offline grace (days)
REQUEST_AGE_DAYS = 30        # activation request code validity (days)
LICENSE_MODEL = "standalone"  # no plans: every license is "standalone" and unlocks all features
APP_DIR_NAME = "gdtrack"      # per-user app-data folder name (no brand names)
