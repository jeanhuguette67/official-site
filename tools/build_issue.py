#!/usr/bin/env python3
"""Génère les pages du site pour un numéro à partir de son PDF et de son sommaire.

Usage :  python tools/build_issue.py          # tous les numéros pas encore générés
         python tools/build_issue.py 21       # un numéro précis
         python tools/build_issue.py 21 --force   # régénère (écrase les pages existantes)

Entrées : sources/<n>/<fichier>.pdf, sources/<n>/sommaire.yml, et (facultatif) sources/<n>/textes/<nom>.md
Sorties : content/numeros/<n>/ (pages) et static/numeros/<n>/pages/ (images des pages du PDF)
"""
import re, sys, unicodedata
from pathlib import Path
import pymupdf, yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LARGEUR = 1300  # largeur en pixels des images de pages


def slugify(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60] or "article"


def pages_de(valeur):
    if isinstance(valeur, int):
        return [valeur]
    if isinstance(valeur, list):
        return [int(v) for v in valeur]
    a, _, b = str(valeur).partition("-")
    return list(range(int(a), int(b or a) + 1))


def paragraphes(page):
    """Texte d'une page, découpé en paragraphes d'après les écarts verticaux."""
    lignes = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            t = "".join(s["text"] for s in l["spans"]).strip()
            if t:
                lignes.append((l["bbox"][1], l["bbox"][3], l["bbox"][0], t))
    lignes.sort(key=lambda x: (round(x[0] / 4), x[2]))
    paras, cur, prev = [], [], None
    for y0, y1, x0, t in lignes:
        h = max(y1 - y0, 1)
        marqueur = re.match(r"^(\d+\)|[\$%µ@]\)|[-•]\s)", t)
        if cur and ((prev and (y0 - prev[1]) > 0.55 * h) or marqueur):
            paras.append(" ".join(cur)); cur = []
        cur.append(t); prev = (y0, y1)
    if cur:
        paras.append(" ".join(cur))
    sortie = []
    for p in paras:
        p = re.sub(r"\s+", " ", p).strip()
        if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", p)) < 4 or re.match(r"^@?JOURNALOFFICIEL", p, re.I):
            continue
        p = re.sub(r"(?<=[A-Za-zÀ-ÿ\)\?\!])\s\d{1,2}$", "", p)  # numéro de page en fin de ligne
        sortie.append(p)
    return sortie


def sans_titre(paras, titre):
    """Retire le titre de l'article s'il est resté collé au début du texte extrait."""
    if not paras:
        return paras
    norm = lambda s: re.sub(r"[\s’'\u2019]", "", s).lower()
    t, p = norm(titre), paras[0]
    if t and norm(p).startswith(t):
        k = cut = 0
        for j, ch in enumerate(p):
            if k < len(t) and norm(ch) == t[k]:
                k += 1
            if k == len(t):
                cut = j + 1; break
        reste = p[cut:].strip()
        return ([reste] if reste else []) + paras[1:]
    return paras


def echapper(t):
    t = re.sub(r"([\\`*_{}\[\]<>#|~])", r"\\\1", t)
    t = re.sub(r"^(\d+)([.)])", r"\1\\\2", t)
    return re.sub(r"^([-+])\s", r"\\\1 ", t)


def front(d):
    return "---\n" + yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=1000) + "---\n\n"


def construire(n, force=False):
    src = ROOT / "sources" / str(n)
    sommaire = yaml.safe_load((src / "sommaire.yml").read_text(encoding="utf-8"))
    out = ROOT / "content" / "numeros" / str(n)
    if (out / "_index.md").exists() and not force:
        print(f"n°{n} : déjà généré (utilisez --force pour régénérer)"); return
    pdf = src / sommaire["pdf"]
    doc = pymupdf.open(pdf)
    img_dir = ROOT / "static" / "numeros" / str(n) / "pages"
    img_dir.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)
    dims = {}
    for i, page in enumerate(doc, 1):
        z = LARGEUR / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        im.save(img_dir / f"p{i:02d}.webp", "WEBP", quality=82, method=6)
        dims[i] = (im.width, im.height)
    base = f"numeros/{n}/pages"
    taille = round(pdf.stat().st_size / 1e6, 1)
    intro = sommaire.get("introduction")
    if not intro:
        intro = "\n\n".join(paragraphes(doc[0]))
    intro = "\n\n".join(echapper(p) for p in intro.strip().split("\n\n")) if not sommaire.get("introduction") else intro.strip()
    (out / "_index.md").write_text(front({
        "title": f"N°{n} · {sommaire['theme']}", "type": "numero", "numero": n, "theme": sommaire["theme"],
        "date": sommaire["date"], "accroche": sommaire.get("accroche", ""),
        "couverture": f"{base}/p01.webp", "couverture_largeur": dims[1][0], "couverture_hauteur": dims[1][1],
        "pdf": f"numeros/{n}/{sommaire['pdf']}", "pdf_taille": f"{taille:.1f}".replace(".", ",") + " Mo",
        "pages_total": len(doc),
    }) + intro + "\n", encoding="utf-8")
    for art in sommaire["articles"]:
        pgs = pages_de(art["pages"])
        slug = slugify(art["titre"])
        texte = None
        if art.get("texte"):
            texte = (src / "textes" / f"{art['texte']}.md").read_text(encoding="utf-8").strip()
        else:
            paras = [p for pg in pgs for p in paragraphes(doc[pg - 1])]
            paras = sans_titre(paras, art["titre"])
            # le premier paragraphe court sans point final est en général le titre dessiné en image
            if paras and len(paras[0].split()) <= 10 and not paras[0].endswith((".", "!", "?", "»")):
                paras = paras[1:]
            ital = lambda p: "*" + echapper(p[1:-1].strip()) + "*" if len(p) > 2 and p[0] == p[-1] == "*" else echapper(p)
            texte = "\n\n".join(ital(p) for p in paras) or None
        etiquette = f"{pgs[0]}" if len(pgs) == 1 else f"{pgs[0]}–{pgs[-1]}"
        desc = art.get("description") or (re.sub(r"\s+", " ", texte)[:160] if texte else "")
        (out / f"{slug}.md").write_text(front({
            "title": art["titre"], "type": "article", "date": sommaire["date"], "weight": pgs[0],
            "numero": n, "rubriques": [art["rubrique"]], "auteurs": art.get("auteurs", []),
            "pages_label": etiquette, "description": desc,
            "images": [{"src": f"{base}/p{p:02d}.webp", "l": dims[p][0], "h": dims[p][1],
                        "alt": f"Page {p} du journal : {art['titre']}"} for p in pgs],
        }) + (texte + "\n" if texte else ""), encoding="utf-8")
    print(f"n°{n} : {len(sommaire['articles'])} articles, {len(doc)} pages")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    nums = [int(a) for a in args] or sorted(int(p.name) for p in (ROOT / "sources").iterdir() if (p / "sommaire.yml").exists())
    for n in nums:
        construire(n, force)
