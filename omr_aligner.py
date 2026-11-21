"""
Module omr_aligner.py
Căn chỉnh phối cảnh, trải phẳng và tự động nhận diện OMR trực quan cho GV Duyệt.
Hỗ trợ cả 3 môn: Toán 8, Tin 8, Toán 7.
"""

import os
import json
import cv2
import numpy as np
from datetime import datetime

BASE_DIR = os.path.abspath(r"e:\Giao an\AGiaoan26_27\ontap_github")

OMR_SPECS = {
    'Toan8': {
        'w': 960,
        'h': 860,
        'rDot': 14,
        'p1RowsY': [169, 223, 277, 330, 384, 438, 492, 546, 600, 653, 707, 761],
        'p1ColsX': {'A': 138, 'B': 185, 'C': 232, 'D': 280},
        'p2Items': [
            ('13a', 169, 460, 508), ('13b', 223, 460, 508),
            ('13c', 277, 460, 508), ('13d', 330, 460, 508),
            ('14a', 169, 700, 748), ('14b', 223, 700, 748),
            ('14c', 277, 700, 748), ('14d', 330, 700, 748)
        ],
        'sample_flat': os.path.join(BASE_DIR, r"images\omr_flat\2026_2027\GK1\Toan8\8A10\hs_20261115_191343_001_flat.jpg")
    },
    'Tin8': {
        'w': 1080,
        'h': 880,
        'rDot': 19,
        'p1RowsY': [74, 142, 210, 278, 348, 418, 486, 555, 624, 694, 763, 832],
        'p1ColsX': {'A': 152, 'B': 237, 'C': 322, 'D': 407},
        'p2Items': [
            ('13a', 74, 626, 712), ('13b', 142, 626, 712),
            ('13c', 210, 626, 712), ('13d', 278, 626, 712),
            ('14a', 348, 626, 712), ('14b', 418, 626, 712),
            ('14c', 486, 626, 712), ('14d', 555, 626, 712)
        ],
        'sample_flat': os.path.join(BASE_DIR, r"images\omr_flat\2026_2027\GK1\Tin8\8A10\hs_20261115_084140_001_flat.jpg")
    },
    'Toan7': {
        'w': 817,
        'h': 888,
        'rDot': 15,
        'p1RowsY': [int(r * 888) for r in [0.068, 0.148, 0.226, 0.307, 0.384, 0.465, 0.543, 0.624, 0.702, 0.780, 0.857, 0.936]],
        'p1ColsX': {'A': int(0.198 * 817), 'B': int(0.308 * 817), 'C': int(0.416 * 817), 'D': int(0.524 * 817)},
        'p2Items': [
            ('13a', int(0.063 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('13b', int(0.141 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('13c', int(0.222 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('13d', int(0.300 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('14a', int(0.379 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('14b', int(0.458 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('14c', int(0.539 * 888), int(0.813 * 817), int(0.922 * 817)),
            ('14d', int(0.621 * 888), int(0.813 * 817), int(0.922 * 817))
        ],
        'sample_flat': os.path.join(BASE_DIR, r"images\omr_crops\2026_2027\GK1\Toan7\7A9\hs_001_omr.jpg")
    }
}

def detect_subject_key(exam_id):
    if 'Toan8' in exam_id:
        return 'Toan8'
    elif 'Tin8' in exam_id:
        return 'Tin8'
    elif 'Toan7' in exam_id:
        return 'Toan7'
    return 'Toan8'

def align_and_flatten_roi(roi, subj_key):
    spec = OMR_SPECS[subj_key]
    target_w, target_h = spec['w'], spec['h']
    sample_flat_path = spec['sample_flat']

    # Strategy 1: SIFT / ORB Feature Matching against sample flat
    # This is extremely robust against rotation, skew, perspective distortion, and partial selections
    if os.path.exists(sample_flat_path):
        sample_img = cv2.imread(sample_flat_path)
        if sample_img is not None:
            sift = cv2.SIFT_create()
            kp_roi, des_roi = sift.detectAndCompute(roi, None)
            kp_smp, des_smp = sift.detectAndCompute(sample_img, None)

            if des_roi is not None and des_smp is not None and len(kp_roi) >= 10 and len(kp_smp) >= 10:
                bf = cv2.BFMatcher()
                matches = bf.knnMatch(des_roi, des_smp, k=2)
                good = []
                for m_tuple in matches:
                    if len(m_tuple) == 2:
                        m, n = m_tuple
                        if m.distance < 0.75 * n.distance:
                            good.append(m)

                if len(good) >= 15:
                    src_pts = np.float32([kp_roi[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                    dst_pts = np.float32([kp_smp[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                    H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                    if H is not None and np.sum(mask) >= 10:
                        warped = cv2.warpPerspective(roi, H, (target_w, target_h))
                        return warped, "SIFT_HOMOGRAPHY"

    # Strategy 2: Contour detection (Square fiducials for Toan8, big rectangles for Tin8/Toan7)
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 5)

    if subj_key == 'Toan8':
        # Find square fiducials in 4 corners
        cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        squares = []
        for c in cnts:
            peri = cv2.arcLength(c, True)
            approx = cv2.approxPolyDP(c, 0.04 * peri, True)
            if len(approx) == 4:
                x, y, w, h = cv2.boundingRect(approx)
                aspect = w / float(h)
                area = cv2.contourArea(approx)
                if 200 < area < 8000 and 0.7 < aspect < 1.4:
                    squares.append((x + w/2, y + h/2, approx))

        if len(squares) >= 4:
            # Sort to find 4 corners: TL, TR, BL, BR
            pts = np.array([[s[0], s[1]] for s in squares], dtype="float32")
            tl = pts[np.argmin(pts[:, 0] + pts[:, 1])]
            br = pts[np.argmax(pts[:, 0] + pts[:, 1])]
            tr = pts[np.argmax(pts[:, 0] - pts[:, 1])]
            bl = pts[np.argmin(pts[:, 0] - pts[:, 1])]
            src_box = np.array([tl, tr, br, bl], dtype="float32")
            # Target corner fiducial centers for Toan8 960x860
            dst_box = np.array([[90, 114], [890, 114], [890, 814], [90, 814]], dtype="float32")
            M = cv2.getPerspectiveTransform(src_box, dst_box)
            warped = cv2.warpPerspective(roi, M, (target_w, target_h))
            return warped, "SQUARE_FIDUCIALS"
    else:
        # Largest 2 or 3 contours
        cnts, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:5]
        for c in cnts:
            peri = cv2.arcLength(c, True)
            approx = cv2.approxPolyDP(c, 0.03 * peri, True)
            if len(approx) == 4 and cv2.contourArea(approx) > (roi.shape[0] * roi.shape[1] * 0.2):
                pts = approx.reshape(4, 2).astype("float32")
                tl = pts[np.argmin(pts[:, 0] + pts[:, 1])]
                br = pts[np.argmax(pts[:, 0] + pts[:, 1])]
                tr = pts[np.argmax(pts[:, 0] - pts[:, 1])]
                bl = pts[np.argmin(pts[:, 0] - pts[:, 1])]
                src_box = np.array([tl, tr, br, bl], dtype="float32")
                dst_box = np.array([[0, 0], [target_w, 0], [target_w, target_h], [0, target_h]], dtype="float32")
                M = cv2.getPerspectiveTransform(src_box, dst_box)
                warped = cv2.warpPerspective(roi, M, (target_w, target_h))
                return warped, "RECT_CONTOUR"

    # Fallback: simple resize
    warped = cv2.resize(roi, (target_w, target_h))
    return warped, "RESIZE_FALLBACK"

def detect_bubbles_from_flat(flat_img, subj_key, official_key_p1, official_key_p2):
    spec = OMR_SPECS[subj_key]
    gray = cv2.cvtColor(flat_img, cv2.COLOR_BGR2GRAY)
    r_dot = spec.get('rDot', 14)

    # 1. Part 1 Detection
    p1_rows = spec['p1RowsY']
    p1_cols = spec['p1ColsX']
    p1_answers = {}
    p1_results = {}
    bubbles = []

    col_x_map_raw = {'A': 156, 'B': 194, 'C': 232, 'D': 270}

    for idx, cy in enumerate(p1_rows):
        q_key = f"C{idx + 1}"
        intensities = {}
        for opt, cx in p1_cols.items():
            mask = np.zeros(gray.shape, dtype=np.uint8)
            cv2.circle(mask, (int(cx), int(cy)), int(r_dot * 0.7), 255, -1)
            mean_val = cv2.mean(gray, mask=mask)[0]
            intensities[opt] = mean_val

        # Sort intensities: lowest mean is darkest/filled
        sorted_opts = sorted(intensities.items(), key=lambda item: item[1])
        best_opt, best_val = sorted_opts[0]
        second_opt, second_val = sorted_opts[1]

        # Check contrast against non-filled
        chosen = ""
        if best_val < 130 or (second_val - best_val) > 25:
            chosen = best_opt

        p1_answers[q_key] = chosen
        corr_opt = official_key_p1.get(q_key, "")
        is_ok = (chosen == corr_opt and chosen != "")
        p1_results[q_key] = is_ok

        raw_x = col_x_map_raw.get(chosen, 232)
        raw_y = 717 + idx * 37
        bubbles.append({
            "has_bubble": bool(chosen),
            "chosen": chosen or None,
            "x": raw_x,
            "y": raw_y,
            "mark_x": raw_x + 14,
            "mark_y": raw_y - 12,
            "ok": is_ok,
            "correct_x": None if is_ok else col_x_map_raw.get(corr_opt),
            "correct_y": None if is_ok else raw_y,
            "q": q_key
        })

    # Part 1 score (0.25 per correct question)
    p1_score = round(sum(1 for v in p1_results.values() if v) * 0.25, 2)

    # 2. Part 2 Detection
    p2_items = spec['p2Items']
    p2_answers = {}
    p2_results = {}

    for key, cy, xD, xS in p2_items:
        maskD = np.zeros(gray.shape, dtype=np.uint8)
        maskS = np.zeros(gray.shape, dtype=np.uint8)
        cv2.circle(maskD, (int(xD), int(cy)), int(r_dot * 0.7), 255, -1)
        cv2.circle(maskS, (int(xS), int(cy)), int(r_dot * 0.7), 255, -1)
        valD = cv2.mean(gray, mask=maskD)[0]
        valS = cv2.mean(gray, mask=maskS)[0]

        chosen = ""
        diff = abs(valD - valS)
        if diff > 20 or min(valD, valS) < 130:
            chosen = "Đ" if valD < valS else "S"

        p2_answers[key] = chosen
        corr_opt = official_key_p2.get(key, "")
        is_ok = (chosen == corr_opt and chosen != "")
        p2_results[key] = is_ok

        # Raw bubble mapping
        is_c13 = key.startswith("13")
        sub_ch = key[2] if len(key) >= 3 else 'a'
        sub_idx = ['a', 'b', 'c', 'd'].index(sub_ch) if sub_ch in ['a', 'b', 'c', 'd'] else 0
        raw_y = 711 + sub_idx * 36
        if is_c13:
            raw_x = 416 if chosen == "Đ" else 454
            corr_x = 416 if corr_opt == "Đ" else 454
        else:
            raw_x = 602 if chosen == "Đ" else 638
            corr_x = 602 if corr_opt == "Đ" else 638

        bubbles.append({
            "has_bubble": bool(chosen),
            "chosen": chosen or None,
            "x": raw_x,
            "y": raw_y,
            "mark_x": raw_x + 14,
            "mark_y": raw_y - 12,
            "ok": is_ok,
            "correct_x": None if is_ok else corr_x,
            "correct_y": None if is_ok else raw_y,
            "q": key
        })

    # Part 2 score: Linear scale 0.25 per correct option
    p2_score = round(sum(1 for v in p2_results.values() if v) * 0.25, 2)

    return {
        'p1_answers': p1_answers,
        'p1_results': p1_results,
        'p1_score': p1_score,
        'p2_answers': p2_answers,
        'p2_results': p2_results,
        'p2_score': p2_score,
        'bubbles': bubbles
    }
