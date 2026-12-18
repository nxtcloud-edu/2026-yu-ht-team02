#!/usr/bin/env python3
"""제품 이미지 200장을 참고해 웹(three.js)용 로우폴리 .glb를 만들고 스토리지 서버에 올린다.

방식 (사진을 그대로 텍스처로 감싸지 않는다):
- DB(app.products)에서 제품 목록을 읽고, photo 주소의 이미지를 내려받아 캐시한다.
- 이미지에서 배경을 걷어내고(dominant 색 추출) 본체/캡/노즐 색을 뽑는다.
- 카테고리 기본값 + 사진 실루엣으로 정한 종류별 아키타입(튜브/병/펌프/드롭퍼/단지/파우치/선스틱 등)을
  12~16각형 단면의 로우폴리 메쉬로 만든다(면당 평면 셰이딩). 높이는 1.0으로 정규화한다.
- 종류 판정은 아래 OVERRIDES 집합이 기본값을 덮는다. 사진을 보고 종류가 틀린 제품은 여기 고친 뒤 다시 돌린다.

실행 (프로젝트 루트에서, 가상환경 필요):
    python3 -m venv /tmp/skinary-venv
    /tmp/skinary-venv/bin/pip install -r requirements.txt Pillow numpy scipy trimesh
    /tmp/skinary-venv/bin/python tools/generate_models.py            # models/{id}.glb + manifest.json 생성
    /tmp/skinary-venv/bin/python tools/generate_models.py --upload   # 생성 후 rsync로 스토리지 서버 적재

산출물: models/{id}.glb (id는 DB app.products.id, 이미지 파일명과 같은 규칙), models/manifest.json
업로드는 .env의 SKINARY_STORAGE_* (STORAGE.md 참고)로 ssh/rsync 한다.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import db  # noqa: E402

# ---- 종류 판정 -------------------------------------------------------------
# 기본값: cleanser/moisturizer/sunscreen/treatment=튜브, toner=병, serum=드롭퍼.
# 아래 집합은 사진을 보고 종류를 고른 예외들이다 (겹치면 안 됨).
PUMP = {34, 42, 44, 45, 46, 47, 48, 49, 50, 51, 56, 57, 125, 160, 161}
AIRLESS = {101, 105, 107, 119}
SPRAY = {95, 112, 118, 194, 195, 213, 224}
BOTTLE = {52, 53, 54, 55, 61, 62, 108, 127, 153, 154, 155, 158, 162, 168, 180, 225}
JAR = {59, 60, 132, 134, 136, 139, 215, 216, 217, 218, 219, 220, 221}
POUCH = {196, 197, 198, 199, 200, 201, 202, 203, 204, 205, 222, 223, 226, 227, 228, 229}
SUNSTICK = {189, 190, 191, 192, 193}
APPLICATOR = {137, 140, 150}
TUBE_EXTRA = {100}
FLAT = {74: 0.75, 78: 0.55, 180: 0.72, 225: 0.55}  # 납작한 병 (깊이 축 비율)
# 추출이 틀린 색만 직접 지정한다. 202: 노란 패킷인데 중앙 흰 사진이 더 넓어 흰색으로 뽑힌다.
COLOR_OVERRIDES = {202: {"body": (235, 200, 8)}}


def archetype(product):
    pid = product["id"]
    for group, name in ((PUMP, "pump"), (AIRLESS, "airless"), (SPRAY, "spray"), (BOTTLE, "bottle"),
                        (JAR, "jar"), (POUCH, "pouch"), (SUNSTICK, "sunstick"),
                        (APPLICATOR, "applicator"), (TUBE_EXTRA, "tube")):
        if pid in group:
            return name
    return {"cleanser": "tube", "toner": "bottle", "serum": "dropper",
            "moisturizer": "tube", "sunscreen": "tube", "treatment": "tube"}[product["category"]]


# ---- 이미지 분석: 배경 제거 + 색 추출 --------------------------------------

def product_mask(im):
    """흰 배경에서 제품을 분리한 마스크와 경계 상자. 흰 제품은 외곽선만 잡아 속을 채운다.
    임계값을 낮출수록 닫힘(closing)을 세게 해 외곽선 틈을 메우고, 상자 면적이 큰 쪽을 고른다."""
    bg = np.median(np.concatenate(
        [im[0].reshape(-1, 3), im[-1].reshape(-1, 3), im[:, 0].reshape(-1, 3), im[:, -1].reshape(-1, 3)]), axis=0)
    dist = np.abs(im.astype(int) - bg).max(axis=2)
    image_area = im.shape[0] * im.shape[1]
    best = None
    for threshold, close in ((26, 5), (14, 9), (9, 15)):
        mask = ndimage.binary_closing(dist > threshold, structure=np.ones((close, close)))
        labeled, count = ndimage.label(mask)
        if count == 0:
            continue
        # 픽셀 수가 아니라 경계 상자 면적이 가장 큰 조각 = 제품 전체인 경우가 많다.
        chosen, chosen_area = None, 0
        for sl in ndimage.find_objects(labeled):
            area = (sl[0].stop - sl[0].start) * (sl[1].stop - sl[1].start)
            if area > chosen_area:
                chosen, chosen_area = sl, area
        # 선택한 상자 중 가장 픽셀이 많은 라벨을 찾는다
        ids, counts = np.unique(labeled[chosen], return_counts=True)
        label_id = ids[np.argmax(counts)]
        filled = ndimage.binary_fill_holes(labeled == label_id)
        ys, xs = np.where(filled)
        if len(ys) == 0:
            continue
        box = (ys.min(), ys.max(), xs.min(), xs.max())
        height, width = box[1] - box[0] + 1, box[3] - box[2] + 1
        fill = filled.sum() / (height * width)
        score = (height * width / image_area) * (fill ** 0.5)
        if best is None or score > best[0]:
            best = (score, filled, box)
        if fill > 0.55 and height * width / image_area > 0.12:
            break
    return best[1], best[2]


def dominant(pixels, prefer_colorful=False):
    """픽셀들에서 가장 흔한 색(32단위 양자화의 중간값)과 두 번째로 또렷한 색을 돌려준다.
    prefer_colorful이면 넓은 흰 어깨보다 면적은 작아도 또렷한 캡 색을 우선한다."""
    if len(pixels) == 0:
        return (238, 238, 232), None
    # 48단위 양자화: 흰색은 명암 때문에 여러 색으로 퍼지므로 거칠게 묶어 작은 빨간 로고보다 흰 본체가 이기게 한다.
    keys = (pixels // 48).astype(int)
    packed = (keys[:, 0] * 6 + keys[:, 1]) * 6 + keys[:, 2]
    values, counts = np.unique(packed, return_counts=True)
    order = np.argsort(-counts)
    centers = []
    for idx in order[:8]:
        sel = pixels[packed == values[idx]]
        centers.append((np.median(sel, axis=0), counts[idx] / len(pixels)))
    chosen = centers[0]
    # 가장 흔한 색이 밝은 무채색(어깨/흰 캡)일 때만, 또렷한 캡 색을 우선한다. 검은 캡은 그대로 둔다.
    if prefer_colorful and chosen[0].max() - chosen[0].min() < 55 and chosen[0].mean() > 120:
        best_score = 0
        for center, share in centers:
            saturation = center.max() - center.min()
            if saturation > 55 and share > 0.05:
                score = saturation * (0.3 + share)
                if score > best_score:
                    best_score, chosen = score, (center, share)
    color = tuple(int(round(v)) for v in chosen[0])
    second = None
    for center, share in centers[1:]:
        if share > 0.10 and np.linalg.norm(center - np.array(color)) > 90:
            second = tuple(int(round(v)) for v in center)
            break
    return color, second


def clean(color, fallback=(238, 238, 232)):
    r, g, b = (max(0, min(255, int(v))) for v in color)
    if r > 242 and g > 242 and b > 242:  # 배경과 같은 흰색이면 살짝 따뜻한 회색으로
        return fallback
    return (r, g, b)


def shade(color, factor):
    return tuple(max(0, min(255, int(round(v * factor)))) for v in color)


def analyze(path):
    im = np.asarray(Image.open(path).convert("RGB"))
    mask, (y0, y1, x0, x1) = product_mask(im)
    height = y1 - y0 + 1
    aspect = height / max(1, (x1 - x0 + 1))

    def zone(frac0, frac1, shrink=0.22):
        """경계 상자의 중앙 영역 픽셀. 마스크로 거르면 흰 제품에서 인쇄 부분만 남아 색이 왜곡된다."""
        width = x1 - x0 + 1
        ya, yb = int(y0 + frac0 * height), max(int(y0 + frac0 * height) + 1, int(y0 + frac1 * height))
        xa, xb = int(x0 + shrink * width), max(int(x0 + shrink * width) + 1, int(x1 - shrink * width))
        return im[ya:yb, xa:xb].reshape(-1, 3)

    return {"aspect": aspect, "zone": zone}


def colors_for(kind, analysis):
    """종류별 구역에서 본체/캡 색을 뽑는다. 튜브는 캡이 아래에 있다."""
    zone = analysis["zone"]
    zones = {
        "tube": ((0.25, 0.82), (0.88, 1.00)),
        "applicator": ((0.30, 0.85), (0.00, 0.14)),
        "bottle": ((0.35, 0.78), (0.02, 0.20)),
        "pump": ((0.35, 0.78), (0.00, 0.16)),
        "airless": ((0.35, 0.78), (0.02, 0.24)),
        "spray": ((0.35, 0.78), (0.00, 0.16)),
        "dropper": ((0.42, 0.88), (0.00, 0.26)),
        "jar": ((0.45, 0.72), (0.05, 0.28)),
        "sunstick": ((0.55, 0.95), (0.05, 0.45)),
        "pouch": ((0.10, 0.90), (0.10, 0.90)),
    }[kind]
    shrink = 0.04 if kind == "pouch" else 0.22  # 파우치는 전면을 그대로 본다
    body, second = dominant(zone(*zones[0], shrink))
    cap_raw, _ = dominant(zone(*zones[1], shrink), prefer_colorful=kind in ("pump", "spray"))
    body, cap = clean(body), clean(cap_raw, fallback=(214, 214, 208))
    # 캡과 본체 색이 거의 같으면 캡을 어둡게 해 경계가 보이게 한다.
    if np.linalg.norm(np.array(body) - np.array(cap)) < 26:
        cap = shade(cap, 0.82) if np.mean(cap) > 170 else shade(cap, 1.18)
    if second:  # 라벨 색은 본체와 절반 섞어 과하지 않은 톤으로
        panel = tuple(int(round(s * 0.55 + b * 0.45)) for s, b in zip(second, body))
    else:
        panel = shade(body, 1.15)
    if np.linalg.norm(np.array(panel) - np.array(body)) < 30:
        panel = shade(body, 1.25) if np.mean(body) < 180 else shade(body, 0.85)
    # 본체에 둘 라벨 띠 색. 뚜렷한 두 번째 색이 있으면 그 색, 본체가 유채색/어두우면 흰 띠, 흰 본체는 띠를 두지 않는다.
    label = None
    if second and np.linalg.norm(np.array(panel) - np.array(body)) > 28:
        label = panel
    elif max(body) - min(body) > 45 or np.mean(body) < 185:
        label = (247, 245, 239)
    return body, cap, panel, label


# ---- 로우폴리 메쉬 생성 -----------------------------------------------------

def flat(mesh):
    """면별 법선으로 전개해 평면 셰이딩으로 만든다."""
    if mesh.volume < 0:
        mesh.invert()
    verts = mesh.vertices[mesh.faces].reshape(-1, 3)
    normals = np.repeat(mesh.face_normals, 3, axis=0)
    faces = np.arange(len(verts)).reshape(-1, 3)
    import trimesh
    return trimesh.Trimesh(vertices=verts, faces=faces, vertex_normals=normals, process=False)


def lathe(profile, segments=14, zscale=1.0, rib=0.0):
    """(반지름, 높이) 프로필을 회전시킨다. 양끝은 중심 팬으로 막는다.
    rib을 주면 각을 번갈아 좁히고 넓혀 캡/뚜껑의 세로 홈을 낸다 (segments는 짝수)."""
    import trimesh
    verts, faces = [], []
    rings = []
    for r, y in profile:
        ring = []
        for i in range(segments):
            a = 2 * np.pi * i / segments
            rf = r * (1 + rib if i % 2 == 0 else 1 - rib) if rib else r
            ring.append(len(verts))
            verts.append([rf * np.cos(a), y, rf * zscale * np.sin(a)])
        rings.append(ring)
    for j in range(len(rings) - 1):
        for i in range(segments):
            a, b = rings[j][i], rings[j][(i + 1) % segments]
            c, d = rings[j + 1][(i + 1) % segments], rings[j + 1][i]
            faces.append([a, b, c])
            faces.append([a, c, d])
    bottom = len(verts); verts.append([0, profile[0][1], 0])
    top = len(verts); verts.append([0, profile[-1][1], 0])
    for i in range(segments):
        faces.append([bottom, rings[0][(i + 1) % segments], rings[0][i]])
        faces.append([top, rings[-1][i], rings[-1][(i + 1) % segments]])
    return flat(trimesh.Trimesh(vertices=np.array(verts, float), faces=np.array(faces), process=False))


def box(extents, center=(0, 0, 0)):
    import trimesh
    mesh = trimesh.creation.box(extents=extents)
    mesh.apply_translation(center)
    return flat(mesh)


def bulb(radius, center_y):
    import trimesh
    mesh = trimesh.creation.uv_sphere(radius=radius, count=[10, 6])
    mesh.apply_scale([1, 0.9, 1])
    mesh.apply_translation([0, center_y, 0])
    return flat(mesh)


def width_for(kind, aspect, product_id):
    """사진 종횡비에서 너비(높이=1 기준)를 정하되 종류별 정상 범위로 묶는다."""
    if kind == "jar":
        lo, hi, default = 1.0, 1.50, 1.28
    elif kind == "pouch":
        lo, hi, default = 0.58, 0.98, 0.72
    elif kind == "sunstick":
        lo, hi, default = 0.50, 0.85, 0.60
    elif kind == "applicator":
        lo, hi, default = 0.34, 0.48, 0.42
    elif kind in ("bottle", "spray"):
        lo, hi, default = 0.36, 0.58, 0.44
    elif kind == "dropper":
        lo, hi, default = 0.38, 0.60, 0.46
    elif kind in ("pump", "airless"):
        lo, hi, default = 0.40, 0.60, 0.48
    else:  # tube
        lo, hi, default = 0.42, 0.64, 0.52
    if kind == "sunstick" and product_id == 192:  # 넓은 케이스형 스틱
        return 0.82
    width = 1.0 / aspect if aspect > 0 else default
    if not (lo - 0.08 <= width <= hi + 0.15):  # 흰 제품 등 종횡비가 틀어진 경우
        width = default
    return max(lo, min(hi, width))


def build(kind, width, zscale=1.0, label=None):
    """종류별 부품 목록: (메쉬, 역할). 역할은 색 재료를 고르는 이름이다.
    label이 있으면 본체에 라벨 띠(panel)를 두르고, 밑단에는 어두운 띠(seal)를 두른다."""
    r = width / 2

    def band(profile, seg=14, zs=1.0):
        parts = [(lathe(profile, seg, zs), "seal")]  # 밑단 띠
        return parts

    def with_label(parts, profile, seg=14, zs=1.0):
        if label:
            parts.append((lathe(profile, seg, zs), "label"))
        return parts

    if kind == "bottle":
        parts = [(lathe([(r * .90, 0), (r, .02), (r, .60), (r * .97, .67), (r * .82, .73),
                        (r * .55, .77), (r * .42, .79), (r * .42, .84)], 14, zscale), "body"),
                (lathe([(r * .42, .80), (r * .52, .82), (r * .52, .88), (r * .50, .89),
                        (r * .50, .95), (r * .44, 1.0)], 24, zscale, rib=.025), "cap")]
        parts += band([(r * 1.008, .035), (r * 1.008, .095)], 14, zscale)
        return with_label(parts, [(r * 1.012, .30), (r * 1.012, .56)], 14, zscale)
    if kind == "pump":
        parts = [(lathe([(r * .90, 0), (r, .02), (r, .62), (r * .96, .69), (r * .78, .75),
                        (r * .42, .79), (r * .34, .82)], 14, zscale), "body"),
                (lathe([(r * .40, .79), (r * .40, .87)], 24, zscale, rib=.025), "cap"),
                (box([.52 * r, .13, .52 * r], (0, .925, 0)), "cap"),
                (box([1.05 * r, .07, .42 * r], (.28 * r, .962, 0)), "cap"),
                (box([.28 * r, .09, .38 * r], (.68 * r, .935, 0)), "cap")]
        parts += band([(r * 1.008, .035), (r * 1.008, .095)], 14, zscale)
        return with_label(parts, [(r * 1.012, .28), (r * 1.012, .54)], 14, zscale)
    if kind == "airless":
        parts = [(lathe([(r * .90, 0), (r, .02), (r, .76), (r * .94, .82), (r * .70, .85)], 14, zscale), "body"),
                (lathe([(r * .68, .84), (r * .68, .93), (r * .56, 1.0)], 12, zscale), "cap"),
                (lathe([(r * .69, .835), (r * .69, .865)], 14, zscale), "seal")]
        parts += band([(r * 1.008, .035), (r * 1.008, .095)], 14, zscale)
        return with_label(parts, [(r * 1.012, .32), (r * 1.012, .60)], 14, zscale)
    if kind == "spray":
        parts = [(lathe([(r * .90, 0), (r, .02), (r, .64), (r * .96, .71), (r * .70, .76),
                        (r * .42, .78)], 14, zscale), "body"),
                (lathe([(r * .42, .76), (r * .42, .85)], 20, rib=.025), "cap"),
                (box([.68 * r, .14, .58 * r], (0, .915, 0)), "cap"),
                (box([.55 * r, .065, .42 * r], (.42 * r, .95, 0)), "cap"),
                (box([.04 * r, .05, .30 * r], (.71 * r, .95, 0)), "seal")]  # 분사구 판
        parts += band([(r * 1.008, .035), (r * 1.008, .095)], 14, zscale)
        return with_label(parts, [(r * 1.012, .30), (r * 1.012, .56)], 14, zscale)
    if kind == "dropper":
        br = r * .36
        parts = [(lathe([(r * .90, 0), (r, .02), (r, .56), (r * .95, .65), (r * .72, .71),
                        (r * .42, .74), (r * .40, .78)], 14, zscale), "body"),
                (lathe([(r * .52, .72), (r * .52, .79)], 24, zscale, rib=.03), "cap"),
                (lathe([(r * .45, .78), (r * .42, .88), (r * .34, .91)], 12, zscale), "cap"),
                (bulb(br, .99 - br * .77), "cap")]
        parts += band([(r * 1.008, .035), (r * 1.008, .095)], 14, zscale)
        return with_label(parts, [(r * 1.012, .22), (r * 1.012, .46)], 14, zscale)
    if kind == "tube":
        parts = [(lathe([(r * .72, 0), (r * .80, .015), (r * .80, .11), (r * .74, .14)], 24, rib=.02), "cap"),
                (lathe([(r * .74, .13), (r * .92, .19), (r * .99, .26), (r, .55),
                        (r * 1.03, .88), (r, .93)], 14, 0.58), "body"),
                (box([2.02 * r, .085, .52 * r], (0, .962, 0)), "body")]
        # 압착부의 세로 홈 (앞뒤)
        for side in (1, -1):
            for fx in (-.5, 0, .5):
                parts.append((box([.035 * r, .07, .012], (fx * r, .960, side * (.26 * r + .004))), "seal"))
        return with_label(parts, [(r * 1.015, .34), (r * 1.028, .58)], 14, 0.58)
    if kind == "applicator":
        parts = [(lathe([(r * .50, .13), (r * .50, .19)], 20, 0.72, rib=.04), "cap"),
                (lathe([(r * .42, .135), (r * .20, .04), (r * .13, 0)], 10), "cap"),
                (lathe([(r * .55, .14), (r * .85, .20), (r * .95, .35), (r * .90, .72),
                        (r * .82, .92)], 12, 0.72), "body"),
                (box([1.78 * r, .08, .42 * r], (0, .96, 0)), "body")]
        return with_label(parts, [(r * .965, .38), (r * .925, .66)], 12, 0.72)
    if kind == "jar":
        parts = [(lathe([(r * .90, 0), (r, .03), (r, .58), (r * .97, .63)], 16), "body"),
                (lathe([(r * 1.05, .61), (r * 1.05, .84), (r * .99, .92), (r * .86, .965)], 28, rib=.018), "cap"),
                (lathe([(r * 1.055, .615), (r * 1.055, .655)], 16), "seal")]  # 뚜껑 경계 홈띠
        parts += band([(r * 1.008, .04), (r * 1.008, .10)], 16)
        return with_label(parts, [(r * 1.01, .16), (r * 1.01, .36)], 16)
    if kind == "sunstick":
        parts = [(lathe([(r * .88, 0), (r, .03), (r, .47)], 14, 0.62), "body"),
                (lathe([(r * 1.04, .47), (r * 1.04, .90), (r * .92, .99), (r * .70, 1.0)], 14, 0.62), "cap"),
                (lathe([(r * 1.05, .465), (r * 1.05, .505)], 14, 0.62), "seal")]  # 캡 경계 홈띠
        parts += band([(r * 1.008, .03), (r * 1.008, .075)], 14, 0.62)
        return with_label(parts, [(r * 1.015, .12), (r * 1.015, .32)], 14, 0.62)
    if kind == "pouch":
        return pouch(width)
    raise ValueError(kind)


def pouch(width):
    import trimesh
    height, depth, rad = 1.0, 0.055, width * 0.16
    pts = []
    corners = [(width / 2 - rad, height - rad, 0), (-width / 2 + rad, height - rad, 90),
               (-width / 2 + rad, rad, 180), (width / 2 - rad, rad, 270)]
    for cx, cy, start in corners:
        for k in range(3):
            a = np.radians(start + 30 * k)
            pts.append([cx + rad * np.cos(a), cy + rad * np.sin(a)])
    n = len(pts)
    verts = [[x, y, -depth / 2] for x, y in pts] + [[x, y, depth / 2] for x, y in pts]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j]); faces.append([i, n + j, n + i])           # 옆면
        faces.append([n, n + i, n + j]); faces.append([2 * n, j, i])           # 앞뒤 팬은 아래 중심점 사용
    # 중심점을 뒤(0), 앞(1)에 추가해 팬 삼각형으로 교체
    verts.append([0, height / 2, -depth / 2]); verts.append([0, height / 2, depth / 2])
    faces = faces[:2 * n]
    for i in range(n):
        j = (i + 1) % n
        faces.append([2 * n, j, i])
        faces.append([2 * n + 1, n + i, n + j])
    body = flat(trimesh.Trimesh(vertices=np.array(verts, float), faces=np.array(faces), process=False))
    parts = [(body, "body"),
             (box([width * .94, .07, depth * 1.2], (0, .945, 0)), "seal"),
             (box([width * .94, .05, depth * 1.2], (0, .04, 0)), "seal"),
             (box([width * .64, .48, .006], (0, .50, depth / 2 + .002)), "panel")]
    # 봉합부의 가로 홈 (앞뒤)
    for side in (1, -1):
        for gy in (.925, .955):
            parts.append((box([width * .9, .010, .004], (0, gy, side * (depth * .6 + .002))), "panel"))
    return parts


# ---- GLB 내보내기 -----------------------------------------------------------

def export_glb(parts, colors, roughness, path):
    import trimesh
    mats = {}
    for role in ("body", "cap", "panel", "seal", "label"):
        rgb = colors[role]
        mats[role] = trimesh.visual.material.PBRMaterial(
            name=role,
            baseColorFactor=[v / 255 for v in (*rgb, 255)],
            roughnessFactor=roughness[role], metallicFactor=0.0)
    scene = trimesh.Scene()
    tris = 0
    for mesh, role in parts:
        mesh.visual = trimesh.visual.TextureVisuals(material=mats[role])
        scene.add_geometry(mesh, node_name=f"{role}_{len(scene.geometry)}")
        tris += len(mesh.faces)
    path.write_bytes(scene.export(file_type="glb"))
    return tris


ROUGHNESS = {"body": 0.42, "cap": 0.38, "panel": 0.7, "seal": 0.7, "label": 0.65}


def download(product, cache):
    path = cache / f"{product['id']}.jpg"
    if path.exists() and path.stat().st_size > 0:
        return path
    urllib.request.urlretrieve(product["photo"], path)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=ROOT / "models", type=pathlib.Path)
    parser.add_argument("--cache", default=pathlib.Path("/tmp/skinary-product-images"), type=pathlib.Path,
                        help="제품 이미지 캐시 폴더 (없으면 photo 주소에서 내려받음)")
    parser.add_argument("--ids", help="쉼표 구분 id만 생성 (기본: DB 전체)")
    parser.add_argument("--upload", action="store_true", help="생성 후 스토리지 서버로 rsync")
    args = parser.parse_args()

    db.load_env()
    conn = db.connect()
    rows = conn.execute("SELECT id, brand, name, category, volume_ml, photo FROM products ORDER BY id").fetchall()
    if args.ids:
        wanted = {int(v) for v in args.ids.split(",") if v.strip()}
        rows = [r for r in rows if r["id"] in wanted]
    args.out.mkdir(parents=True, exist_ok=True)
    args.cache.mkdir(parents=True, exist_ok=True)
    base = os.environ.get("SKINARY_STORAGE_BASE_URL", "")

    def work(product):
        kind = archetype(product)
        path = download(product, args.cache)
        analysis = analyze(path)
        body, cap, panel, label = colors_for(kind, analysis)
        override = COLOR_OVERRIDES.get(product["id"], {})
        body = override.get("body", body)
        cap = override.get("cap", cap)
        width = width_for(kind, analysis["aspect"], product["id"])
        zscale = FLAT.get(product["id"], 1.0)
        parts = build(kind, width, zscale, label)
        out_path = args.out / f"{product['id']}.glb"
        tris = export_glb(parts, {"body": body, "cap": cap, "panel": panel,
                                  "seal": shade(body, 0.86), "label": label or panel}, ROUGHNESS, out_path)
        lo = np.min([m.bounds[0] for m, _ in parts], axis=0)
        hi = np.max([m.bounds[1] for m, _ in parts], axis=0)
        dims = hi - lo
        return {"id": product["id"], "brand": product["brand"], "name": product["name"],
                "category": product["category"], "volumeMl": product["volume_ml"],
                "archetype": kind,
                "model": f"{product['id']}.glb",
                "url": f"{base}/models/{product['id']}.glb" if base else f"/models/{product['id']}.glb",
                "image": product["photo"],
                "colors": {"body": "#%02x%02x%02x" % body, "cap": "#%02x%02x%02x" % cap,
                           "panel": "#%02x%02x%02x" % panel,
                           "label": ("#%02x%02x%02x" % label) if label else None},
                "triangles": tris, "bytes": out_path.stat().st_size,
                "size": [round(v, 3) for v in dims],
                "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        manifest = sorted(pool.map(work, rows), key=lambda m: m["id"])
    (args.out / "manifest.json").write_text(
        json.dumps({"baseUrl": base, "modelDir": "/models", "count": len(manifest), "models": manifest},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(m["bytes"] for m in manifest)
    print(f"generated {len(manifest)} models, {total/1e6:.2f} MB total, "
          f"max {max(m['bytes'] for m in manifest)/1e3:.1f} KB, "
          f"triangles max {max(m['triangles'] for m in manifest)}")
    from collections import Counter
    print(Counter(m["archetype"] for m in manifest))

    if args.upload:
        key, user, host = (os.environ[k] for k in ("SKINARY_STORAGE_KEY", "SKINARY_STORAGE_USER", "SKINARY_STORAGE_HOST"))
        remote_dir = os.environ.get("SKINARY_STORAGE_MODEL_DIR", "/srv/storage/models")
        key_path = pathlib.Path(key)
        if not key_path.is_absolute():
            key_path = ROOT / key_path
        cmd = ["rsync", "-az", "--delete", "-e", f"ssh -i {key_path} -o BatchMode=yes",
               str(args.out) + "/", f"{user}@{host}:{remote_dir}/"]
        print("upload:", " ".join(cmd[1:]))
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
