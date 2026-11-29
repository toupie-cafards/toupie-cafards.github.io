# Les deux cinématiques (arrivée au bureau, entrée dans le nid), faites dans Blender puis exportées en glTF
# (modeles/cinematiques.glb). Lancer : blender -b -P tools/blender/cinematiques.py   (depuis le dossier du jeu)
#
# Chaque cinématique est une animation de quelques « empties » : leurs positions sont les trajectoires de la tête
# (caméra), du regard, des poignets ; d'autres portent des valeurs entre 0 et 1 rangées dans x, y, z (ouverture du tiroir,
# pose des doigts, passage à la vue du jeu…). Le jeu lit ces courbes à chaque image (THREE.AnimationMixer) et garde
# pour lui ce qui dépend de l'écran (cadrage final, contact des mains avec le bureau, toupie qui suit la main).
# Les courbes de Bézier donnent des mouvements continus : plus d'arrêts nets entre deux étapes, des mouvements qui se
# chevauchent, de petits dépassements avant de se poser.
#
# Repère : celui du jeu (y vers le haut, le joueur regarde vers -z), exporté sans conversion. Temps en secondes.
import bpy, os, math

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(os.path.dirname(HERE))
FPS = 60

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS

def fcurves(act):
    """Les courbes d'une action (Blender 4.4+ : rangées par calques et canaux)."""
    if hasattr(act, 'layers') and len(act.layers):
        return [fc for L in act.layers for st in L.strips for cb in st.channelbags for fc in cb.fcurves]
    return list(getattr(act, 'fcurves', []))

def track(clip, name, keys):
    """keys : [(temps en s, (x, y, z))]. Crée l'empty (si besoin) et son animation dans la piste NLA « clip »."""
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, None)
        scn.collection.objects.link(o)
    o.animation_data_create()
    act = bpy.data.actions.new(f'{clip}__{name}')
    o.animation_data.action = act
    keys = sorted(keys, key=lambda k: k[0])
    # une clé à 0 s : sans elle, l'export ferait commencer l'animation à la première clé (tout serait décalé dans le temps)
    if keys[0][0] > 0: keys.insert(0, (0.0, keys[0][1]))
    for t, v in keys:
        o.location = v
        o.keyframe_insert('location', frame=round(t * FPS))
    o.animation_data.action = None
    tr = o.animation_data.nla_tracks.new(); tr.name = clip
    st = tr.strips.new(clip, 0, act)
    return o

def steps(t0, t1, n, base_y, amp0, amp1, sway=0.0):
    """Les pas : la tête descend à chaque appui et remonte entre deux (de moins en moins quand on ralentit)."""
    out = []
    for i in range(n * 2 + 1):
        u = i / (n * 2)
        t = t0 + (t1 - t0) * (1 - (1 - u) ** 1.6)   # les pas s'espacent : on ralentit en arrivant
        amp = amp0 + (amp1 - amp0) * u
        out.append((t, (base_y(t), -amp if i % 2 == 0 else amp * 0.6, (sway if (i // 2) % 2 == 0 else -sway) * (amp / amp0 if amp0 else 1))))
    return out

# ======================================================================================
#  1) ARRIVÉE AU BUREAU (9,4 s)
#  0-3 s on marche jusqu'au bureau · 3-4,1 s on s'assoit, les mains entrent et se posent · 4,5-5,6 s on se penche,
#  on ouvre le tiroir, la main droite y prend la toupie · 5,6-7,4 s on la regarde au creux de la main ·
#  7,4-9,4 s on la pose sur le lanceur, les mains se retirent, la vue rejoint celle du jeu
# ======================================================================================
LY = 0.47          # le lanceur (LAUNCH.y dans le jeu)
C = 'intro'
# La tête : la marche (position), puis on s'assoit (on descend, petit tassement), on se penche vers le tiroir, on se redresse
track(C, 'I_cam', [
    (0.0, (0.28, 0.86, 2.45)), (0.9, (0.21, 0.855, 2.02)), (1.9, (0.1, 0.85, 1.5)), (3.0, (0.03, 0.84, 1.2)),
    (3.35, (0.02, 0.8, 1.13)), (3.8, (0.0, 0.425, 1.0)), (3.95, (0.0, 0.415, 0.995)), (4.2, (0.0, 0.43, 1.0)),
    (4.75, (0.02, 0.46, 0.94)), (5.55, (0.03, 0.465, 0.93)), (6.4, (0.01, 0.44, 0.99)), (7.4, (0.0, 0.43, 1.0)),
])
# Le balancement des pas, ajouté à la tête (y = haut/bas, z = roulis de la tête)
track(C, 'I_bob', steps(0.15, 3.0, 5, lambda t: 0.0, 0.011, 0.003, 0.012) + [(3.3, (0, 0, 0)), (9.4, (0, 0, 0))])
# Le regard : devant soi, puis le bureau, l'intérieur du tiroir, la toupie dans la main, le lanceur
track(C, 'I_look', [
    (0.0, (0.0, 0.1, -0.2)), (1.4, (0.0, 0.08, -0.15)), (3.0, (0.0, -0.02, 0.05)), (3.9, (0.0, -0.05, 0.14)),
    (4.45, (0.02, -0.07, 0.45)), (5.0, (0.05, -0.12, 0.68)), (5.6, (0.06, -0.1, 0.7)),
    (6.6, (0.04, 0.17, 0.76)), (7.2, (0.03, 0.18, 0.76)), (7.9, (0.02, 0.02, 0.6)), (9.4, (0.0, -0.05, 0.3)),
])
# Poignet droit : entre par le bas, se pose, recule au-dessus du tiroir, plonge, prend, remonte (petit dépassement),
# présente la toupie (paume vers le haut), l'emmène au lanceur, la pose, puis se retire vers soi
track(C, 'I_wristR', [
    (3.3, (0.21, -0.1, 1.02)), (3.75, (0.18, -0.02, 0.78)), (4.1, (0.17, 0.0, 0.62)), (4.4, (0.165, 0.0, 0.625)),
    (4.65, (0.12, 0.06, 0.76)), (4.95, (0.08, 0.03, 0.83)), (5.2, (0.07, -0.055, 0.815)), (5.4, (0.07, -0.06, 0.815)),
    (5.7, (0.07, 0.06, 0.84)), (5.95, (0.065, 0.11, 0.85)), (6.55, (0.05, 0.215, 0.86)), (6.75, (0.05, 0.2, 0.86)),
    (7.05, (0.053, 0.206, 0.857)), (7.35, (0.05, 0.198, 0.86)),
    (7.7, (0.05, 0.15, 0.76)), (7.95, (0.05, 0.1, LY + 0.2)), (8.15, (0.02, 0.06, LY + 0.14)), (8.25, (0.02, 0.05, LY + 0.14)),
    (8.55, (0.12, 0.1, LY + 0.2)), (9.0, (0.32, 0.08, LY + 0.35)), (9.4, (0.46, 0.02, LY + 0.45)),
])
# Poignet gauche : entre, se pose et reste (un léger glissement), puis se retire vers soi sans traverser le bureau
track(C, 'I_wristL', [
    (3.25, (-0.21, -0.1, 1.02)), (3.7, (-0.18, -0.02, 0.78)), (4.05, (-0.17, 0.0, 0.62)), (5.5, (-0.175, 0.0, 0.625)),
    (7.6, (-0.17, 0.0, 0.62)), (8.3, (-0.17, 0.0, 0.625)), (8.7, (-0.23, 0.06, 0.71)), (9.1, (-0.36, 0.06, 0.8)),
    (9.4, (-0.48, 0.02, 0.88)),
])
# Valeurs : x = tiroir ouvert, y = mains posées (pose à plat), z = main droite tendue vers le tiroir
track(C, 'I_s1', [
    (3.3, (0, 0, 0)), (4.1, (0, 1, 0)), (4.55, (0, 1, 0)), (4.6, (0, 1, 0)), (5.0, (1, 1, 1)),
    (6.25, (1, 1, 1)), (6.8, (0, 1, 1)), (9.4, (0, 1, 1)),
])
# x = paume vers le haut (on regarde la toupie), y = doigts prêts à saisir, z = doigts serrés sur la toupie
track(C, 'I_s2', [
    (0.0, (0, 0, 0)), (4.6, (0, 0, 0)), (5.05, (0, 1, 0)), (5.2, (0, 1, 0)), (5.55, (0, 1, 1)),
    (5.85, (0, 1, 1)), (6.6, (1, 1, 1)), (7.45, (1, 1, 1)), (7.95, (0, 1, 1)), (9.4, (0, 1, 1)),
])
# x = main en coupe (la toupie posée au creux), y = doigts qui lâchent la toupie sur le lanceur
track(C, 'I_s3', [(0.0, (0, 0, 0)), (6.1, (0, 0, 0)), (6.6, (1, 0, 0)), (7.9, (1, 0, 0)), (8.2, (1, 1, 0)), (9.4, (1, 1, 0))])
# x = passage à la vue du jeu (2 s, à vitesse régulière), y = zoom (en degrés) pendant qu'on regarde dans le tiroir
track(C, 'I_k', [(0.0, (0, 0, 0)), (4.5, (0, 0, 0)), (5.0, (0, -8, 0)), (5.65, (0, -8, 0)), (6.3, (0, 0, 0)),
                 (7.2, (0, 0, 0)), (8.0, (0.25, 0, 0)), (8.8, (0.72, 0, 0)), (9.4, (1, 0, 0))])

# ======================================================================================
#  2) ENTRÉE DANS LE NID (9,3 s)
#  0-3,4 s on avance en levant peu à peu les yeux vers elle · 4,3 s elle hurle, on recule d'un pas ·
#  6-7,1 s on baisse les yeux, la main monte dans le champ · 7,1-7,6 s elle serre la toupie · 8,2 s on se redresse
# ======================================================================================
N = 'nid'
walk = steps(0.0, 3.4, 8, lambda t: 0.0, 0.009, 0.002, 0.014)
# La tête : position (x = petit balancement, y = hauteur des yeux, z = distance)
track(N, 'N_cam', [
    (0.0, (0.0, 0.135, 1.75)), (1.2, (0.006, 0.135, 1.2)), (2.4, (-0.004, 0.135, 0.82)), (3.4, (0.0, 0.135, 0.6)),
    (4.3, (0.0, 0.135, 0.6)), (4.45, (0.0, 0.132, 0.655)), (5.2, (0.0, 0.134, 0.645)), (6.5, (0.004, 0.135, 0.62)),
    (9.3, (0.0, 0.135, 0.62)),
])
track(N, 'N_bob', walk + [(3.6, (0, 0, 0)), (9.3, (0, 0, 0))])
# Le regard : x = inclinaison (lever/baisser les yeux), y = tourner la tête, z = secousse du cri
track(N, 'N_rot', [
    (0.0, (0.02, 0.05, 0)), (1.2, (0.13, -0.04, 0)), (2.4, (0.23, 0.03, 0)), (3.4, (0.3, 0.0, 0)),
    (4.05, (0.33, 0.0, 0)), (4.3, (0.34, 0.0, 0)), (4.4, (0.41, 0.02, 1)), (4.7, (0.35, -0.01, 0.6)),
    (5.9, (0.34, 0.0, 0)), (6.3, (0.3, 0.0, 0)), (7.1, (-0.7, 0.0, 0)), (7.25, (-0.73, 0.0, 0)),
    (8.15, (-0.7, 0.0, 0)), (8.9, (-0.44, 0.0, 0)), (9.3, (-0.42, 0.0, 0)),
])
# x = la main monte dans le champ, y = elle serre la toupie
track(N, 'N_hand', [
    (0.0, (0, 0, 0)), (5.9, (0, 0, 0)), (6.9, (1.03, 0, 0)), (7.15, (1, 0, 0)), (7.2, (1, 0, 0)), (7.6, (1, 1, 0)),
    (9.3, (1, 1, 0)),
])

# Le balancement des pas : rebonds marqués (pas arrondis au point bas)
for o in bpy.data.objects:
    if o.name in ('I_bob', 'N_bob'):
        for tr in o.animation_data.nla_tracks:
            for st in tr.strips:
                for fc in fcurves(st.action):
                    for kp in fc.keyframe_points: kp.interpolation = 'SINE'

out = os.path.join(GAME, 'modeles', 'cinematiques.glb')
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_yup=False, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1,
                          export_optimize_animation_size=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'cinematiques.blend'))
print('exporté :', out, os.path.getsize(out), 'octets')
