import io, os, re, tempfile, zipfile
from pathlib import Path
from urllib.parse import urlparse
import cv2, imagehash
import numpy as np
from PIL import Image
import yt_dlp
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas

def validate_url(url):
    p = urlparse(url)
    host = (p.hostname or "").lower()
    if p.scheme != "https" or host not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"} or p.username or p.password:
        raise ValueError("Enter a valid HTTPS YouTube URL.")

def get_video_info(url):
    validate_url(url)
    with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "noplaylist": True}) as ydl:
        i = ydl.extract_info(url, download=False)
    return {"title": i.get("title", "YouTube video"), "duration": int(i.get("duration") or 0), "id": i.get("id")}

def download_authorized_video(url):
    validate_url(url)
    folder = tempfile.mkdtemp(prefix="yt_lecture_")
    # This app extracts video frames only; audio is unnecessary.
    # Prefer an available MP4 video-only stream, then fall back to any
    # video-only stream, and finally to a combined format if that is all
    # the source provides.
    opts = {
        "outtmpl": os.path.join(folder, "source.%(ext)s"),
        "format": "bestvideo[ext=mp4]/bestvideo/best",
        "quiet": True,
        "no_warnings": False,
        "noplaylist": True,
        "retries": 3,
        "fragment_retries": 3,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = ydl.prepare_filename(info)

    # Resolve the actual downloaded filename (yt-dlp may choose another
    # extension or apply a postprocessor).
    if not os.path.exists(path):
        candidates = sorted(
            Path(folder).glob("source.*"),
            key=lambda candidate: candidate.stat().st_size,
            reverse=True,
        )
        if not candidates:
            raise RuntimeError(
                "yt-dlp finished but no video file was found in its download folder."
            )
        path = str(candidates[0])
    title = re.sub(r"[^A-Za-z0-9 _-]", "", info.get("title", "Lecture Slides"))[:80]
    return path, title or "Lecture Slides"

def probe_video(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise RuntimeError("Unable to open video. Install FFmpeg and try again.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    result = {"width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
              "duration": frames / fps if fps else 0, "fps": fps}
    cap.release()
    return result

def _frame_signature(frame):
    h, w = frame.shape[:2]
    # Resize for fast comparison; blur suppresses cursor and compression noise.
    small = cv2.resize(frame, (320, max(1, int(320*h/w))))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    return gray

def _difference(a, b):
    if a is None or b is None:
        return 100.0
    return float(np.mean(cv2.absdiff(a, b)))



def _sharpness(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _resize_for_memory(frame, max_width=1280):
    h, w = frame.shape[:2]
    if w > max_width:
        frame = cv2.resize(frame, (max_width, max(1, int(h * max_width / w))),
                           interpolation=cv2.INTER_AREA)
    return frame


def _apply_overlay_mask(frame, mask_percent):
    if not mask_percent:
        return frame
    x_pct, y_pct, w_pct, h_pct = mask_percent
    h, w = frame.shape[:2]
    x1, y1 = max(0, min(w - 1, int(w*x_pct/100))), max(0, min(h - 1, int(h*y_pct/100)))
    x2, y2 = max(x1+1, min(w, int(w*(x_pct+w_pct)/100))), max(y1+1, min(h, int(h*(y_pct+h_pct)/100)))
    mask = np.zeros((h, w), dtype=np.uint8)
    mask[y1:y2, x1:x2] = 255
    return cv2.inpaint(frame, mask, 7, cv2.INPAINT_TELEA)


def _clean_scene(scene_frames, cleanup_mode, overlay_mask):
    if not scene_frames:
        return None
    ranked = sorted(scene_frames, key=lambda item: _sharpness(item[1]), reverse=True)
    chosen = sorted(ranked[:min(3, len(ranked))], key=lambda item: item[0])
    if cleanup_mode == "Best unobstructed frame only" or len(chosen) < 3:
        timestamp, frame = max(chosen, key=lambda item: _sharpness(item[1]))
        clean = frame.copy()
    else:
        # At most three resized frames are combined. This bounds temporary
        # memory even for 1080p/4K source videos.
        stack = np.stack([item[1] for item in chosen], axis=0)
        clean = np.median(stack, axis=0).astype(np.uint8)
        timestamp = chosen[len(chosen)//2][0]
        del stack
    clean = _apply_overlay_mask(clean, overlay_mask)
    rgb = cv2.cvtColor(clean, cv2.COLOR_BGR2RGB)
    result = (float(timestamp), Image.fromarray(rgb).convert("RGB"))
    del clean, rgb
    return result


def extract_slides(path, sample_fps=1, min_stable_seconds=2.0, change_threshold=18,
                   cleanup_mode="Best unobstructed frame only", overlay_mask=None,
                   progress_callback=None):
    """Wait for each slide transition to settle, then capture its sharpest frame."""
    import gc
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise RuntimeError("Unable to open video.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = total / fps if fps else 0
    interval = 1.0 / max(1, sample_fps)
    stable_needed = max(2, int(np.ceil(min_stable_seconds / interval)))
    result, hashes = [], []
    previous_sig = None
    candidate_frames = []
    stable_count = 0
    confirmed = False
    t = 0.0

    def keep_sharpest(target, timestamp, frame, limit=3):
        item = (timestamp, frame.copy())
        if len(target) < limit:
            target.append(item)
            return
        weakest = min(range(len(target)), key=lambda i: _sharpness(target[i][1]))
        if _sharpness(frame) > _sharpness(target[weakest][1]):
            target[weakest][1].fill(0)
            target[weakest] = item

    def finish_candidate():
        nonlocal candidate_frames
        if len(candidate_frames) < stable_needed:
            for _, old in candidate_frames:
                old.fill(0)
            candidate_frames = []
            return
        cleaned = _clean_scene(candidate_frames, cleanup_mode, overlay_mask)
        for _, old in candidate_frames:
            old.fill(0)
        candidate_frames = []
        if not cleaned:
            return
        timestamp, image = cleaned
        thumb = image.copy(); thumb.thumbnail((256, 256))
        ph = imagehash.phash(thumb)
        if not any((ph - old) <= 5 for old in hashes):
            result.append({"image": image, "time": timestamp}); hashes.append(ph)
        else:
            image.close()
        thumb.close()

    while t < duration:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, raw = cap.read()
        if not ok:
            break
        frame = _resize_for_memory(raw, max_width=1280); del raw
        sig = _frame_signature(frame)
        diff = _difference(previous_sig, sig) if previous_sig is not None else 0.0
        if previous_sig is None:
            candidate_frames = [(t, frame.copy())]; stable_count = 1; confirmed = False
        elif diff >= change_threshold:
            if confirmed:
                finish_candidate()
            else:
                for _, old in candidate_frames: old.fill(0)
                candidate_frames = []
            candidate_frames = [(t, frame.copy())]; stable_count = 1; confirmed = False
        else:
            if not confirmed:
                keep_sharpest(candidate_frames, t, frame)
                stable_count += 1
                if stable_count >= stable_needed: confirmed = True
            elif candidate_frames:
                keep_sharpest(candidate_frames, t, frame)
        previous_sig = sig
        del frame, sig
        if progress_callback and duration:
            progress_callback(min(90, int(t / duration * 90)))
        t += interval

    if confirmed: finish_candidate()
    else:
        for _, old in candidate_frames: old.fill(0)
    cap.release(); del candidate_frames, previous_sig; gc.collect()
    if progress_callback: progress_callback(100)
    if not result:
        raise RuntimeError("No stable slides were detected. Try a longer wait after slide changes or a clearer video.")
    return result

def make_pptx(slides):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    for item in slides:
        slide = prs.slides.add_slide(blank)
        im = item["image"]
        ratio, page = im.width / im.height, 13.333 / 7.5
        if ratio > page:
            width, height, left, top = 13.333, 13.333 / ratio, 0, (7.5 - 13.333 / ratio) / 2
        else:
            height, width, top, left = 7.5, 7.5 * ratio, 0, (13.333 - 7.5 * ratio) / 2
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        buf.seek(0)
        slide.shapes.add_picture(buf, Inches(left), Inches(top), width=Inches(width), height=Inches(height))
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()

def ocr_available():
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False

def make_editable_pptx(slides):
    """Create slides with original image plus editable OCR text elements positioned over it."""
    import pytesseract
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    for item in slides:
        slide = prs.slides.add_slide(blank)
        im = item["image"]
        ratio, page = im.width / im.height, 13.333 / 7.5
        if ratio > page:
            width, height, left, top = 13.333, 13.333 / ratio, 0, (7.5 - 13.333 / ratio) / 2
        else:
            height, width, top, left = 7.5, 7.5 * ratio, 0, (13.333 - 7.5 * ratio) / 2
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        buf.seek(0)
        slide.shapes.add_picture(buf, Inches(left), Inches(top), width=Inches(width), height=Inches(height))
        data = pytesseract.image_to_data(im, output_type=pytesseract.Output.DICT, config="--psm 11")
        sx, sy = width / im.width, height / im.height
        for i, raw in enumerate(data["text"]):
            text = raw.strip()
            try:
                conf = float(data["conf"][i])
            except (ValueError, TypeError):
                conf = -1
            if not text or conf < 45:
                continue
            x, y = int(data["left"][i]), int(data["top"][i])
            bw, bh = max(1, int(data["width"][i])), max(1, int(data["height"][i]))
            shape = slide.shapes.add_textbox(Inches(left + x*sx), Inches(top + y*sy),
                                             Inches(max(0.08, bw*sx)), Inches(max(0.08, bh*sy)))
            tf = shape.text_frame
            tf.clear()
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            run = p.add_run()
            run.text = text
            run.font.size = Pt(max(6, min(28, bh * sy * 72 * 0.8)))
            run.font.color.rgb = RGBColor(0, 0, 0)
            run.font.bold = False
            # Transparent OCR overlay: text is selectable/editable while original remains visually preserved.
            shape.fill.background()
            shape.line.fill.background()
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()

def make_pdf(slides):
    out = io.BytesIO()
    pw, ph = landscape(A4)
    pdf = canvas.Canvas(out, pagesize=(pw, ph))
    for item in slides:
        buf = io.BytesIO()
        item["image"].save(buf, format="PNG")
        buf.seek(0)
        im = Image.open(buf)
        ratio, page = im.width / im.height, pw / ph
        if ratio > page:
            w, h, x, y = pw, pw / ratio, 0, (ph - pw / ratio) / 2
        else:
            h, w, y, x = ph, ph * ratio, 0, (pw - ph * ratio) / 2
        pdf.drawImage(buf, x, y, width=w, height=h, preserveAspectRatio=True)
        pdf.showPage()
    pdf.save()
    return out.getvalue()

def make_slide_zip(slides):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for i, item in enumerate(slides, 1):
            b = io.BytesIO()
            item["image"].save(b, format="PNG")
            z.writestr(f"slides/slide_{i:03d}_{item['time']:.1f}s.png", b.getvalue())
        index = "\n".join(f"Slide {i}: {item['time']:.2f} seconds" for i, item in enumerate(slides, 1))
        z.writestr("slides_index.txt", index)
    return out.getvalue()
