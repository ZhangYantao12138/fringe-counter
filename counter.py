"""Fringe counting from two spatial profiles per frame."""
import csv
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d as smooth


def highpass(im):
    im = im.astype('f')
    return cv2.GaussianBlur(im, (5, 5), 1) - im


def count(a):
    b = a - smooth(a, 14, axis=0)
    spec = abs(np.fft.rfft(b * np.hanning(133), 512))[:, 5:24]
    k = (smooth(spec, 24, axis=0).argmax(1) + 5) / 512
    x = np.arange(-66, 67)
    carrier = b * np.exp(2j * np.pi * x * k[:, None])
    totals = []
    notes = []
    for width in (14, 35, 23):
        weight = np.exp(-.5 * (x / width) ** 2)
        z = (carrier * weight).sum(1)
        q = np.unwrap(np.angle(z)) / (2 * np.pi)
        direction = 1 if q[-1] >= q[0] else -1
        q *= direction
        frames = np.where(np.diff(np.floor(np.maximum.accumulate(q))) > 0)[0] + 1
        totals.append(len(frames))
    if max(totals) != min(totals):
        notes.append('窗口结果不一致 ' + '/'.join(map(str, totals)))
    if np.min(np.diff(q)) < -.18 or np.max(np.diff(q)) > .35:
        notes.append('疑似反向、跳帧或信号过弱')
    if np.percentile(abs(z) * 2 / weight.sum(), 10) < .45:
        notes.append('对比度低，需复核')
    if min(abs(q[[0, -1]] - np.round(q[[0, -1]]))) < .12:
        notes.append('起止接近过线，可能相差一条')
    return frames, notes


def analyze(path, center, angle=25, progress=lambda i, n: None):
    cap = cv2.VideoCapture(str(path))
    fps, total = cap.get(5), int(cap.get(7))
    cx, cy = center
    y, x = np.mgrid[-45:46:2, -66:67].astype('f')
    t = np.deg2rad(angle)
    u, v = x * np.cos(t) + y * np.sin(t), y * np.cos(t) - x * np.sin(t)
    profiles, scores, points = [], [], []
    try:
        if not cap.isOpened() or not 0 < fps < 10000:
            raise ValueError('无法读取视频或帧率，请尝试恒定帧率的 MP4。')
        while True:
            ok, f = cap.read()
            if not ok:
                break
            h, w = f.shape[:2]
            if not (110 <= cx < w-110 and 110 <= cy < h-110):
                raise ValueError('请在距离画面边缘至少 110 像素的位置选点。')
            a = cv2.cvtColor(f[cy-110:cy+111, cx-110:cx+111], cv2.COLOR_BGR2GRAY)
            hp = highpass(a)
            if not profiles:
                template = hp[67:154, 67:154].copy()
            res = cv2.matchTemplate(hp[44:177, 44:177], template, cv2.TM_CCOEFF_NORMED)
            _, score, _, (px, py) = cv2.minMaxLoc(res)
            dx, dy = px - 23, py - 23
            scores.append(score)
            points.append((cx+dx, cy+dy))
            profiles.append([cv2.remap(a.astype('f'), u+110+ox, v+110+oy,
                                      cv2.INTER_LINEAR).mean(0) for ox, oy in [(0, 0), (dx, dy)]])
            if len(profiles) % 25 == 0:
                progress(len(profiles), total)
    finally:
        cap.release()
    if len(profiles) < 30:
        raise ValueError('有效帧不足 30 帧。')
    if total > len(profiles)+2:
        raise ValueError('解码提前结束，无法统计全片。请先转码。')
    p = np.array(profiles)
    fixed, fn = count(p[:, 0])
    tracked, tn = count(p[:, 1])
    if np.percentile(scores, 5) < .5 or np.max(np.abs(np.array(points)-center)) >= 23:
        tn.append('跟踪不可靠，请优先参考固定点')
    return dict(fps=fps, n=len(p), fixed=fixed, tracked=tracked, points=points,
                notes=[('固定点', fn), ('跟踪点', tn)], center=center, angle=angle)


def export(result, path):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        out = csv.writer(f)
        out.writerow(['模式','总条数','序号','帧号(从0开始)','时间(秒)','X','Y','旋转角度','帧率','总帧数','提示'])
        for key, (name, notes) in zip(('fixed', 'tracked'), result['notes']):
            frames = result[key]
            for i, frame in enumerate(frames if len(frames) else [None], 1):
                xy = result['center'] if key == 'fixed' or frame is None else result['points'][frame]
                out.writerow([name, len(frames), i if frame is not None else 0, frame,
                              round(frame/result['fps'], 5) if frame is not None else '',
                              *xy, result['angle'], result['fps'], result['n'], ' / '.join(notes)])

