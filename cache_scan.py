"""Find Meshy models in browser caches by file size and signature."""
import hashlib
import os
import time

MAGIC = b"MESHY.AI"

BROWSERS = {
    "chrome": ("Chrome",),
    "chromium": ("Chromium",),
    "edge": ("Edge",),
    "brave": ("Brave",),
    "opera": ("Opera",),
    "vivaldi": ("Vivaldi",),
    "yandex": ("Yandex",),
    "all": ("Chrome", "Chromium", "Edge", "Brave", "Opera", "Vivaldi", "Yandex"),
}

BROWSER_LABELS = {
    "chrome": "Chrome",
    "chromium": "Chromium",
    "edge": "Edge",
    "brave": "Brave",
    "opera": "Opera",
    "vivaldi": "Vivaldi",
    "yandex": "Yandex",
    "all": "Все",
}

def _base_dirs_for(browser):
    local = os.environ.get("LOCALAPPDATA", "")
    appdata = os.environ.get("APPDATA", "")
    out = []
    b = browser.lower()
    if b in ("chrome", "all"):
        if local:
            out.append(os.path.join(local, "Google", "Chrome", "User Data"))
    if b in ("chromium", "all"):
        if local:
            out.append(os.path.join(local, "Chromium", "User Data"))
    if b in ("edge", "all"):
        if local:
            out.append(os.path.join(local, "Microsoft", "Edge", "User Data"))
    if b in ("brave", "all"):
        if local:
            out.append(os.path.join(local, "BraveSoftware", "Brave-Browser", "User Data"))
    if b in ("opera", "all"):
        if appdata:
            out.append(os.path.join(appdata, "Opera Software", "Opera Stable"))
        if local:
            out.append(os.path.join(local, "Opera Software", "Opera Stable"))
    if b in ("vivaldi", "all"):
        if local:
            out.append(os.path.join(local, "Vivaldi", "User Data"))
    if b in ("yandex", "all"):
        if local:
            out.append(os.path.join(local, "Yandex", "YandexBrowser", "User Data"))
    return [d for d in out if os.path.isdir(d)]

def cache_dirs_for(browser="chrome"):
    out = []
    for base in _base_dirs_for(browser):
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for name in names:
            prof = os.path.join(base, name)
            if not os.path.isdir(prof):
                continue
            for sub in (os.path.join("Cache", "Cache_Data"), "Cache", os.path.join("Code Cache", "js")):
                c = os.path.join(prof, sub)
                if os.path.isdir(c):
                    out.append((name, c))
        # Opera single-profile layout: base itself contains Cache
        if os.path.isdir(os.path.join(base, "Cache")):
            out.append(("Default", os.path.join(base, "Cache")))
    return out

def _sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def scan_cache(browser="chrome", progress=None):
    """Return list of found models sorted by size (big -> small).
    Each item: {path, name, profile, size, mtime, hash}. Duplicates removed."""
    found = []
    seen_hash = set()
    dirs = cache_dirs_for(browser)
    for profile, cdir in dirs:
        try:
            entries = list(os.scandir(cdir))
        except OSError:
            continue
        for e in entries:
            if not e.is_file():
                continue
            try:
                st = e.stat()
                if st.st_size < 64 * 1024:
                    continue
                with open(e.path, "rb") as f:
                    head = f.read(8)
                if head != MAGIC:
                    continue
                h = _sha1_file(e.path)
                if h in seen_hash:
                    continue
                seen_hash.add(h)
                found.append({
                    "path": e.path, "name": e.name, "profile": profile,
                    "size": st.st_size, "mtime": st.st_mtime, "hash": h,
                    "browser": browser,
                })
                if progress:
                    progress(len(found))
            except OSError:
                continue
    found.sort(key=lambda x: -x["size"])
    return found

# Backwards-compat aliases
def chrome_user_data_dirs():
    return _base_dirs_for("chrome")

def cache_dirs():
    return cache_dirs_for("chrome")

def scan_chrome_cache(progress=None):
    return scan_cache("chrome", progress)

def delete_cache_files(items):
    """Delete the cache files of the given items. Returns list of error strings."""
    errors = []
    for it in items:
        try:
            os.remove(it["path"])
        except FileNotFoundError:
            pass
        except OSError as e:
            errors.append("%s: %s" % (it["name"], e))
    return errors
