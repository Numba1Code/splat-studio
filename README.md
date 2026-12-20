<p align="center"><img src="tools/icon.png" width="120" alt=""></p>

<h1 align="center">Splat Studio</h1>

<p align="center"><b>Video → Gaussian Splat, locally on your Windows PC.</b><br>
Drop a video, pick a quality, get a <code>.ply</code> ready for SuperSplat or Blender.<br>
<i>Vidéo → Gaussian Splat, en local sur ton PC Windows.</i></p>

<p align="center"><a href="#-english">English</a> · <a href="#-français">Français</a></p>

---

## 🇬🇧 English

> The app interface is in French; this guide explains every button.

### What it does

1. **Frames**: extracts the sharpest frames from the video (exact frame numbers kept).
2. **Cameras**: recovers the camera pose of every frame (COLMAP, on the GPU).
3. **Training**: builds the Gaussian Splat (Nerfstudio / splatfacto).
4. **Export**: `.ply` file, with automatic cleanup of the floating "ball" of stray points around the scene.

Everything runs **on your computer**: no account, your videos never leave your PC.

### Privacy and security

- **100 % local**: the app only listens on your PC (`127.0.0.1`) and rejects any request from another website or machine. No network viewer is opened during training.
- **No telemetry**: nothing is sent online, except the installer downloads.
- **Cleaned videos**: the copy kept in the project has no GPS location, device model, date or telemetry (DJI, GoPro). Frames are untouched. Your original video is never modified.
- **No personal paths** in project files (`job.json`, `frame_map.json`).
- **Verified install**: COLMAP is checked by SHA-256 and all Python versions are pinned.

### Requirements

| | Minimum | Recommended |
|---|---|---|
| OS | Windows 10 or 11, 64-bit | Windows 11 |
| GPU | **NVIDIA** RTX 20xx, 30xx or 40xx, 6 GB | 8 GB or more |
| RAM | 16 GB | 32 GB |
| Disk space | 15 GB for the install + 2 to 10 GB per project | SSD |
| NVIDIA driver | recent (nvidia.com) | |

> ⚠️ **RTX 50xx** cards are not supported yet (CUDA 11.8). AMD / Intel GPUs and Macs do not work.

### Installation (5 minutes of your time, 15–30 minutes of downloads)

#### 1. Download

- Open the **[Releases](../../releases)** page and download **Source code (zip)** of the latest version
  *(or, at the top of this page: green **Code** button → **Download ZIP**)*.
- Right-click the zip → **Extract All…** to a folder **with free space**, e.g. `D:\Splat Studio`.
  Avoid the Desktop or Downloads if your C: drive is nearly full.

#### 2. Install

- Open the extracted folder and **double-click `install.bat`**.
- If Windows shows "Windows protected your PC": **More info** → **Run anyway**
  (the script is not signed; you can read it in `install.ps1`).
- Let it run. The installer downloads **all dependencies** automatically:

| Dependency | Purpose | Source |
|---|---|---|
| Python 3.10 | app runtime | winget (python.org), if missing |
| ffmpeg | video decoding | winget (gyan.dev), if missing |
| COLMAP 3.11.1 (CUDA) | camera poses | official COLMAP GitHub |
| PyTorch 2.1.2 + CUDA 11.8 | GPU compute | pytorch.org |
| Nerfstudio 1.1.5 | splat training | PyPI |
| gsplat 1.4.0 (prebuilt) | Gaussian rasterization | docs.gsplat.studio |
| Others (see `requirements.txt`) | app server, OpenCV, SciPy… | PyPI |

  Everything goes **inside the app folder** (`.venv` and `tools`): nothing else is changed, except Python and ffmpeg if they were missing.
- At the end the window shows `GPU OK` then `Terminé` (done). A **Splat Studio** icon appears on the Desktop.

#### 3. Launch

Double-click the **Splat Studio** icon (or `run.bat`). The app opens in its own window.

### Usage

1. **Drop a video** in the box *Dépose une vidéo ici* (or click to pick one).
2. **Camera**: *Téléphone / appareil photo* (phone / regular camera) or *Grand-angle* (wide-angle: GoPro, DJI…). A wrong choice distorts the scene.
3. **Quality**:

| Mode | Frames kept | Training | Use |
|---|---|---|---|
| Rapide (fast) | 1.5 per second of video | 7,000 iterations | preview |
| Équilibré (balanced) | 2.5 / s | 15,000 | good result |
| Qualité max | 3.5 / s | 30,000 | fine details |
| Ultra | 4 / s | 50,000 (splatfacto-big) | most accurate, several hours |

4. Click **Créer le splat** (create), then download the result: **Nettoyé** (cleaned), **Moins strict** (lighter cleanup) or **Brut** (raw).
5. Open the `.ply` in [SuperSplat](https://supersplat.at/editor) or Blender.

Optional: *Début* / *Durée* = start time / duration (seconds) to use only part of the video.
The **output folder** is changed at the bottom left (*Changer* button).

#### Filming tips (70 % of the result)

- Move **slowly** around the subject, 2 or 3 loops at different heights.
- Lots of light, **locked exposure and focus** (long-press on the phone screen).
- Avoid motion blur, reflections, glass, plain white walls and anything moving (people, foliage).
- 1 to 5 minutes of video is great.

### With SplatMatch (Blender)

Each project contains everything **SplatMatch** (Blender add-on, coming soon) needs to align the real video exactly with the splat:
COLMAP model, frames, video, splat, `dataparser_transforms.json` and **`frame_map.json`** (exact frame → video frame mapping).
In Blender: SplatMatch → *Project folder* → select the project folder (**Ouvrir le dossier** button in Splat Studio).

### Troubleshooting

<details><summary><b>The PC freezes / Avast "CyberCapture"</b></summary>

The antivirus scans every unknown program (especially `colmap.exe`) and every image written.
Add an exception limited to COLMAP: Avast → Menu → Settings → General → Exceptions → `D:\Splat Studio\tools\colmap\*` (your path).
Avoid excluding the whole folder.
</details>

<details><summary><b>The scene is a "ball" with a tiny scene in the middle</b></summary>

- Check the **Camera** choice (phone ≠ wide-angle).
- Download the **Nettoyé** (cleaned) version.
- Plain walls have no detail to track: film with more light and more objects in view.
</details>

<details><summary><b>"COLMAP n'a reconstruit que X images" (only X frames reconstructed)</b></summary>

The video moves too fast or is blurry. Use *Début* / *Durée* to keep only a slow section.
</details>

<details><summary><b>GPU out of memory</b></summary>

The app retries automatically with fewer details, then at half resolution. Close other GPU-heavy software (games, browsers with many tabs).
</details>

<details><summary><b>Uninstall</b></summary>

Delete the app folder and the Desktop icon. Your projects are in the chosen output folder (by default `SplatStudio` inside the app folder).
</details>

### Licenses

- Splat Studio code is **MIT** licensed (see [LICENSE](LICENSE)).
- Software downloaded by the installer keeps its own license (see [THIRD_PARTY.md](THIRD_PARTY.md)).
  In particular, COLMAP's GPU feature extraction (SiftGPU) is for **educational, research or non-profit** use only:
  Splat Studio is therefore free and intended for non-commercial use.

---

## 🇫🇷 Français

### Ce que ça fait

1. **Images** : extrait les images les plus nettes de la vidéo (numéro de frame exact gardé).
2. **Caméras** : retrouve la position de la caméra pour chaque image (COLMAP, sur la carte graphique).
3. **Entraînement** : crée le Gaussian Splat (Nerfstudio / splatfacto).
4. **Export** : fichier `.ply`, avec un nettoyage automatique de la « boule » de points parasites autour de la scène.

Tout tourne **sur ton ordinateur** : pas de compte, pas d'envoi de tes vidéos sur internet.

### Confidentialité et sécurité

- **100 % local** : l'appli n'écoute que ton PC (`127.0.0.1`) et refuse toute requête venant d'un autre site ou d'une autre machine. Aucune visionneuse réseau n'est ouverte pendant l'entraînement.
- **Aucune télémétrie** : rien n'est envoyé sur internet, sauf les téléchargements de l'installation.
- **Vidéos nettoyées** : la copie de la vidéo gardée dans le projet ne contient plus la position GPS, le modèle de l'appareil, la date ni la télémétrie (DJI, GoPro). Les images restent identiques. Ta vidéo d'origine n'est jamais modifiée.
- **Pas de chemin personnel** dans les fichiers du projet (`job.json`, `frame_map.json`).
- **Installation vérifiée** : COLMAP est contrôlé par empreinte SHA-256 et toutes les versions Python sont fixées.

### Configuration requise

| | Minimum | Conseillé |
|---|---|---|
| Système | Windows 10 ou 11, 64 bits | Windows 11 |
| Carte graphique | **NVIDIA** RTX 20xx, 30xx ou 40xx, 6 Go | 8 Go ou plus |
| Mémoire vive | 16 Go | 32 Go |
| Espace disque | 15 Go pour l'installation + 2 à 10 Go par projet | SSD |
| Pilote NVIDIA | récent (nvidia.com) | |

> ⚠️ Les cartes **RTX 50xx** ne sont pas encore prises en charge (CUDA 11.8). Les cartes AMD / Intel et les Mac ne fonctionnent pas.

### Installation (5 minutes de ton temps, 15 à 30 minutes de téléchargement)

#### 1. Télécharger

- Va sur la page **[Releases](../../releases)** du projet et télécharge **Source code (zip)** de la dernière version
  *(ou, en haut de cette page : bouton vert **Code** → **Download ZIP**)*.
- Clic droit sur le zip → **Extraire tout…** vers un dossier **qui a de la place**, par exemple `D:\Splat Studio`.
  Évite le Bureau ou Téléchargements si ton disque C: est presque plein.

#### 2. Installer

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

#### 3. Lancer

Double-clique sur l'icône **Splat Studio** (ou sur `run.bat`). L'appli s'ouvre dans sa propre fenêtre.

### Utilisation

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

#### Bien filmer (70 % du résultat)

- Tourne **lentement** autour du sujet, en 2 ou 3 tours à des hauteurs différentes.
- Beaucoup de lumière, **exposition et mise au point bloquées** (appui long sur l'écran du téléphone).
- Évite le flou de bougé, les reflets, les vitres, les murs blancs unis et ce qui bouge (gens, feuillage).
- 1 à 5 minutes de vidéo, c'est très bien.

### Avec SplatMatch (Blender)

Chaque projet contient tout ce dont **SplatMatch** (addon Blender, bientôt disponible) a besoin pour recaler exactement la vidéo réelle sur le splat :
modèle COLMAP, images, vidéo, splat, `dataparser_transforms.json` et **`frame_map.json`** (correspondance exacte image → frame vidéo).
Dans Blender : SplatMatch → *Project folder* → choisis le dossier du projet (bouton **Ouvrir le dossier** dans Splat Studio).

### Problèmes fréquents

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

### Licences

- Le code de Splat Studio est sous licence **MIT** (voir [LICENSE](LICENSE)).
- Les logiciels téléchargés par l'installeur gardent leur propre licence (voir [THIRD_PARTY.md](THIRD_PARTY.md)).
  En particulier, la détection GPU de COLMAP (SiftGPU) est réservée à un usage **éducatif, de recherche ou non lucratif** :
  Splat Studio est donc gratuit et destiné à un usage non commercial.
