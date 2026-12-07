# 🎓 SlideSnap – YouTube Lecture to PowerPoint

**Turn lecture videos into PowerPoint presentations automatically.**

SlideSnap is a Python-based application that detects presentation slides in YouTube lecture videos or uploaded video files. It identifies slide changes, waits for transitions to settle, captures clear frames, removes near-duplicate slides, and exports the results into PowerPoint, PDF, and image formats.

## ✨ Features

- **YouTube Video Support:** Load lecture videos using a YouTube URL.
- **Local Video Upload:** Supports MP4, MOV, MKV, WEBM, and AVI.
- **Automatic Slide Detection:** Detects changes in presentation slides.
- **Stable Frame Capture:** Waits for slide transitions to finish before capturing.
- **Sharp Frame Selection:** Selects representative frames from stable slides.
- **Duplicate Removal:** Identifies and removes near-identical slides.
- **Teacher Removal Assistance:** Uses temporal clean-up to reduce the effect of a moving teacher.
- **Webcam/PiP Masking:** Optionally masks a fixed webcam overlay.
- **Memory Optimization:** Resizes frames and limits the number of retained samples.
- **Slide Preview:** Review and exclude unwanted slides before exporting.
- 
## Live Demo
https://slidesnap-odfkjvuf3mp47xqhze7xvt.streamlit.app/

## 📥 Export Formats

| Format | Description |
|---|---|
| Original PPTX | Captured slides inserted as PowerPoint images |
| Editable-text PPTX | Original images with OCR-recognized editable text elements |
| PDF | All extracted slides in a PDF document |
| ZIP | Individual extracted slide images |

## 🛠️ Technology Stack

- **Python** – Core programming language
- **Streamlit** – Web-based user interface
- **OpenCV** – Video processing and frame extraction
- **NumPy** – Image and numerical processing
- **Pillow** – Image manipulation
- **ImageHash** – Duplicate slide detection
- **yt-dlp** – Authorized YouTube video retrieval
- **python-pptx** – PowerPoint generation
- **ReportLab** – PDF generation
- **Tesseract OCR / Pytesseract** – Text recognition

## 🚀 Installation

### Prerequisites

- Windows 10 or Windows 11
- Python 3.11 or 3.12 recommended
- Git
- Internet connection for YouTube video retrieval

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/SlideSnap.git
```

### 2. Open the project folder

```bash
cd SlideSnap
```

### 3. Create a virtual environment

```powershell
py -3.11 -m venv .venv
```

### 4. Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution for the current session, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 6. Run the application

```bash
streamlit run app.py
```

The application will open in your browser, usually at:

```text
http://localhost:8501
```

## 📖 How to Use

1. Open SlideSnap in your browser.
2. Paste a YouTube lecture URL or upload a local video.
3. Load the video.
4. Adjust the slide detection settings if necessary.
5. Click **Analyse lecture and extract slides**.
6. Wait for the application to detect the slides.
7. Preview the extracted slides.
8. Exclude unwanted slides.
9. Download your PowerPoint, PDF, or slide images.

## ⚙️ Detection Settings

SlideSnap provides adjustable settings for improving extraction quality.

| Setting | Purpose |
|---|---|
| Analysis sampling rate | Controls how frequently video frames are analysed |
| Wait after slide change | Allows the new slide to settle before capture |
| Slide-change sensitivity | Controls how easily a visual change is detected |
| Teacher removal mode | Selects temporal clean-up or the best unobstructed frame |
| Webcam/PiP masking | Masks a fixed webcam overlay |

### Recommended low-memory settings

For laptops with 16 GB RAM:

- Analysis sampling rate: 1 FPS
- Wait after slide change: 2 seconds
- Use the default low-memory processing
- Enable PiP masking only when required

## 🧠 How It Works

```text
YouTube URL / Local Video
          |
          v
     Load Video
          |
          v
   Analyse Video Frames
          |
          v
   Detect Slide Changes
          |
          v
 Wait for Slide to Settle
          |
          v
 Select Sharp Representative Frame
          |
          v
 Remove Near-Duplicates
          |
          v
     Preview Slides
          |
          v
 Export PPTX / PDF / ZIP
```

## ⚠️ Limitations

- A teacher permanently covering text or diagrams cannot be accurately removed from the original video.
- Inpainting estimates hidden areas; it cannot guarantee recovery of missing content.
- Temporal clean-up works best when the teacher moves and different parts of the slide become visible in other frames.
- Animated slides and frequent transitions may require adjusted detection settings.
- Editable-text PowerPoint uses OCR and does not fully reconstruct complex diagrams, equations, images, or layouts.
- Video processing time depends on video duration, resolution, and computer performance.

## ⚖️ Copyright and Responsible Use

Only process videos that you own or are authorized to use.

Users are responsible for complying with YouTube's Terms of Service and applicable copyright laws. SlideSnap does not bypass DRM or private-access restrictions.

## 🤝 Contributing

Contributions, bug reports, feature requests, and suggestions are welcome.

1. Fork this repository.
2. Create a new branch.
3. Make your changes.
4. Submit a pull request.

## 🔮 Future Improvements

- More accurate slide-region detection
- Better teacher and object removal
- Improved transition and animation detection
- OCR-based slide text extraction
- Improved slide quality and resolution
- More export customization options

## 👨‍💻 Author

**YOUR NAME**

GitHub: [YOUR_GITHUB_PROFILE](https://github.com/YOUR_USERNAME)

---

⭐ If you find SlideSnap useful, consider giving the repository a star!

**Built with Python ❤️**
