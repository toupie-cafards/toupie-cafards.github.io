# Animations de la Reine du nid, faites dans Blender puis exportées en glTF (modeles/reine-anims.glb).
# Lancer : blender -b -P tools/blender/reine.py   (depuis le dossier du jeu)
#
# Le modèle de la Reine est construit par le jeu (makeQueenMesh) : ici on recrée seulement ses articulations
# (des « empties » aux mêmes noms, à la même pose de repos, relevée dans le jeu par repos-reine.mjs), on les anime
# avec des courbes de Bézier (accélérations et ralentis naturels), puis on exporte les animations seules.
# Dans le jeu, un THREE.AnimationMixer les joue sur le vrai modèle en retrouvant chaque partie par son nom.
#
# Repère : on travaille directement dans celui du jeu (y vers le haut, la Reine regarde vers +z), exporté sans conversion.
# Rotations : un Euler « XYZ » de Three.js = l'ordre « ZYX » de Blender.
import bpy, json, math, os
from mathutils import Euler, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(os.path.dirname(HERE))
REST = json.load(open(os.path.join(HERE, 'repos-reine.json')))
FPS = 30

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS

# --- Les articulations, à leur pose de repos ---
OBJ = {}
for name, r in REST.items():
    o = bpy.data.objects.new(name, None)
    scn.collection.objects.link(o)
    o.rotation_mode = 'QUATERNION'
    OBJ[name] = o
for name, r in REST.items():
    if r['parent'] in OBJ: OBJ[name].parent = OBJ[r['parent']]

def q3(e):
    """Euler Three.js (ordre XYZ) → quaternion Blender."""
    return Euler(e, 'ZYX').to_quaternion()

# --- La pose de base (celle d'attente) : la tête levée vers nous, les bras un peu écartés ---
S = {'L': -1, 'R': 1}
BASE = {}
for name, r in REST.items():
    BASE[name] = {'p': Vector(r['p']), 'q': q3(r['r']), 's': Vector(r['s'])}
BASE['Q_head']['q'] = q3((-0.3, 0, 0))
for side, s in S.items(): BASE['Q_arm' + side]['q'] = q3((0, 0, s * 0.1))

# Directions des pattes d'araignée (comme dans le jeu) : pour les lever, on tourne autour de l'axe horizontal perpendiculaire
LEG_ANG = [0.8, 0.28, -0.25, -0.75]
def leg_q(side, i, lift=0.0, yaw=0.0):
    s = S[side]; a = LEG_ANG[i]
    d = Vector((s * math.cos(a), 0, math.sin(a)))
    axis = d.cross(Vector((0, 1, 0))).normalized()
    return Quaternion(axis, lift) @ Quaternion((0, 1, 0), yaw)

# Une clé : position (décalage par rapport à la base), rotation (Euler Three.js absolu, ou quaternion), échelle (facteur)
def K(dp=None, e=None, q=None, ks=None):
    return {'dp': dp, 'e': e, 'q': q, 'ks': ks}

def lean(x, **kw): return K(e=(x, 0, 0), **kw)
def head(x, y=0.0, z=0.0): return K(e=(x, y, z))
def arm(side, x, z=None, y=0.0): s = S[side]; return K(e=(x, s * y, s * (0.1 if z is None else z)))
# Poses des bras de mante (x, y, z), trouvées par calcul (le bras gauche est le miroir du droit) :
A_REST, A_CROUCH = (-0.12, 0, 0.1), (0.35, 0, 0.05)
A_THREAT = (0.8, 0.6, 0.5)      # bras écartés, avant-bras levés vers nous, griffes en avant
A_THREAT_HI = (0.95, 0.7, 0.6)  # la même, encore plus haut (élan avant de frapper)
A_SLAM = (0.95, 0.95, 1.6)      # abattus vers le sol, devant elle
A_HIT, A_HANG = (0.35, 0.25, 0.3), (0.7, 0, 0.25)
def armp(side, p, dx=0.0, dy=0.0): return arm(side, p[0] + dx, p[2], p[1] + dy)
def wing(side, spread=0.75, x=-0.5, droop=0.55): s = S[side]; return K(e=(x, s * spread, -s * droop))
def ant(side, z=0.0, x=0.0): s = S[side]; return K(e=(x, 0, s * z))

CLIPS = {}   # clip -> { objet: [(image, clé)] }
LOOP = set()
def clip(name, loop=False):
    CLIPS[name] = {}
    if loop: LOOP.add(name)
    return CLIPS[name]
def add(c, obj, frame, key):
    c.setdefault(obj, []).append((frame, key))

# ============ ATTENTE (4 s, en boucle) ============
c = clip('idle', loop=True)
# respiration : deux souffles en 4 s ; le corps monte un peu, le thorax gonfle, le haut du corps se redresse
for f, k in [(0, -1), (30, 1), (60, -1), (90, 1), (120, -1)]:
    add(c, 'Q_body', f, K(dp=(0, 0.004 * k, 0)))
    add(c, 'Q_torso', f, K(ks=(1 + 0.02 * k, 1 + 0.03 * k, 1 + 0.015 * k)))
    add(c, 'Q_lean', f + (4 if f < 120 else 0), lean(-0.32 - 0.03 * k))
# l'abdomen poilu se balance lentement (en retard sur le corps)
for f, y, x in [(0, 0.07, 0.02), (60, -0.07, -0.03), (120, 0.07, 0.02)]:
    add(c, 'Q_abd', f, K(e=(x, y, 0)))
# la tête regarde autour d'elle, avec de petits temps d'arrêt
for f, e in [(0, (-0.3, 0, 0)), (22, (-0.25, 0.2, 0.06)), (40, (-0.27, 0.17, 0.04)), (62, (-0.34, -0.04, 0)),
             (80, (-0.28, -0.2, -0.07)), (98, (-0.26, -0.15, -0.04)), (120, (-0.3, 0, 0))]:
    add(c, 'Q_head', f, head(*e))
# antennes : elles suivent la tête avec du retard et ondulent chacune à son rythme
for side, ph in (('L', 0), ('R', 15)):
    for f in range(0, 121, 30):
        k = 1 if ((f + ph) // 30) % 2 == 0 else -1
        add(c, 'Q_ant' + side, f, ant(side, 0.06 + 0.09 * k, 0.08 * k))
# ailes : presque immobiles, puis un bref frémissement
for side, s in S.items():
    for f, sp in [(0, 0.75), (60, 0.82), (78, 0.75), (80, 0.95), (82, 0.72), (84, 0.95), (86, 0.72), (88, 0.92), (91, 0.75), (120, 0.75)]:
        add(c, 'Q_wing' + side, f, wing(side, sp))
# bras de mante : un balancement lent, décalé d'un bras à l'autre
for side, ph in (('L', 0), ('R', 30)):
    for f in range(0, 121, 30):
        k = 1 if ((f + ph) // 30) % 2 == 0 else -1
        add(c, 'Q_arm' + side, f, arm(side, -0.12 - 0.13 * k, 0.1 + 0.03 * k))
# pattes d'araignée : elles piétinent, une à la fois (une demi-seconde chacune)
order = [('L', 0), ('R', 2), ('L', 1), ('R', 3), ('L', 2), ('R', 0), ('L', 3), ('R', 1)]
for side in S:
    for i in range(4): add(c, f'Q_leg{side}{i}', 0, K(q=leg_q(side, i))); add(c, f'Q_leg{side}{i}', 120, K(q=leg_q(side, i)))
for n, (side, i) in enumerate(order):
    f0 = n * 15
    add(c, f'Q_leg{side}{i}', f0 + 1, K(q=leg_q(side, i)))
    add(c, f'Q_leg{side}{i}', f0 + 6, K(q=leg_q(side, i, 0.22, 0.06)))
    add(c, f'Q_leg{side}{i}', f0 + 12, K(q=leg_q(side, i)))
# la couronne suit la tête avec un léger retard
for f, z in [(0, 0.18), (28, 0.21), (70, 0.15), (104, 0.2), (120, 0.18)]:
    add(c, 'Q_crown', f, K(e=(-0.25, 0, z)))

# ============ ATTAQUE : elle se ramasse, puis se cabre, bras levés (0,5 s) ============
c = clip('attack_in')
for f, ld, by, ap, hx, ws in [(0, -0.32, 0, A_REST, -0.3, 0.75), (5, -0.18, -0.016, A_CROUCH, -0.12, 0.7),
                              (12, -0.55, 0.022, A_THREAT_HI, -0.55, 1.2), (15, -0.5, 0.016, A_THREAT, -0.5, 1.12)]:
    add(c, 'Q_lean', f, lean(ld)); add(c, 'Q_body', f, K(dp=(0, by, 0))); add(c, 'Q_head', f, head(hx))
    for side in S:
        add(c, 'Q_arm' + side, f, armp(side, ap)); add(c, 'Q_wing' + side, f, wing(side, ws))
        add(c, 'Q_ant' + side, f, ant(side, 0.1, -0.35 * (f >= 12)))
add(c, 'Q_abd', 0, K(e=(0.02, 0, 0))); add(c, 'Q_abd', 6, K(e=(-0.1, 0, 0))); add(c, 'Q_abd', 15, K(e=(0.12, 0, 0)))

# ============ ATTAQUE (suite) : menaçante, les bras qui claquent, les ailes qui vibrent (1 s, en boucle) ============
c = clip('attack_hold', loop=True)
for f in range(0, 31, 5):
    k = 1 if (f // 5) % 2 == 0 else -1
    for side, s in S.items():
        add(c, 'Q_wing' + side, f, wing(side, 1.12 + 0.12 * k))
for f in (0, 15, 30):
    k = 1 if f != 15 else -1
    add(c, 'Q_lean', f, lean(-0.5 - 0.03 * k)); add(c, 'Q_body', f, K(dp=(0, 0.016 + 0.004 * k, 0)))
    add(c, 'Q_head', f, head(-0.52, 0.1 * k, 0.04 * k))
    add(c, 'Q_armL', f, armp('L', A_THREAT, 0.12 * k, 0.08 * k)); add(c, 'Q_armR', f, armp('R', A_THREAT, -0.12 * k, -0.08 * k))
    for side in S: add(c, 'Q_ant' + side, f, ant(side, 0.1 + 0.05 * k, -0.35))
    add(c, 'Q_abd', f, K(e=(0.12, 0.05 * k, 0)))

# ============ FRAPPE : la fin de l'attaque, elle abat ses bras puis revient (0,6 s) ============
c = clip('strike')
for f, ld, by, ap, hx, ws in [(0, -0.5, 0.016, A_THREAT, -0.5, 1.12), (3, -0.62, 0.024, A_THREAT_HI, -0.6, 1.25),
                              (7, -0.02, -0.024, A_SLAM, -0.05, 0.9), (9, -0.08, -0.018, A_SLAM, -0.1, 0.85),
                              (18, -0.32, 0, A_REST, -0.3, 0.75)]:
    add(c, 'Q_lean', f, lean(ld)); add(c, 'Q_body', f, K(dp=(0, by, 0))); add(c, 'Q_head', f, head(hx))
    for side in S:
        add(c, 'Q_arm' + side, f, armp(side, ap)); add(c, 'Q_wing' + side, f, wing(side, ws))
for f, x in [(0, 0.12), (7, -0.12), (18, 0.02)]: add(c, 'Q_abd', f, K(e=(x, 0, 0)))

# ============ TOUCHÉE : elle recule sous le coup, puis revient (0,45 s) ============
c = clip('hit')
for f, ld, by, hx, hz, ap in [(0, -0.32, 0, -0.3, 0, A_REST), (2, -0.56, 0.01, -0.56, 0.14, A_HIT),
                              (6, -0.24, -0.004, -0.18, -0.05, (-0.05, 0, 0.15)), (14, -0.32, 0, -0.3, 0, A_REST)]:
    add(c, 'Q_lean', f, lean(ld)); add(c, 'Q_body', f, K(dp=(0, by, 0))); add(c, 'Q_head', f, head(hx, 0, hz))
    for side in S: add(c, 'Q_arm' + side, f, armp(side, ap))
for f, x in [(0, 0.02), (3, 0.16), (8, -0.04), (14, 0.02)]: add(c, 'Q_abd', f, K(e=(x, 0, 0)))
for f, k in [(0, 1), (2, 1.06), (6, 0.98), (14, 1)]: add(c, 'Q_torso', f, K(ks=(k, 1 / k, k)))

# ============ CRI (cinématique du nid, 1,7 s) : elle baisse la tête, puis se dresse et hurle, tout tremble ============
c = clip('roar')
# (la caméra est en dessous d'elle : pour qu'on voie son visage, elle penche la tête vers nous en hurlant)
keys = [(0, -0.32, 0, -0.3, A_REST, 0.75), (8, -0.2, -0.012, -0.5, A_CROUCH, 0.7), (14, -0.5, 0.03, 0.3, A_THREAT_HI, 1.3)]
for f in range(17, 41, 3):  # le hurlement : la tête et les bras tremblent
    k = 1 if (f // 3) % 2 == 0 else -1
    keys.append((f, -0.48 + 0.02 * k, 0.03, 0.28, (A_THREAT_HI[0] + 0.06 * k, A_THREAT_HI[1], A_THREAT_HI[2] - 0.05 * k), 1.3 + 0.1 * k))
keys += [(51, -0.4, 0.008, 0.05, A_THREAT, 0.9)]
for f, ld, by, hx, ap, ws in keys:
    add(c, 'Q_lean', f, lean(ld)); add(c, 'Q_body', f, K(dp=(0, by, 0)))
    add(c, 'Q_head', f, head(hx, 0, 0.07 * ((f // 3) % 2 * 2 - 1) if 17 <= f <= 40 else 0))
    for side in S:
        add(c, 'Q_arm' + side, f, armp(side, ap)); add(c, 'Q_wing' + side, f, wing(side, ws))
        add(c, 'Q_ant' + side, f, ant(side, 0.08, -0.4 if 14 <= f <= 40 else 0))
for f, x in [(0, 0.02), (8, -0.12), (14, 0.18), (51, 0.05)]: add(c, 'Q_abd', f, K(e=(x, 0, 0)))
for f, k in [(0, 1), (14, 1.08), (40, 1.06), (51, 1)]: add(c, 'Q_torso', f, K(ks=(k, k, k)))

# ============ MORT (1,8 s) : un sursaut, elle chancelle, puis s'effondre, pattes écartées ============
c = clip('death')
for f, ld, by, hx, hz, ap, ws, wd, lift in [
        (0, -0.32, 0, -0.3, 0, A_REST, 0.75, 0.55, 0),
        (3, -0.68, 0.03, -0.8, 0.22, A_THREAT_HI, 1.4, 0.4, 0.35),
        (10, -0.5, 0.02, -0.5, -0.15, A_THREAT, 1.2, 0.45, 0.25),
        (17, -0.58, 0.016, -0.62, 0.12, A_THREAT_HI, 1.25, 0.45, 0.3),
        (27, 0.18, -0.045, 0.28, -0.2, (0.55, 0, 0.3), 0.55, 0.9, -0.15),
        (33, 0.3, -0.08, 0.4, -0.24, A_HANG, 0.5, 1.0, -0.25),
        (36, 0.26, -0.074, 0.36, -0.22, (0.66, 0, 0.27), 0.5, 1.0, -0.23),
        (54, 0.3, -0.08, 0.42, -0.24, A_HANG, 0.48, 1.05, -0.25)]:
    add(c, 'Q_lean', f, lean(ld)); add(c, 'Q_body', f, K(dp=(0, by, 0))); add(c, 'Q_head', f, head(hx, 0, hz))
    for side in S:
        add(c, 'Q_arm' + side, f, armp(side, ap)); add(c, 'Q_wing' + side, f, wing(side, ws, -0.5, wd))
        add(c, 'Q_ant' + side, f, ant(side, 0.1 if f < 27 else -0.05, -0.4 if f < 27 else 0.6))
        for i in range(4): add(c, f'Q_leg{side}{i}', f, K(q=leg_q(side, i, lift, 0)))
for f, x in [(0, 0.02), (3, 0.25), (17, 0.2), (33, -0.2), (54, -0.22)]: add(c, 'Q_abd', f, K(e=(x, 0, 0)))
add(c, 'Q_crown', 0, K(e=(-0.25, 0, 0.18))); add(c, 'Q_crown', 30, K(e=(-0.1, 0, 0.45))); add(c, 'Q_crown', 54, K(e=(-0.05, 0, 0.5)))

# --- Écriture des clés : chaque articulation, dans chaque animation, a ses clés (au pire la pose de base au début et à la fin) ---
def write_clip(cname, spec):
    last = max(f for keys in spec.values() for f, _ in keys)
    for name, o in OBJ.items():
        if name == 'Q_root': continue
        keys = sorted(spec.get(name, []), key=lambda x: x[0])
        if not keys or keys[0][0] > 0: keys.insert(0, (0, K()))
        if keys[-1][0] < last: keys.append((last, keys[-1][1] if cname in LOOP and len(keys) > 1 else K()))
        o.animation_data_create()
        act = bpy.data.actions.new(f'{cname}__{name}')
        o.animation_data.action = act
        b = BASE[name]; prev = None
        for f, k in keys:
            o.location = b['p'] + Vector(k['dp'] or (0, 0, 0))
            q = k['q'] if k['q'] is not None else (q3(k['e']) if k['e'] is not None else b['q'].copy())
            if prev is not None and prev.dot(q) < 0: q = -q   # rester du même côté (pas de tour complet parasite)
            prev = q
            o.rotation_quaternion = q
            ks = k['ks'] or (1, 1, 1)
            o.scale = Vector((b['s'].x * ks[0], b['s'].y * ks[1], b['s'].z * ks[2]))
            for path in ('location', 'rotation_quaternion', 'scale'): o.keyframe_insert(path, frame=f)
        # courbes de Bézier « auto-clamped » (par défaut) : départs et arrêts en douceur, pas de dépassement
        o.animation_data.action = None
        tr = o.animation_data.nla_tracks.new(); tr.name = cname
        st = tr.strips.new(cname, 0, act); st.action_frame_end = last
    return last

lengths = {n: write_clip(n, spec) for n, spec in CLIPS.items()}
print('animations :', lengths)

out = os.path.join(GAME, 'modeles', 'reine-anims.glb')
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_yup=False, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1,
                          export_anim_single_armature=False, export_optimize_animation_size=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'reine.blend'))
print('exporté :', out, os.path.getsize(out), 'octets')
