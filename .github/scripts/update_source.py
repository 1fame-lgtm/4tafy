"""Met à jour altstore/source.json (source SideStore / AltStore) avec l'IPA qui vient d'être publié.

Usage : python3 update_source.py <fichier.ipa> <notes.txt>   (variables : TAG, VERSION, BUILD, REPO)
"""
import datetime
import json
import os
import sys

ipa, notes_file = sys.argv[1], sys.argv[2]
tag, version, build, repo = (os.environ[k] for k in ("TAG", "VERSION", "BUILD", "REPO"))
path = "altstore/source.json"

with open(path, encoding="utf-8") as f:
    source = json.load(f)

try:
    notes = open(notes_file, encoding="utf-8").read().strip()
except OSError:
    notes = ""
notes = notes[:1500] or f"4tafy {tag}"
url = f"https://github.com/{repo}/releases/download/{tag}/4tafy.ipa"
size = os.path.getsize(ipa)
date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

app = source["apps"][0]
entry = {"version": version, "buildVersion": str(build), "date": date, "localizedDescription": notes,
         "downloadURL": url, "size": size, "minOSVersion": "15.0"}
app["versions"] = [entry] + [v for v in app.get("versions", []) if v.get("version") != version][:9]
# anciens champs (versions d'AltStore plus anciennes)
app.update({"version": version, "versionDate": date, "versionDescription": notes, "downloadURL": url, "size": size})

with open(path, "w", encoding="utf-8") as f:
    json.dump(source, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"source.json → {version} ({size} octets)")
