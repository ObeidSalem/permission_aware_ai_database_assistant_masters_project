"""Pack the project for reviewers. Only listed files go in, and the program stops if it finds private information.
Use: pack.py output.zip"""
import glob, os, re, sys, zipfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); NAME = "permission_aware_ai_database_assistant_masters_project"
WANT = ["README.md", "LICENSE", "requirements.txt", "Dockerfile", "compose.yaml", ".dockerignore", ".gitignore", "results_viewer.html", "code/*.py", "data/questions.json", "data/frozen.json", "data/results_*.jsonl", "data/original/*", "figures/*.png", "report/*.pdf"]
SKIP = {"code/pilot_test.py"}      # early trial, not part of the method
home = os.path.basename(os.path.expanduser("~"))
PRIVATE = re.compile("|".join([re.escape(home), r"[A-Z]:[\\/]Users", r"Other computers", r"A99\d{6,}", r"@(gmail|amity)", r"BEGIN [A-Z ]*PRIVATE KEY"]), re.I)
files = sorted({os.path.relpath(f, ROOT).replace("\\", "/") for w in WANT for f in glob.glob(os.path.join(ROOT, w))} - SKIP); bad = []
for f in files:
    if not f.endswith((".png", ".pdf", ".db", ".sqlite")):
        for i, line in enumerate(open(os.path.join(ROOT, f), encoding="utf-8"), 1):
            if (m := PRIVATE.search(re.sub(r"(Author: |Copyright \(c\) 2026 )Obeid Salem Ahmed Bashwar", "", line))) and f != "code/pack.py": bad.append(f"{f} line {i}: {m[0]}")
for w in WANT:
    if not glob.glob(os.path.join(ROOT, w)): print("missing:", w)
if "_GO_HERE" in open(os.path.join(ROOT, "README.md"), encoding="utf-8").read(): print("README.md still waits for the results")
if bad: sys.exit("Private information found, nothing packed:\n" + "\n".join(bad))
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for f in files: z.write(os.path.join(ROOT, f), f"{NAME}/{f}")
print(len(files), "files,", round(os.path.getsize(sys.argv[1]) / 1e6, 1), "MB:", *files, sep="\n  ")
