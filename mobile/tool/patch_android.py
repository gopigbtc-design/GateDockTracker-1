"""Run after `flutter create`: adds network permissions, app label and the scan-engine receiver."""
import pathlib
import re

root = pathlib.Path(__file__).resolve().parent.parent
man = root / "android/app/src/main/AndroidManifest.xml"
s = man.read_text(encoding="utf-8")
if "android.permission.INTERNET" not in s:
    s = s.replace("<application", '<uses-permission android:name="android.permission.INTERNET" />\n'
                  '    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />\n'
                  '    <uses-permission android:name="android.permission.VIBRATE" />\n    <application', 1)
s = re.sub(r'android:label="[^"]*"', 'android:label="Gate &amp; Dock"', s, count=1)
if "usesCleartextTraffic" not in s:
    s = s.replace("<application", '<application\n        android:usesCleartextTraffic="true"', 1)
man.write_text(s, encoding="utf-8")

src = (root / "android_overrides/MainActivity.kt").read_text(encoding="utf-8")
targets = list((root / "android/app/src/main").rglob("MainActivity.kt"))
if not targets:
    raise SystemExit("MainActivity.kt not found - run flutter create first")
for t in targets:
    pkg = re.search(r"^package\s+([\w.]+)", t.read_text(encoding="utf-8"), re.M).group(1)
    t.write_text(re.sub(r"^package\s+[\w.]+", f"package {pkg}", src, count=1, flags=re.M), encoding="utf-8")
    print("patched", t)
print("patched", man)
