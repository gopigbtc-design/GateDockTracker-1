"""Write licensing constants from environment variables into license_config.py before a release build.

Env: LIC_APP_ID, LIC_PUBLIC_KEY (base64, 32 bytes), optional LIC_CHECK_DAYS, LIC_REQUEST_AGE_DAYS
"""
import base64
import os
import re
import sys
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "backend" / "app" / "licensing" / "license_config.py"
app_id, key = os.environ.get("LIC_APP_ID", ""), os.environ.get("LIC_PUBLIC_KEY", "")
if not app_id or not key:
    s = p.read_text(encoding="utf-8")
    if "REPLACE_WITH" in s:  # only for a project whose values are not filled in yet
        print("WARNING: LIC_APP_ID / LIC_PUBLIC_KEY not set and license_config.py still has placeholders.")
        print("         The build will run but no license can be activated. Fill them before shipping.")
    sys.exit(0)
if len(base64.b64decode(key)) != 32:
    sys.exit("LIC_PUBLIC_KEY must be a base64 Ed25519 public key (32 bytes)")
s = p.read_text(encoding="utf-8")
s = re.sub(r'APP_ID = ".*?"', f'APP_ID = "{app_id}"', s)
s = re.sub(r'PUBLIC_KEY_B64 = ".*?"', f'PUBLIC_KEY_B64 = "{key}"', s)
for env, name in (("LIC_CHECK_DAYS", "CHECK_DAYS"), ("LIC_REQUEST_AGE_DAYS", "REQUEST_AGE_DAYS")):
    if os.environ.get(env):
        s = re.sub(rf"{name} = \d+", f"{name} = {int(os.environ[env])}", s)
p.write_text(s, encoding="utf-8")
print("License constants written for app", app_id)
