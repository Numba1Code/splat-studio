<p align="center"><img src="tools/icon.png" width="120" alt=""></p>

<h1 align="center">Splat Studio</h1>

<p align="center"><b>Vidéo → Gaussian Splat, en local sur ton PC Windows.</b><br>
Glisse une vidéo, choisis une qualité, récupère un fichier <code>.ply</code> prêt pour SuperSplat ou Blender.</p>

---

## Ce que ça fait

1. **Images** : extrait les images les plus nettes de la vidéo (numéro de frame exact gardé).
2. **Caméras** : retrouve la position de la caméra pour chaque image (COLMAP, sur la carte graphique).
3. **Entraînement** : crée le Gaussian Splat (Nerfstudio / splatfacto).
4. **Export** : fichier `.ply`, avec un nettoyage automatique de la « boule » de points parasites autour de la scène.

Tout tourne **sur ton ordinateur** : pas de compte, pas d'envoi de tes vidéos sur internet.

## Confidentialité et sécurité

- **100 % local** : l'appli n'écoute que ton PC (`127.0.0.1`) et refuse toute requête venant d'un autre site ou d'une autre machine. Aucune visionneuse réseau n'est ouverte pendant l'entraînement.
- **Aucune télémétrie** : rien n'est envoyé sur internet, sauf les téléchargements de l'installation.
- **Vidéos nettoyées** : la copie de la vidéo gardée dans le projet ne contient plus la position GPS, le modèle de l'appareil, la date ni la télémétrie (DJI, GoPro). Les images restent identiques. Ta vidéo d'origine n'est jamais modifiée.
- **Pas de chemin personnel** dans les fichiers du projet (`job.json`, `frame_map.json`).
- **Installation vérifiée** : COLMAP est contrôlé par empreinte SHA-256 et toutes les versions Python sont fixées.

## Configuration requise

| | Minimum | Conseillé |
|---|---|---|
| Système | Windows 10 ou 11, 64 bits | Windows 11 |
| Carte graphique | **NVIDIA** RTX 20xx, 30xx ou 40xx, 6 Go | 8 Go ou plus |
| Mémoire vive | 16 Go | 32 Go |
| Espace disque | 15 Go pour l'installation + 2 à 10 Go par projet | SSD |
| Pilote NVIDIA | récent (nvidia.com) | |

> ⚠️ Les cartes **RTX 50xx** ne sont pas encore prises en charge (CUDA 11.8). Les cartes AMD / Intel et les Mac ne fonctionnent pas.

## Installation (5 minutes de ton temps, 15 à 30 minutes de téléchargement)

### 1. Télécharger

- Va sur la page **[Releases](../../releases)** du projet et télécharge le dernier `Splat-Studio-x.y.zip`
  *(ou, en haut de cette page : bouton vert **Code** → **Download ZIP**)*.
- Clic droit sur le zip → **Extraire tout…** vers un dossier **qui a de la place**, par exemple `D:\Splat Studio`.
  Évite le Bureau ou Téléchargements si ton disque C: est presque plein.

### 2. Installer

- Ouvre le dossier extrait et **double-clique sur `install.bat`**.
- Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** → **Exécuter quand même**
  (le script n'est pas signé, son contenu est lisible dans `install.ps1`).
- Laisse la fenêtre travailler. L'installeur télécharge automatiquement **toutes les dépendances** :

| Dépendance | Rôle | Source |
|---|---|---|
| Python 3.10 | langage de l'appli | winget (python.org), si absent |
| ffmpeg | lecture de la vidéo | winget (gyan.dev), si absent |
| COLMAP 3.11.1 (CUDA) | position des caméras | GitHub officiel de COLMAP |
| PyTorch 2.1.2 + CUDA 11.8 | calcul sur la carte graphique | pytorch.org |
| Nerfstudio 1.1.5 | entraînement du splat | PyPI |
| gsplat 1.4.0 (précompilé) | rendu des gaussiennes | docs.gsplat.studio |
| Autres (voir `requirements.txt`) | serveur de l'appli, OpenCV, SciPy… | PyPI |

  Tout est installé **dans le dossier de l'appli** (`.venv` et `tools`) : rien n'est modifié ailleurs, sauf Python et ffmpeg s'ils manquaient.
- À la fin, la fenêtre affiche `GPU OK` puis `Terminé`. Une icône **Splat Studio** apparaît sur le Bureau.

### 3. Lancer

Double-clique sur l'icône **Splat Studio** (ou sur `run.bat`). L'appli s'ouvre dans sa propre fenêtre.

## Utilisation

1. **Dépose une vidéo** (ou clique pour la choisir).
2. **Caméra** : *Téléphone / appareil photo* ou *Grand-angle (GoPro…)*. Un mauvais choix déforme la scène.
3. **Qualité** :

| Mode | Images gardées | Entraînement | Usage |
|---|---|---|---|
| Rapide | 1,5 par seconde de vidéo | 7 000 itérations | aperçu |
| Équilibré | 2,5 / s | 15 000 | bon rendu |
| Qualité max | 3,5 / s | 30 000 | détails fins |
| Ultra | 4 / s | 50 000 (splatfacto-big) | le plus précis, plusieurs heures |

4. **Créer le splat**, puis télécharge le résultat : **Nettoyé**, **Moins strict** ou **Brut**.
5. Ouvre le `.ply` dans [SuperSplat](https://supersplat.at/editor) ou dans Blender.

Le **dossier de sortie** se change en bas à gauche (bouton *Changer*).

### Bien filmer (70 % du résultat)

- Tourne **lentement** autour du sujet, en 2 ou 3 tours à des hauteurs différentes.
- Beaucoup de lumière, **exposition et mise au point bloquées** (appui long sur l'écran du téléphone).
- Évite le flou de bougé, les reflets, les vitres, les murs blancs unis et ce qui bouge (gens, feuillage).
- 1 à 5 minutes de vidéo, c'est très bien.

## Avec SplatMatch (Blender)

Chaque projet contient tout ce dont **SplatMatch** (addon Blender, bientôt disponible) a besoin pour recaler exactement la vidéo réelle sur le splat :
modèle COLMAP, images, vidéo, splat, `dataparser_transforms.json` et **`frame_map.json`** (correspondance exacte image → frame vidéo).
Dans Blender : SplatMatch → *Project folder* → choisis le dossier du projet (bouton **Ouvrir le dossier** dans Splat Studio).

## Problèmes fréquents

<details><summary><b>Le PC gèle / Avast « CyberCapture »</b></summary>

L'antivirus analyse chaque programme inconnu (notamment `colmap.exe`) et chaque image écrite.
Ajoute une exception limitée à COLMAP : Avast → Menu → Paramètres → Général → Exceptions → `D:\Splat Studio\tools\colmap\*` (ton chemin).
Évite d'exclure tout le dossier : l'antivirus continuerait sinon d'ignorer tout ce qui s'y trouve.
</details>

<details><summary><b>La scène est une « boule » avec la scène en petit au centre</b></summary>

- Vérifie le choix **Caméra** (téléphone ≠ grand-angle).
- Télécharge la version **Nettoyé**.
- Les murs unis n'ont pas de détails à suivre : filme avec plus de lumière et d'objets dans le champ.
</details>

<details><summary><b>« COLMAP n'a reconstruit que X images »</b></summary>

La vidéo bouge trop vite ou est floue. Utilise *Début* / *Durée* pour ne garder qu'un passage lent.
</details>

<details><summary><b>Mémoire GPU saturée</b></summary>

L'appli relance seule avec moins de détails, puis en résolution /2. Ferme les autres logiciels qui utilisent la carte graphique (jeux, navigateurs avec beaucoup d'onglets).
</details>

<details><summary><b>Désinstaller</b></summary>

Supprime le dossier de l'appli et l'icône du Bureau. Tes projets sont dans le dossier de sortie choisi (par défaut `SplatStudio` dans le dossier de l'appli).
</details>

## Licences

- Le code de Splat Studio est sous licence **MIT** (voir [LICENSE](LICENSE)).
- Les logiciels téléchargés par l'installeur gardent leur propre licence (voir [THIRD_PARTY.md](THIRD_PARTY.md)).
  En particulier, la détection GPU de COLMAP (SiftGPU) est réservée à un usage **éducatif, de recherche ou non lucratif** :
  Splat Studio est donc gratuit et destiné à un usage non commercial.
