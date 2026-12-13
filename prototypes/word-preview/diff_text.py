import sys, difflib, pymupdf as fitz
sys.path.insert(0, "src")
from rgpdf.search import extract_document
t = [extract_document(fitz.open(p)).text for p in sys.argv[1:3]]
print("lengths", len(t[0]), len(t[1]), "identical:", t[0] == t[1])
sm = difflib.SequenceMatcher(None, t[0], t[1], autojunk=False)
for tag, a0, a1, b0, b1 in [o for o in sm.get_opcodes() if o[0] != "equal"][:12]:
    print(tag, repr(t[0][max(0,a0-6):a1+6]), "->", repr(t[1][max(0,b0-6):b1+6]))
