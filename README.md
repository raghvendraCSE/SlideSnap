# YouTube Lecture to PowerPoint

## Windows setup

Run these commands in PowerShell from this folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

If Python 3.11 is not installed, use an installed Python version with `py --list`.
Python 3.11 or 3.12 is recommended for broad package compatibility.

## Important module filename

Keep `app.py` and `slide_extractor.py` in the same folder. Do not rename
`slide_extractor.py` to `extractor.py`, because `app.py` imports `slide_extractor`.

## YouTube download note

The downloader selects an available video stream. Audio is not needed for
frame extraction. If yt-dlp reports that some YouTube formats are unavailable,
install a supported JavaScript runtime such as Deno and update yt-dlp:

```powershell
winget install DenoLand.Deno
python -m pip install -U "yt-dlp[default]"
```

Only process videos you own or are authorized to use. Follow YouTube's terms
and applicable copyright rules. This project does not bypass DRM or private
access controls.

## Features

- Automatic full-frame scene-change detection
- Near-duplicate slide removal
- Original image-based PPTX export
- OCR-assisted editable-text PPTX export (requires Tesseract OCR)
- PDF export and ZIP of extracted slide images

The editable-text PPTX retains the original slide image and adds OCR text
elements. It is not a full reconstruction of diagrams, photos, equations,
or complex slide layouts.


## Clean-slide extraction

This version adds temporal clean-up for a teacher moving in front of a projected slide, plus an optional fixed webcam/PiP mask with inpainting.

Limitations: temporal median can recover many areas if the teacher moves and the slide is visible in other sampled frames. A fixed webcam box or body that hides the same text/diagram throughout a slide cannot be reconstructed accurately from that video alone. Inpainting estimates nearby pixels; inspect every preview before exporting. Choose "Best unobstructed frame only" if temporal blending causes ghosting on animated slides.


## Memory optimization
The detector now downsizes frames to a maximum width of 1600 pixels and retains at most five sharp samples per slide scene, releasing temporary arrays between scenes. This reduces peak RAM use on long/high-resolution videos. Extracted slides use this analysis resolution.


### Low-memory settings
The detector analyses frames at a maximum width of 1280 pixels and keeps no more than three representative frames per scene. Start with Analysis sampling rate = 1 FPS on laptops with 16 GB RAM.


## Capture after slide changes
The detector waits for a visual transition to settle, ignores transition frames, and selects the sharpest frame from the stable period. It retains only a few resized frames in memory. Large movements across the whole image can still trigger extra transitions; a fixed screen crop is a possible next enhancement.
