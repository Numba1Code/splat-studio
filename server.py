import json, re, os, sys, shutil, struct, subprocess, threading, time, uuid, socket
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
import uvicorn

HERE = Path(__file__).resolve().parent
CONF = HERE / "settings.json"   # dossier de sortie choisi dans l'appli (+ anciens dossiers, pour retrouver les projets)
try: SET = json.loads(CONF.read_text(encoding="utf-8"))
except Exception: SET = {}
DATA = Path(os.environ.get("SPLAT_DATA") or SET.get("data") or HERE / "SplatStudio"); DATA.mkdir(parents=True, exist_ok=True)
# (itérations, images gardées par seconde de vidéo) : aucune limite au nombre total d'images
PRESETS = {"rapide": (7000, 1.5), "equilibre": (15000, 2.5), "max": (30000, 3.5), "ultra": (50000, 4.0)}
MIN_IMGS = 120                       # vidéo courte : on monte la cadence (jusqu'à 6 img/s) pour avoir au moins ça
CAMERAS = {"normal": "OPENCV", "fisheye": "OPENCV_FISHEYE"}   # téléphone / appareil photo, ou grand-angle (GoPro…)
MAX_SIDE = 1600                      # plus grand côté des images (6 Go de VRAM : ne pas monter)
OVERSAMPLE = 3                       # candidates extraites par image gardée (on garde la plus nette)
EXHAUSTIVE_MAX = 250                 # au-delà : appariement séquentiel + détection de boucles (longues vidéos)
SCRIPTS = Path(sys.executable).parent  # ns-train.exe, ns-export.exe… du venv
JOBS, PROCS = {}, {}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

# --- Sécurité : l'appli ne répond qu'à elle-même, sur ce PC -------------------------------
# * Host : bloque le « DNS rebinding » (un site qui se fait passer pour 127.0.0.1).
# * Origin / Sec-Fetch-Site : bloque les actions déclenchées par une autre page du navigateur (CSRF).
# * Identifiants de projet : 8 caractères hexadécimaux connus, jamais de chemin (« ..\ »).
from starlette.responses import PlainTextResponse
PORT = 7860
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ORIGINS = {f"http://{h}" for h in HOSTS}
JOB_ID = re.compile(r"[0-9a-f]{8}")

@app.middleware("http")
async def local_only(request, call_next):
    if request.headers.get("host", "") not in HOSTS:
        return PlainTextResponse("Hôte refusé", status_code=403)
    origin = request.headers.get("origin")
    site = request.headers.get("sec-fetch-site")
    if request.method not in ("GET", "HEAD") or request.url.path.startswith("/api/"):
        if (origin and origin not in ORIGINS) or (site and site not in ("same-origin", "none")):
            return PlainTextResponse("Requête refusée", status_code=403)
    return await call_next(request)

def known(i):
    """Projet existant, identifiant valide : sinon 404 (aucun chemin construit à partir de l'URL)."""
    if not JOB_ID.fullmatch(i or "") or i not in JOBS: raise HTTPException(404)
    return JOBS[i]

ENV = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8", COLUMNS="160")


def jd(i):
    j = JOBS.get(i)
    return Path(j["dir"]) if j and j.get("dir") else DATA / i
def save(j):  # sans "dir" (chemin complet du PC) : recalculé au chargement
    (jd(j["id"]) / "job.json").write_text(json.dumps({k: v for k, v in j.items() if k not in ("tail", "dir")}), encoding="utf-8")
# Lancés via python.exe (signé) plutôt que les ns-*.exe générés par pip (non signés) :
# Avast CyberCapture bloque et analyse chaque .exe inconnu, ce qui peut geler le PC.
MODULES = {"ns-train": "nerfstudio.scripts.train", "ns-export": "nerfstudio.scripts.exporter",
           "ns-process-data": "nerfstudio.scripts.process_data"}
def tool(name): return [sys.executable, "-m", MODULES[name]]


def kill_tree(p):
    if p and p.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)


# ---------------------------------------------------------------------------
# Étapes 0 et 1 (images + COLMAP) : exécutées dans un sous-processus « server.py prep »
# pour pouvoir être annulées et journalisées comme le reste.
# ---------------------------------------------------------------------------

def colmap_exe():
    for c in sorted((HERE / "tools" / "colmap").rglob("colmap.exe")):
        return c
    w = shutil.which("colmap")
    if w: return Path(w)
    raise SystemExit("ERREUR : COLMAP introuvable (relance install.bat).")


def free_mem():
    """Mémoire que Windows peut encore attribuer (RAM + fichier d'échange), en Go."""
    import ctypes
    class M(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("ram", "ram_free", "commit", "commit_free", "virt", "virt_free", "ext")]
    m = M(); m.size = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.commit_free / 1e9


def _count_frames(v):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(v)], capture_output=True, text=True)
    return p.stdout.strip()


def strip_metadata(V):
    """Retire de la copie de la vidéo ce qui peut identifier le lieu ou l'appareil : tags (GPS, modèle,
    date), chapitres, flux de télémétrie (GPS DJI/GoPro), miniatures. Images copiées telles quelles (pas de
    réencodage), rotation d'affichage conservée : mêmes frames, même numérotation pour SplatMatch."""
    tmp = V.with_name("video_clean" + V.suffix)
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(V),
                        "-map", "0:V:0", "-map", "0:a?", "-c", "copy", "-map_metadata", "-1", "-map_chapters", "-1",
                        "-fflags", "+bitexact", str(tmp)])
    if r.returncode == 0 and tmp.exists() and _count_frames(tmp) == _count_frames(V):
        os.replace(tmp, V); print("Métadonnées de la vidéo retirées (GPS, appareil, date).", flush=True)
    else:
        if tmp.exists(): tmp.unlink()
        print("Métadonnées de la vidéo conservées (format non pris en charge).", flush=True)


def prep(d, rate, start, dur, camera="fisheye"):
    import cv2, numpy as np
    d = Path(d); os.chdir(d); rate = float(rate)
    CAMERA_MODEL = CAMERAS.get(camera, "OPENCV_FISHEYE")
    V = sorted(d.glob("video.*"))[0]
    tot = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(V)],
                               capture_output=True, text=True).stdout.strip() or 0)
    s = float(start or 0)
    eff = float(dur) if dur else max(1.0, tot - s)
    fps = max(rate, min(6.0, MIN_IMGS / eff))
    fps_c = min(30.0, fps * OVERSAMPLE)
    cand, imgs = d / "proc" / "cand", d / "proc" / "images"
    shutil.rmtree(d / "proc", ignore_errors=True)
    cand.mkdir(parents=True); imgs.mkdir(parents=True); (d / "proc" / "colmap" / "sparse").mkdir(parents=True)

    print("## 0", flush=True)
    strip_metadata(V)
    # Infos vidéo au format de SplatMatch (résolution affichée : rotation des téléphones prise en compte)
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                         "stream=width,height,r_frame_rate,nb_read_packets,nb_frames:stream_side_data=rotation:stream_tags=rotate",
                         "-of", "json", str(V)], capture_output=True, text=True)
    st = (json.loads(pr.stdout or "{}").get("streams") or [{}])[0]
    from fractions import Fraction
    try: vfr = Fraction(st.get("r_frame_rate", "30/1"))
    except Exception: vfr = Fraction(30)
    vfps = float(vfr) or 30.0
    rot = 0
    for sd in st.get("side_data_list", []):
        if "rotation" in sd: rot = int(float(sd["rotation"]))
    rot = rot or int(float(st.get("tags", {}).get("rotate", 0)))
    vw, vh = int(st.get("width") or 0), int(st.get("height") or 0)
    if rot % 180: vw, vh = vh, vw
    count = int(st.get("nb_read_packets") or st.get("nb_frames") or 0)

    # Sélection par index de frame décodée (pas par horodatage) : correspondance image -> frame exacte.
    step = max(1, round(vfps / fps_c))
    first = round(s * vfps)
    last = first + round(eff * vfps) - 1
    sc = f"scale='if(gt(iw,ih),min({MAX_SIDE},iw),-2)':'if(gt(iw,ih),-2,min({MAX_SIDE},ih))'"
    sel = f"select='between(n\\,{first}\\,{last})*not(mod(n-{first}\\,{step}))'"
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(V), "-vf", f"{sel},{sc}",
                        "-fps_mode", "passthrough", "-start_number", "0", "-q:v", "2", str(cand / "%08d.jpg")])
    if r.returncode: raise SystemExit("ERREUR : ffmpeg n'a pas pu lire la vidéo.")
    c = sorted(cand.glob("*.jpg"))
    keep = max(10, min(len(c), round(fps * eff)))
    # netteté = variance du laplacien ; on garde la meilleure image de chaque tranche de temps
    sharp = []
    for f in c:
        g = cv2.imread(str(f), cv2.IMREAD_REDUCED_GRAYSCALE_2)
        sharp.append(cv2.Laplacian(g, cv2.CV_64F).var() if g is not None else 0.0)
    sharp = np.array(sharp)
    frame_of = {}
    for grp in np.array_split(np.arange(len(c)), keep):
        if len(grp):
            i = int(grp[np.argmax(sharp[grp])])
            frame = first + i * step                       # index de frame dans la vidéo (0 = 1re image)
            name = f"frame_{frame:06d}.jpg"                # nommage SplatMatch : le nom = numéro de frame
            shutil.move(str(c[i]), str(imgs / name)); frame_of[name] = frame
    shutil.rmtree(cand, ignore_errors=True)
    # à la racine du projet (là où SplatMatch la cherche), pas dans images/ que lisent COLMAP et nerfstudio
    (d / "frame_map.json").write_text(json.dumps({
        "format": "splatmatch.frame_map", "version": 1,
        "video": {"path": V.name, "width": vw, "height": vh, "fps": vfps,
                  "fps_rational": [vfr.numerator, vfr.denominator], "frame_count": count},
        "frames": dict(sorted(frame_of.items(), key=lambda kv: kv[1]))}, indent=2), encoding="utf-8")
    NIMG = len(list(imgs.glob("*.jpg")))
    print(f"Images extraites : {NIMG} (les plus nettes parmi {len(c)} candidates)", flush=True)
    if NIMG < 10: raise SystemExit("ERREUR : pas assez d'images extraites.")

    print("## 1", flush=True)
    exe = colmap_exe()
    root = exe.parent.parent
    env = dict(os.environ, PATH=os.pathsep.join([str(exe.parent), str(root / "lib"), os.environ.get("PATH", "")]),
               QT_PLUGIN_PATH=str(root / "plugins" if (root / "plugins").exists() else root / "lib" / "plugins"))

    def cm(*a, tail=2, check=True):
        p = subprocess.run([str(exe), *a], capture_output=True, text=True, errors="replace", env=env)
        out = (p.stdout + p.stderr).strip().splitlines()
        for l in out[-tail:]: print(l, flush=True)
        if check and p.returncode: raise SystemExit(f"ERREUR : colmap {a[0]} a échoué (code {p.returncode}).")
        return p.returncode

    def helptext(cmd):
        p = subprocess.run([str(exe), cmd, "-h"], capture_output=True, text=True, errors="replace", env=env)
        return p.stdout + p.stderr

    def opt(h, *names):  # nom d'option selon la version de COLMAP (3.x : Sift*, 4.x : Feature*)
        return next((n for n in names if n in h), None)

    def flags(h, pairs):
        out = []
        for names, val in pairs:
            n = opt(h, *names)
            if n: out += [f"--{n}", val]
        return out

    W, H = map(int, subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0",
                                    str(sorted(imgs.glob("*.jpg"))[0])], capture_output=True, text=True).stdout.strip().split("x"))
    if CAMERA_MODEL == "OPENCV_FISHEYE":
        f = round(W * 0.4); CAM = f"{f},{f},{W / 2},{H / 2},0,0,0,0"
    else:
        f = round(max(W, H) * 1.2); CAM = f"{f},{f},{W / 2},{H / 2},0,0,0,0"
    DB = "proc/colmap/database.db"
    hf = helptext("feature_extractor")
    fe = ["feature_extractor", "--database_path", DB, "--image_path", "proc/images",
          "--ImageReader.single_camera", "1", "--ImageReader.camera_model", CAMERA_MODEL, "--ImageReader.camera_params", CAM]
    fe += flags(hf, [(("SiftExtraction.max_num_features",), "8192"), (("SiftExtraction.peak_threshold",), "0.004")])
    gpu_fe = opt(hf, "FeatureExtraction.use_gpu", "SiftExtraction.use_gpu")
    if cm(*fe, *([f"--{gpu_fe}", "1"] if gpu_fe else []), check=False):
        print("Extraction GPU impossible, passage au CPU.", flush=True)
        if os.path.exists(DB): os.remove(DB)
        cm(*fe, *([f"--{gpu_fe}", "0"] if gpu_fe else []))

    big = NIMG > EXHAUSTIVE_MAX
    if big:  # longue vidéo : chaque image avec ses voisines + détection des retours au même endroit
        hm = helptext("sequential_matcher")
        mt = ["sequential_matcher", "--database_path", DB] + flags(hm, [
            (("SequentialMatching.overlap",), "25"), (("SequentialMatching.quadratic_overlap",), "1")])
        vt = HERE / "tools" / "vocab_tree.bin"
        if vt.exists():
            mt += flags(hm, [(("SequentialMatching.loop_detection",), "1"), (("SequentialMatching.loop_detection_period",), "5"),
                             (("SequentialMatching.vocab_tree_path",), str(vt))])
        print(f"{NIMG} images : appariement séquentiel{' + boucles' if vt.exists() else ''}", flush=True)
    else:
        hm = helptext("exhaustive_matcher")
        mt = ["exhaustive_matcher", "--database_path", DB]
    gpu_m = opt(hm, "FeatureMatching.use_gpu", "SiftMatching.use_gpu")
    mt += flags(hm, [(("FeatureMatching.guided_matching", "SiftMatching.guided_matching"), "1")])
    if cm(*mt, *([f"--{gpu_m}", "1"] if gpu_m else []), check=False):
        print("Appariement GPU impossible, passage au CPU.", flush=True)
        cm(*mt, *([f"--{gpu_m}", "0"] if gpu_m else []))

    def nreg(m):
        b = m / "images.bin"
        return struct.unpack("<Q", b.read_bytes()[:8])[0] if b.exists() else 0

    def best_of(folder):
        res = [(nreg(m), m) for m in sorted(folder.iterdir()) if m.is_dir()]
        for n, m in res: print(f"Modèle {m.name} : {n} images reconstruites", flush=True)
        return max(res, default=(0, None), key=lambda x: x[0])

    hmap = helptext("mapper")
    sp = d / "proc" / "colmap" / "sparse"
    # beaucoup d'images : ajustement global un peu moins fréquent (2 à 3 fois plus rapide, précision quasi identique)
    speed = [(("Mapper.ba_global_images_ratio",), "1.3"), (("Mapper.ba_global_points_ratio",), "1.3")] if big else []
    # COLMAP peut planter au hasard (souvent faute de mémoire) alors que la vidéo est bonne : on relance,
    # avec moins de threads (moins de mémoire), avant d'abandonner
    for k, extra in enumerate(([], [(("Mapper.num_threads",), "4")], [(("Mapper.num_threads",), "2")])):
        rc = cm("mapper", "--database_path", DB, "--image_path", "proc/images", "--output_path", str(sp),
                *flags(hmap, [(("Mapper.ba_global_function_tolerance",), "0.000001"), *speed, *extra]), tail=3, check=False)
        if not rc: break
        print(f"COLMAP s'est arrêté de façon inattendue (code {rc}, mémoire libre : {free_mem():.1f} Go).", flush=True)
        if k == 2:
            raise SystemExit("ERREUR : COLMAP a planté 3 fois de suite, sans doute par manque de mémoire. "
                             "Ferme les autres logiciels, libère de la place sur le disque C: et recommence.")
        print("Nouvel essai automatique…", flush=True)
        shutil.rmtree(sp, ignore_errors=True); sp.mkdir(exist_ok=True); time.sleep(3)
    BN, BEST = best_of(sp)
    if BN * 1.25 < NIMG:  # moins de 80 % : second essai avec une initialisation plus permissive
        print("Reconstruction partielle, second essai plus permissif…", flush=True)
        sp2 = d / "proc" / "colmap" / "sparse_retry"; sp2.mkdir(exist_ok=True)
        cm("mapper", "--database_path", DB, "--image_path", "proc/images", "--output_path", str(sp2),
           *flags(hmap, [(("Mapper.ba_global_function_tolerance",), "0.000001"), *speed, (("Mapper.init_min_tri_angle",), "4"),
                         (("Mapper.abs_pose_min_num_inliers",), "15"), (("Mapper.abs_pose_min_inlier_ratio",), "0.15"),
                         (("Mapper.filter_max_reproj_error",), "6")]), tail=3, check=False)
        n2, m2 = best_of(sp2)
        if n2 > BN: BN, BEST = n2, m2
    if not BEST or BN * 2 < NIMG:
        raise SystemExit(f"ERREUR : COLMAP n'a reconstruit que {BN} images sur {NIMG} (vidéo trop rapide, floue ou sans texture). "
                         "Essaie un passage plus lent avec Début/Durée.")
    best = d / "proc" / "colmap" / "best"
    shutil.rmtree(best, ignore_errors=True); shutil.copytree(BEST, best)
    shutil.rmtree(sp, ignore_errors=True); shutil.rmtree(d / "proc" / "colmap" / "sparse_retry", ignore_errors=True)
    sp.mkdir(); shutil.move(str(best), str(sp / "0"))
    r = subprocess.run([*tool("ns-process-data"), "images", "--data", "proc/images", "--output-dir", "proc",
                        "--skip-colmap", "--skip-image-processing"],
                       env=dict(ENV, PATH=env["PATH"], QT_PLUGIN_PATH=env["QT_PLUGIN_PATH"]))  # il vérifie la présence de colmap
    if r.returncode: raise SystemExit("ERREUR : ns-process-data a échoué.")


def half(proc):
    """Crée images_2 (résolution /2) pour la relance après saturation de la VRAM."""
    import cv2
    out = proc / "images_2"; out.mkdir(exist_ok=True)
    for f in (proc / "images").glob("*.jpg"):
        im = cv2.imread(str(f))
        cv2.imwrite(str(out / f.name), cv2.resize(im, (im.shape[1] // 2, im.shape[0] // 2), interpolation=cv2.INTER_AREA),
                    [cv2.IMWRITE_JPEG_QUALITY, 95])




# ---------------------------------------------------------------------------

def run(job):
    d = jd(job["id"]); iters, rate = PRESETS[job["preset"]]
    log = open(d / "log.txt", "a", buffering=1, encoding="utf-8")
    seen = {"bad": False, "oom": False}
    def go(cmd, stage, lo, hi):
        job["stage"] = stage; job["progress"] = max(job["progress"], lo); save(job)
        seen["bad"] = seen["oom"] = False
        p = subprocess.Popen(cmd, cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV,
                             text=True, encoding="utf-8", errors="replace",
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
        PROCS[job["id"]] = p
        for line in p.stdout:
            line = line.rstrip()
            if not line: continue
            if re.search(r"nrecognized", line): seen["bad"] = True
            if re.search(r"out of memory", line, re.I): seen["oom"] = True
            if line.startswith("## "):
                n = int(line[3:]); job["stage"] = n; job["progress"] = max(job["progress"], (0.02, 0.08)[n]); continue
            log.write(line + "\n"); job["tail"].append(line); del job["tail"][:-60]
            m = re.search(r"ERREUR : (.*)", line)
            if m: job["error"] = m.group(1)
            m = re.search(r"\((\d+(?:\.\d+)?)%\)", line)
            if m and stage == 2:
                job["progress"] = lo + (hi - lo) * float(m.group(1)) / 100
                # temps restant estimé par nerfstudio (ex. « 1 h, 2 m, 3 s ») -> secondes, horodaté
                t = re.search(r"\s((?:\d+ d, )?(?:\d+ h, )?(?:\d+ m, )?\d+ s)\s", line)
                if t:
                    sec = sum(int(v) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u] for v, u in re.findall(r"(\d+) ([dhms])", t.group(1)))
                    job["eta"] = [sec, time.time()]
        p.wait()
        if job["status"] == "cancelled": raise RuntimeError("cancel")
        if p.returncode: raise RuntimeError(job["error"] or f"Étape échouée (code {p.returncode}). Voir le journal.")
        job["error"] = ""; job["progress"] = hi
        if stage == 2: job["eta"] = None
    try:
        job["status"] = "running"; job["error"] = ""; job["started"] = time.time(); job["ended"] = None; job["eta"] = None
        go([sys.executable, "-u", str(HERE / "server.py"), "prep", str(d), str(rate), job.get("start", ""), job.get("duration", ""),
            job.get("camera", "fisheye")],
           0, 0.0, 0.25)
        base = [*tool("ns-train"), "@METHOD@", "--data", "proc", "--output-dir", "out",   # relatifs (cwd = projet) : aucun chemin du PC dans config.yml
                "--max-num-iterations", str(iters), "--viewer.quit-on-train-completion", "True",
                # aucune visionneuse réseau (port 7007) : suivi écrit en fichiers seulement, rien d'exposé
                "--vis", "tensorboard", "--viewer.websocket-host", "127.0.0.1"]
        extra = ["--pipeline.model.use-scale-regularization", "True",
                 "--pipeline.model.use-bilateral-grid", "True",
                 "--pipeline.model.rasterize-mode", "antialiased",
                 "--pipeline.datamanager.cache-images", "cpu"]
        # niveaux de détail, du plus fin au plus sobre : on descend d'un cran si la VRAM (6 Go) sature
        big = ["splatfacto-big"]                                   # seuils de densification/élagage plus fins
        fine = ["splatfacto", "--pipeline.model.densify-grad-thresh", "0.0006"]
        levels = {"ultra": [big, fine, ["splatfacto"]], "max": [fine, ["splatfacto"]]}.get(job["preset"], [["splatfacto"]])
        # dataparser : 100 % des images pour l'entraînement (par défaut nerfstudio en garde 10 % pour l'évaluation)
        # load-3D-points : sans lui, départ de points aléatoires dans un cube (la « boule »)
        dp = ["nerfstudio-data", "--eval-mode", "all", "--load-3D-points", "True"]
        small = []
        while True:
            m, *opts = levels[0]
            try:
                go([m if a == "@METHOD@" else a for a in base] + extra + opts + dp + small, 2, 0.25, 0.92); break
            except RuntimeError:
                if job["status"] == "cancelled": raise
                if seen["oom"] and (len(levels) > 1 or not small):
                    if len(levels) > 1: levels = levels[1:]; msg = "Mémoire GPU saturée : relance avec un peu moins de gaussiennes."
                    else:
                        half(d / "proc"); small = ["--downscale-factor", "2"]
                        msg = "Mémoire GPU saturée : relance en résolution /2."
                elif seen["bad"] and (extra or len(levels[0]) > 1):
                    msg = "Option refusée : relance avec les réglages de base."; extra = []; levels = [["splatfacto"]]
                else: raise
                job["error"] = ""; job["tail"].append(msg); log.write(msg + "\n")
        cfg = sorted(d.glob("out/**/config.yml"), key=lambda p: p.stat().st_mtime)[-1]
        go([*tool("ns-export"), "gaussian-splat", "--load-config", str(cfg.relative_to(d)), "--output-dir", "export"], 3, 0.92, 1.0)
        ply = sorted((d / "export").glob("*.ply"))[0]
        shutil.copy(ply, d / "result.ply")
        job["status"] = "done"; job["size"] = (d / "result.ply").stat().st_size
    except Exception as e:
        if job["status"] != "cancelled":
            job["status"] = "error"; job["error"] = job.get("error") or str(e)
    job["ended"] = time.time(); job["eta"] = None
    log.close()
    save(job)

for f in [f for root in dict.fromkeys([str(DATA), *SET.get("known", [])]) for f in Path(root).glob("*/job.json")]:
    try: j = json.loads(f.read_text(encoding="utf-8"))
    except Exception: continue
    j["tail"] = []; j["dir"] = str(f.parent)
    lg = f.parent / "log.txt"
    if lg.exists(): j["tail"] = lg.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]
    if j["status"] in ("running", "queued"): j["status"], j["error"] = "error", "Interrompu (le serveur a redémarré)."
    JOBS[j["id"]] = j

def num(x):
    try:
        v = float(x.replace(",", "."))
        return str(v) if v > 0 else ""
    except Exception:
        return ""

@app.get("/")
def index(): return FileResponse(HERE / "index.html")

@app.get("/icon.png")
def icon(): return FileResponse(HERE / "tools" / "icon.png")

@app.get("/api/jobs")
def jobs(): return sorted(JOBS.values(), key=lambda j: -j["created"])

# un seul entraînement à la fois sur le GPU (6 Go) : les suivants attendent leur tour
GPU = threading.Lock()
def queued(job):
    with GPU:
        if job["status"] != "cancelled": run(job)

@app.post("/api/jobs")
def create(name: str = Form(""), preset: str = Form("equilibre"), start: str = Form(""), duration: str = Form(""), camera: str = Form("fisheye"), file: UploadFile = File(...)):
    if camera not in CAMERAS: camera = "fisheye"
    if preset not in PRESETS: raise HTTPException(400, "preset inconnu")
    i = uuid.uuid4().hex[:8]; d = DATA / i; d.mkdir(parents=True)
    ext = Path(file.filename or "v.mp4").suffix or ".mp4"
    with open(d / f"video{ext}", "wb") as out: shutil.copyfileobj(file.file, out)
    job = dict(id=i, name=name.strip() or Path(file.filename or "Sans titre").stem, preset=preset, camera=camera,
               start=num(start), duration=num(duration), status="queued", stage=0, progress=0.0, created=time.time(), error="", size=0, tail=[],
               dir=str(d))
    JOBS[i] = job; save(job)
    threading.Thread(target=queued, args=(job,), daemon=True).start()
    return job

@app.get("/api/settings")
def settings(): return {"data": str(DATA)}

@app.post("/api/settings/folder")
def choose_folder():
    """Ouvre le sélecteur de dossiers Windows et en fait le dossier de sortie des nouveaux projets."""
    global DATA
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk(); root.withdraw(); root.attributes("-topmost", True)
    p = filedialog.askdirectory(parent=root, initialdir=str(DATA), title="Dossier de sortie de Splat Studio")
    root.destroy()
    if p:
        SET["known"] = [*SET.get("known", []), str(DATA)]
        DATA = Path(p); DATA.mkdir(parents=True, exist_ok=True)
        SET["data"] = str(DATA); SET["known"] = list(dict.fromkeys([*SET.get("known", []), str(DATA)]))
        CONF.write_text(json.dumps(SET, indent=1), encoding="utf-8")
    return {"data": str(DATA)}

@app.post("/api/jobs/{i}/cancel")
def cancel(i: str):
    j = known(i)
    if j["status"] in ("running", "queued"): j["status"] = "cancelled"
    kill_tree(PROCS.get(i))
    save(j); return j

@app.post("/api/jobs/{i}/folder")
def folder(i: str):
    known(i); os.startfile(str(jd(i))); return {}

@app.delete("/api/jobs/{i}")
def delete(i: str):
    known(i); d = jd(i)
    if not (d / "job.json").is_file() or d.resolve() == DATA.resolve():   # ne supprime qu'un dossier de projet
        raise HTTPException(400)
    cancel(i); JOBS.pop(i, None)
    for _ in range(10):  # Windows : attendre que les fichiers soient libérés
        shutil.rmtree(d, ignore_errors=True)
        if not d.exists(): break
        time.sleep(0.5)
    return {}

# (seuil d'isolement en écarts-types, taille max x p99, opacité min)
LEVELS = {"leger": (4.0, 3.0, 0.05), "normal": (3.0, 3.0, 0.10), "fort": (2.0, 2.0, 0.15)}

def clean_ply(src, dst, lvl):
    import numpy as np
    k_iso, size_k, alpha_min = lvl
    with open(src, "rb") as f:
        head = b""
        while True:
            l = f.readline()
            if not l: raise HTTPException(500, "PLY illisible")
            head += l
            if l.strip() == b"end_header": break
        lines = head.decode("ascii", "replace").splitlines()
        if not any("binary_little_endian" in l for l in lines): raise HTTPException(500, "PLY non binaire")
        n = int(next(l for l in lines if l.startswith("element vertex")).split()[2])
        tm = {"float": "<f4", "float32": "<f4", "double": "<f8", "uchar": "u1", "uint8": "u1", "char": "i1",
              "int": "<i4", "uint": "<u4", "short": "<i2", "ushort": "<u2"}
        dt = np.dtype([(l.split()[2], tm[l.split()[1]]) for l in lines if l.startswith("property")])
        a = np.fromfile(f, dtype=dt, count=n)
    if any(k not in a.dtype.names for k in ("x", "y", "z", "opacity", "scale_0", "scale_1", "scale_2")):
        raise HTTPException(500, "Format PLY inattendu")
    x = np.stack([a["x"], a["y"], a["z"]], 1).astype(np.float64)
    ok = np.isfinite(x).all(1)
    alpha = 1 / (1 + np.exp(-np.clip(a["opacity"].astype(np.float64), -30, 30)))
    ok &= alpha >= alpha_min
    sm = np.exp(np.clip(np.stack([a["scale_0"], a["scale_1"], a["scale_2"]], 1).astype(np.float64), -30, 10)).max(1)
    ok &= sm <= size_k * np.percentile(sm[ok], 99)
    # isolement : distance moyenne aux 8 voisins, comparée à celle de toute la scène (échelle log, robuste)
    from scipy.spatial import cKDTree
    idx = np.flatnonzero(ok)
    d, _ = cKDTree(x[idx]).query(x[idx], k=9, workers=-1)
    lm = np.log(d[:, 1:].mean(1) + 1e-9)
    med = np.median(lm); mad = 1.4826 * np.median(np.abs(lm - med)) + 1e-6
    ok[idx[lm > med + k_iso * mad]] = False
    new = head.decode("ascii").replace(f"element vertex {n}", f"element vertex {int(ok.sum())}", 1)
    with open(dst, "wb") as g:
        g.write(new.encode("ascii")); a[ok].tofile(g)
    return n, int(ok.sum())

@app.get("/api/jobs/{i}/ply")
def ply(i: str, clean: str = ""):
    known(i); f = jd(i) / "result.ply"
    if not f.exists(): raise HTTPException(404)
    name = JOBS[i]["name"]
    if clean in LEVELS:
        out = jd(i) / f"result_{clean}.ply"
        if not out.exists() or out.stat().st_mtime < f.stat().st_mtime:
            n0, n1 = clean_ply(f, out, LEVELS[clean])
            with open(jd(i) / "log.txt", "a", encoding="utf-8") as lg: lg.write(f"Nettoyage {clean} : {n0 - n1} points supprimés sur {n0}\n")
        return FileResponse(out, filename=f"{name}_{clean}.ply")
    return FileResponse(f, filename=f"{name}_brut.ply")


def open_window(url):
    for _ in range(60):
        try:
            socket.create_connection(("127.0.0.1", 7860), 0.5).close(); break
        except OSError:
            time.sleep(0.5)
    try:
        subprocess.Popen(["cmd", "/c", "start", "", "msedge", f"--app={url}"], creationflags=subprocess.CREATE_NO_WINDOW)
    except Exception:
        import webbrowser; webbrowser.open(url)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "prep":
        sys.stdout.reconfigure(encoding="utf-8")
        try:
            prep(*sys.argv[2:7])
        except SystemExit as e:
            if isinstance(e.code, str): print(e.code, flush=True); sys.exit(3)
            raise
        sys.exit(0)
    url = "http://127.0.0.1:7860"
    try:
        socket.create_connection(("127.0.0.1", 7860), 0.5).close()
        print("Splat Studio tourne déjà."); open_window(url); sys.exit(0)  # déjà lancé : on ouvre juste la fenêtre
    except OSError:
        pass
    if os.environ.get("SPLAT_OPEN") == "1": threading.Thread(target=open_window, args=(url,), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=7860, log_level="warning")
