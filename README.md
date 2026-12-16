# Le Neuget’s — site du journal

Site statique (Hugo) du journal du lycée. Instagram : @journalofficielneugets.

## Mettre le site en ligne (GitHub Pages)
1. Créez un dépôt GitHub et envoyez-y tout ce dossier (branche `main`).
2. Dans *Settings → Pages*, choisissez *Source : GitHub Actions*.
3. Le site se construit et se publie tout seul à chaque envoi (onglet *Actions*).

Pour Netlify : importez le dépôt, le fichier `netlify.toml` fait le reste.

## Publier un nouveau numéro
1. Créez le dossier `sources/22/` (le numéro suivant) et déposez-y :
   - le PDF du numéro,
   - un fichier `sommaire.yml` : copiez celui de `sources/21/` et adaptez (titres, pages, rubriques, auteurs).
2. Facultatif : pour les pages du PDF qui sont des images (ou une mise en page à bulles), écrivez le texte dans `sources/22/textes/nom.md` et indiquez `texte: nom` dans le sommaire.
3. Envoyez sur GitHub : les pages sont créées automatiquement (une page par article, les images des pages, le PDF à télécharger).

Pour régénérer un numéro déjà créé après une correction : `python tools/build_issue.py 21 --force` (écrase les pages du numéro).

## En local
```
pip install -r requirements.txt
python tools/build_issue.py
hugo server
```

## À compléter
- `hugo.toml` : `mentions` (directeur de publication, etc.).
