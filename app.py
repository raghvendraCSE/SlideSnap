import os, tempfile, zipfile
from pathlib import Path
import cv2
import streamlit as st
from slide_extractor import (
    get_video_info, download_authorized_video, probe_video, extract_slides,
    make_pptx, make_editable_pptx, make_pdf, make_slide_zip, ocr_available
)

st.set_page_config(page_title="Lecture to PPT AI", page_icon="🎓", layout="wide")
st.title("🎓 YouTube Lecture → PowerPoint")
st.caption("Paste a lecture link. The app automatically detects presentation changes and creates downloadable files.")
st.info("Only process videos you own or are authorized to use. YouTube access, downloading and reuse are subject to YouTube's terms and copyright. This app does not bypass DRM or private/private-access controls.")

for key, default in [("video_path", None), ("video_name", "lecture"), ("video_info", None), ("slides", None), ("analysis_done", False)]:
    if key not in st.session_state:
        st.session_state[key] = default

tab1, tab2 = st.tabs(["YouTube link", "Upload video"])
with tab1:
    url = st.text_input("YouTube video URL", placeholder="https://www.youtube.com/watch?v=...")
    c1, c2 = st.columns(2)
    if c1.button("Check video details"):
        try:
            st.session_state.video_info = get_video_info(url.strip())
            info = st.session_state.video_info
            st.success(f"{info['title']} · {info['duration'] // 60} min {info['duration'] % 60} sec")
        except Exception as e:
            st.error(f"Unable to read video details: {e}")
    if c2.button("Load authorized video", type="primary"):
        try:
            with st.spinner("Loading video..."):
                path, title = download_authorized_video(url.strip())
                st.session_state.video_path, st.session_state.video_name = path, title
                st.session_state.video_info = probe_video(path)
                st.session_state.slides, st.session_state.analysis_done = None, False
            st.success("Video loaded. Ready for automatic analysis.")
        except Exception as e:
            st.error(f"Could not retrieve this URL: {e}")
            st.caption("You can upload a video file that you are authorized to process.")

with tab2:
    uploaded = st.file_uploader("Upload a video file", type=["mp4", "mov", "mkv", "webm", "avi"])
    if uploaded and st.button("Use uploaded video", type="primary"):
        folder = tempfile.mkdtemp(prefix="lecture_source_")
        path = os.path.join(folder, "lecture" + (Path(uploaded.name).suffix or ".mp4"))
        with open(path, "wb") as f:
            f.write(uploaded.getbuffer())
        try:
            info = probe_video(path)
            st.session_state.video_path, st.session_state.video_name = path, Path(uploaded.name).stem
            st.session_state.video_info, st.session_state.slides = info, None
            st.session_state.analysis_done = False
            st.success("Video loaded. Ready for automatic analysis.")
        except Exception as e:
            st.error(str(e))

path = st.session_state.video_path
if path and os.path.exists(path):
    info = st.session_state.video_info or probe_video(path)
    st.divider()
    st.subheader("Video information")
    c1, c2, c3 = st.columns(3)
    c1.metric("Duration", f"{info['duration']/60:.1f} min")
    c2.metric("Resolution", f"{info['width']} × {info['height']}")
    c3.metric("Frame rate", f"{info['fps']:.1f} FPS")
    st.subheader("Automatic slide detection")
    st.write("No crop rectangle or sampling interval is required. The detector scans the full video, identifies scene changes, keeps representative frames and removes near-duplicates.")
    st.info("Low-memory clean-slide mode downsizes analysis frames to 1280 px wide and retains at most three sharp samples per slide. It can reduce a teacher moving in front of a projected slide. For a fixed webcam/PiP box, use the optional mask controls.")
    with st.expander("Advanced detection and cleanup settings"):
        st.caption("Waits for a slide transition to finish, ignores changing frames, then captures the sharpest stable frame.")
        sample_fps = st.select_slider("Analysis sampling rate", options=[1, 2, 3, 4], value=1,
                                      help="Higher rates can catch faster slide changes but increase processing time.")
        min_stable = st.slider("Wait after slide change before capture (seconds)", 1.0, 8.0, 2.0, 0.5)
        sensitivity = st.slider("Slide-change sensitivity", 5, 40, 18,
                                help="Lower values detect smaller changes; higher values ignore minor movement.")
        cleanup_mode = st.selectbox(
            "Teacher removal mode",
            ["Temporal clean-up (recommended)", "Best unobstructed frame only"],
            help="Temporal clean-up combines frames while a slide stays on screen. Best-frame mode chooses one sharp frame."
        )
        use_overlay_mask = st.checkbox("Mask a fixed webcam/PiP box", value=False)
        mc1, mc2 = st.columns(2)
        with mc1:
            mask_x = st.slider("Box left (%)", 0, 95, 72, 1, disabled=not use_overlay_mask)
            mask_y = st.slider("Box top (%)", 0, 95, 72, 1, disabled=not use_overlay_mask)
        with mc2:
            mask_w = st.slider("Box width (%)", 5, 60, 25, 1, disabled=not use_overlay_mask)
            mask_h = st.slider("Box height (%)", 5, 60, 25, 1, disabled=not use_overlay_mask)
        st.caption("The mask is for a fixed webcam box only. Inpainting estimates the background; text or diagrams hidden underneath may not be recoverable.")
    if st.button("🔍 Analyse lecture and extract slides", type="primary", use_container_width=True):
        bar = st.progress(0)
        status = st.empty()
        try:
            status.info("Scanning video frames and detecting slide changes...")
            st.session_state.slides = extract_slides(
                path, sample_fps=sample_fps, min_stable_seconds=min_stable,
                change_threshold=sensitivity,
                cleanup_mode=cleanup_mode,
                overlay_mask=(mask_x, mask_y, mask_w, mask_h) if use_overlay_mask else None,
                progress_callback=lambda p: bar.progress(p)
            )
            st.session_state.analysis_done = True
            status.success(f"Analysis complete: {len(st.session_state.slides)} unique slides detected.")
        except Exception as e:
            status.error(f"Analysis failed: {e}")

slides = st.session_state.slides
if slides:
    st.divider()
    st.subheader(f"Review detected slides · {len(slides)}")
    st.caption("Review the cleaned frames. A moving teacher can be reduced where different parts of the same slide are visible across frames. Content hidden for the entire slide cannot be recovered reliably.")
    cols = st.columns(3)
    remove = []
    for i, item in enumerate(slides):
        with cols[i % 3]:
            st.image(item["image"], caption=f"Slide {i+1} · {item['time']:.1f} sec", use_container_width=True)
            if st.checkbox("Exclude this slide", key=f"exclude_{i}"):
                remove.append(i)
    keep = [s for i, s in enumerate(slides) if i not in remove]
    st.write(f"**{len(keep)} slides will be exported.**")
    if keep:
        st.subheader("Download your presentation")
        st.caption("Original PPTX preserves the exact captured slide appearance. Editable PPTX includes OCR-recognized text as editable PowerPoint text elements; diagrams, photos and complex layouts remain image-based.")
        if not ocr_available():
            st.warning("OCR is not currently available. Install Tesseract OCR and the Python package to enable the editable-text PPTX.")
        a, b = st.columns(2)
        with a:
            st.download_button("⬇️ Original PowerPoint (.pptx)", make_pptx(keep),
                f"{st.session_state.video_name}_original.pptx",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                use_container_width=True)
            st.download_button("⬇️ PDF (.pdf)", make_pdf(keep),
                f"{st.session_state.video_name}_slides.pdf", "application/pdf",
                use_container_width=True)
        with b:
            if ocr_available():
                st.download_button("⬇️ Editable-text PowerPoint (.pptx)", make_editable_pptx(keep),
                    f"{st.session_state.video_name}_editable.pptx",
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    use_container_width=True)
            st.download_button("⬇️ All slide images (.zip)", make_slide_zip(keep),
                f"{st.session_state.video_name}_slide_images.zip", "application/zip",
                use_container_width=True)

st.divider()
st.caption("Runs locally on your Windows computer. Long videos require sufficient disk space and processing time. Extraction quality depends on video resolution, slide visibility and how frequently the teacher changes slides.")
