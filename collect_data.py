"""Collects the data for the payment security study. Needs only Python 3.10 or newer.

Run it with:  python collect_data.py
If it stops for any reason, run the same command again. It carries on from where it stopped.

What it does
  Step 1  searches GitHub for public projects that name Paystack or Flutterwave
  Step 2  removes duplicates and puts the projects in a fixed random order
  Step 3  records the exact version (commit) of every project
  Step 4  downloads the first 120 projects and packs their payment code into UPLOAD_THIS.zip
It never runs any downloaded code. Secret keys are hidden before anything is packed.
"""
import csv, io, json, os, platform, random, re, sys, time, zipfile
import urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

GATEWAYS = ["paystack", "flutterwave"]
CREATED_FROM = "2015-01-01"
MIN_STARS = 1
SEED = 20261221
SCREEN_FIRST = 120          # how many projects are screened in this first stage
OUT = "study_data"

API, WEB, CODE = "https://api.github.com", "https://github.com", "https://codeload.github.com"
MAX_ZIP = 150_000_000       # skip downloads larger than this
MAX_FILE, MAX_PROJECT = 40_000, 200_000   # most characters packed per file and per project


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def path(*p):
    return os.path.join(OUT, *p)

def fetch(url, limit=None):
    """Returns (status, bytes). Waits and tries again when GitHub is busy or the network drops."""
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "payment-security-study/1.0",
                                                       "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read() if limit is None else r.read(limit + 1)
                return r.status, data
        except urllib.error.HTTPError as e:
            body = e.read()
            if e.code == 429 or e.code >= 500 or (e.code == 403 and b"rate limit" in body.lower()):
                reset = e.headers.get("X-RateLimit-Reset")
                wait = min(3700, max(5, float(reset) - time.time() + 2)) if reset else 10 * (attempt + 1)
                print(f"   GitHub asked us to wait {wait:.0f} seconds. Leave this running.")
                time.sleep(wait)
                continue
            return e.code, body
        except (urllib.error.URLError, OSError) as e:
            if "CERTIFICATE_VERIFY_FAILED" in str(e):
                sys.exit("\nPython cannot check website certificates. On a Mac, open Applications > Python 3.x "
                         "and double-click 'Install Certificates.command', then run this again.")
            print("   Network problem, trying again...")
            time.sleep(5 * (attempt + 1))
    sys.exit("\nThe internet connection kept failing. Run the same command again later; nothing is lost.")

def write_csv(name, rows, fields):
    tmp = path(name + ".part")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    os.replace(tmp, path(name))

def read_csv(name):
    with open(path(name), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

# ---------------------------------------------------------------- step 1
def step1():
    if os.path.exists(path("repos_raw.csv")):
        return print("Step 1 already done")
    print("Step 1: searching GitHub")
    end = date.today()
    pushed = (end.replace(year=end.year - 1) if (end.month, end.day) != (2, 29) else date(end.year - 1, 2, 28)).isoformat()
    log, rows = [], []

    def search(q, page=1):
        for _ in range(5):
            s, b = fetch(API + "/search/repositories?" + urllib.parse.urlencode(
                dict(q=q, per_page=100, page=page, sort="updated", order="desc")))
            d = json.loads(b)
            if s != 200:
                sys.exit(f"\nGitHub search failed ({s}): {d.get('message')}")
            if not d["incomplete_results"]:
                return d
        sys.exit("\nGitHub returned incomplete results. Run this again later.")

    def run(term, a, z):
        q = (f"{term} in:name,description,topics is:public archived:false stars:>={MIN_STARS} "
             f"pushed:>={pushed} created:{a}..{z}")
        for _ in range(3):
            d = search(q); total = d["total_count"]
            if total > 1000:
                break
            items = {x["id"]: x for x in d["items"]}
            for p in range(2, (total + 99) // 100 + 1):
                items.update({x["id"]: x for x in search(q, p)["items"]})
            if len(items) == total:
                break
        if (total > 1000 or len(items) != total) and a < z:
            log.append(dict(utc_time=now(), query=q, total_count=total, kept=0, status="split"))
            mid = a + (z - a) // 2
            run(term, a, mid); run(term, mid + timedelta(days=1), z)
            return
        if total > 1000:
            sys.exit("\nMore than 1,000 projects on one day; the search cannot be completed.")
        log.append(dict(utc_time=now(), query=q, total_count=total, kept=len(items),
                        status="ok" if len(items) == total else "MISMATCH"))
        print(f"   {term}: {len(items)} of {total}")
        for x in items.values():
            rows.append(dict(search_term=term, repo_id=x["id"], full_name=x["full_name"],
                description=" ".join((x["description"] or "").split()), language=x["language"] or "",
                stars=x["stargazers_count"], fork=x["fork"], owner_type=x["owner"]["type"],
                created_at=x["created_at"], pushed_at=x["pushed_at"]))

    for g in GATEWAYS:
        run(g, date.fromisoformat(CREATED_FROM), end)
    write_csv("search_log.csv", log, ["utc_time", "query", "total_count", "kept", "status"])
    with open(path("run_info.json"), "w") as f:
        json.dump(dict(collection_date=end.isoformat(), pushed_since=pushed, min_stars=MIN_STARS, seed=SEED,
                       screen_first=SCREEN_FIRST, python=platform.python_version(), system=platform.system()), f, indent=1)
    write_csv("repos_raw.csv", rows, list(rows[0]))

# ---------------------------------------------------------------- step 2
def step2():
    if os.path.exists(path("repos_merged.csv")):
        return print("Step 2 already done")
    merged, raw = {}, read_csv("repos_raw.csv")
    for r in raw:
        if r["fork"] == "True":
            continue
        if r["repo_id"] in merged:
            merged[r["repo_id"]]["search_term"] += "+" + r["search_term"]
        else:
            merged[r["repo_id"]] = r
    rows = [merged[k] for k in sorted(merged, key=int)]
    random.Random(SEED).shuffle(rows)
    for i, r in enumerate(rows, 1):
        r["study_id"] = f"R{i:04d}"
    write_csv("repos_merged.csv", rows, ["study_id"] + [k for k in raw[0] if k != "study_id"])
    print(f"Step 2: {len(raw)} results became {len(rows)} different projects")

# ---------------------------------------------------------------- step 3
def head_commit(full_name):
    s, b = fetch(f"{WEB}/{full_name}.git/info/refs?service=git-upload-pack", 3000)
    if s in (401, 403, 404, 410, 451):
        return "", "unavailable"
    if s != 200:
        sys.exit(f"\nUnexpected answer {s} for {full_name}. Run this again later.")
    m = re.search(rb"([0-9a-f]{40}) HEAD\x00", b)
    return (m[1].decode(), "ok") if m else ("", "empty")

def step3():
    if os.path.exists(path("candidate_repos.csv")):
        return print("Step 3 already done")
    rows = read_csv("repos_merged.csv")
    print(f"Step 3: recording the exact version of {len(rows)} projects")
    with ThreadPoolExecutor(5) as ex:
        for i, (r, (sha, status)) in enumerate(zip(rows, ex.map(lambda r: head_commit(r["full_name"]), rows)), 1):
            r.update(commit_sha=sha, version_status=status, frozen_at=now())
            if i % 50 == 0:
                print(f"   {i} of {len(rows)}")
    bad = sum(r["version_status"] == "unavailable" for r in rows)
    if bad > max(5, len(rows) // 5):
        sys.exit(f"\n{bad} projects could not be opened, which is too many to be real. Your network may be blocking "
                 "github.com. Try another connection and run this again.")
    write_csv("candidate_repos.csv", rows, list(rows[0]))
    print(f"   not available any more: {bad}")

# ---------------------------------------------------------------- step 4
SKIP = {".git", "node_modules", "vendor", "dist", "build", ".next", "venv", ".venv", "__pycache__", "target", "bower_components"}
BINARY = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".mp4", ".woff", ".woff2", ".ttf", ".lock", ".map", ".min.js", ".min.css", ".svg")
PAY = re.compile(r"paystack|flutterwave|ravepay|verif-hash|FLWSECK|charge\.success|charge\.completed", re.I)
RELATED = re.compile(r"webhook|verify_?(payment|transaction)|payment_?(status|ref)|createHmac|hash_hmac|hmac\.new|mark_?(as_?)?paid|idempot", re.I)
HIDE = [
    (re.compile(r"(sk_(?:live|test)_|FLWSECK(?:_TEST)?-)[A-Za-z0-9-]{6,}"), r"\1[HIDDEN]"),
    (re.compile(r"\b(sk-|gh[pousr]_|xox[bap]-|AKIA|AIza|SG\.|whsec_)[A-Za-z0-9_\-.]{12,}"), r"\1[HIDDEN]"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"), "[HIDDEN_TOKEN]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), "[HIDDEN_PRIVATE_KEY]"),
    (re.compile(r"([a-z+]+://[^\s:/@'\"]+:)[^\s@'\"]+@", re.I), r"\1[HIDDEN]@"),
    (re.compile(r"((?:secret|password|passwd|token|api_?key|private_?key|hash)\w*[\"']?\s*(?:=>|[:=])\s*[\"'])(?![\"'])[A-Za-z0-9+/=_\-!@#$%^&*]{8,}(?=[\"'])", re.I), r"\1[HIDDEN]"),
    (re.compile(r"^(\s*(?:export\s+)?[A-Z0-9_]*(?:SECRET|PASSWORD|PASS|TOKEN|KEY|HASH)[A-Z0-9_]*[ \t]*=[ \t]*)(?![\"']?(?:sk_|FLWSECK))[\"']?[A-Za-z0-9+/=_\-!@#$%^&*.]{8,}[\"']?[ \t]*$", re.M), r"\1[HIDDEN]"),
]

def hide(text):
    for rx, sub in HIDE:
        text = rx.sub(sub, text)
    return text

def pack(r, zpath):
    """Makes one text file: project details, file list, README, then the payment-related files."""
    out = [f"STUDY_ID: {r['study_id']}", f"PROJECT: {r['full_name']}", f"COMMIT: {r['commit_sha']}",
           f"DESCRIPTION: {r['description']}", f"LANGUAGE: {r['language']}", f"STARS: {r['stars']}",
           f"CREATED: {r['created_at']}", f"FOUND BY: {r['search_term']}"]
    with zipfile.ZipFile(zpath) as z:
        names, readme, files = [], "", []
        for info in z.infolist():
            rel = info.filename.partition("/")[2]
            if not rel or info.is_dir() or SKIP & set(rel.split("/")[:-1]):
                continue
            names.append(rel)
            low = rel.lower()
            if low.endswith(BINARY) or low.endswith("package-lock.json") or info.file_size > 1_000_000:
                continue
            data = z.read(info)
            if b"\0" in data[:4000]:
                continue
            text = data.decode("utf-8", "replace")
            if low.rsplit("/", 1)[-1].startswith("readme") and (not readme or "/" not in rel):
                readme = text
                continue
            pay, rel_hits = len(PAY.findall(text)), len(RELATED.findall(text))
            if pay or rel_hits:
                docs = low.endswith((".md", ".txt", ".rst", ".html", ".css"))
                files.append((docs, not pay, -(pay + 3 * rel_hits), rel, text))
    out.append(f"\n===== FILE LIST ({len(names)} files) =====")
    out += names[:600] + ([f"... {len(names) - 600} more"] if len(names) > 600 else [])
    out += ["\n===== README (start) =====", hide(readme)[:5000]]
    used, left = 0, []
    for docs, _, _, rel, text in sorted(files):
        numbered = "\n".join(f"{n}: {line[:400]}" for n, line in enumerate(hide(text).splitlines(), 1))
        if used + min(len(numbered), MAX_FILE) > MAX_PROJECT:
            left.append(rel); continue
        note = " [CUT SHORT]" if len(numbered) > MAX_FILE else ""
        out += [f"\n===== FILE: {rel}{note} =====", numbered[:MAX_FILE]]
        used += min(len(numbered), MAX_FILE)
    if left:
        out += ["\n===== RELATED FILES NOT INCLUDED (no space) ====="] + left
    return "\n".join(out)

def step4():
    rows = read_csv("candidate_repos.csv")[:SCREEN_FIRST]
    print(f"Step 4: downloading {len(rows)} projects and packing their payment code")
    os.makedirs(path("downloads"), exist_ok=True)

    def one(r):
        zpath, note = path("downloads", r["study_id"] + ".zip"), "ok"
        if r["version_status"] != "ok":
            return r, None, r["version_status"]
        if not os.path.exists(zpath):
            s, b = fetch(f"{CODE}/{r['full_name']}/zip/{r['commit_sha']}", MAX_ZIP)
            if s != 200:
                return r, None, f"download failed ({s})"
            if len(b) > MAX_ZIP:
                return r, None, "too large to download"
            with open(zpath + ".part", "wb") as f:
                f.write(b)
            os.replace(zpath + ".part", zpath)
        try:
            return r, pack(r, zpath), note
        except zipfile.BadZipFile:
            os.remove(zpath)
            return r, None, "damaged download"

    report = []
    with zipfile.ZipFile("UPLOAD_THIS.zip.part", "w", zipfile.ZIP_DEFLATED) as z, ThreadPoolExecutor(3) as ex:
        for i, (r, text, note) in enumerate(ex.map(one, rows), 1):
            report.append(dict(study_id=r["study_id"], result=note))
            if text:
                z.writestr(f"projects/{r['study_id']}.txt", text)
            if i % 10 == 0:
                print(f"   {i} of {len(rows)}")
        write_csv("download_report.csv", report, ["study_id", "result"])
        for name in ("candidate_repos.csv", "repos_merged.csv", "repos_raw.csv", "search_log.csv", "download_report.csv", "run_info.json"):
            z.write(path(name), name)
    os.replace("UPLOAD_THIS.zip.part", "UPLOAD_THIS.zip")
    failed = [x for x in report if x["result"] != "ok"]
    print(f"   packed {len(rows) - len(failed)}, not available {len(failed)}")
    if any(x["result"].startswith(("download failed", "damaged")) for x in failed):
        print("   Some downloads failed. Run the same command once more to retry them.")

if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("Please install Python 3.10 or newer from python.org")
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(OUT, exist_ok=True)
    step1(); step2(); step3(); step4()
    print(f"\nFINISHED. Send UPLOAD_THIS.zip ({os.path.getsize('UPLOAD_THIS.zip') / 1e6:.1f} MB) to Claude.")
    print("Keep the study_data folder. Do not delete or rename anything in it.")
