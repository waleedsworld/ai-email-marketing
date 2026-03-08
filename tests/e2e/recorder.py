"""
VideoRecorder — Background screenshot capture, title cards, and MP4 compilation.
=================================================================================
Captures the browser at a configurable FPS, injects bounding-box highlights
and action labels, generates title-card frames, and compiles everything into
a single H.264 MP4 via ffmpeg (with OpenCV fallback).

Usage:
    recorder = VideoRecorder(driver, fps=4, window_size=(1440, 900))
    recorder.start()
    # ... tests run ...
    recorder.stop()
    recorder.compile("tests/recordings/e2e_test.mp4")
"""

import io
import os
import shutil
import tempfile
import threading
import time
from datetime import datetime
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement

RECORDINGS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "recordings"
)


class VideoRecorder:
    """Background screenshot capture + MP4 compilation."""

    def __init__(
        self,
        driver: WebDriver,
        fps: int = 4,
        window_size: Tuple[int, int] = (1440, 900),
    ):
        self.driver = driver
        self.fps = fps
        self.width, self.height = window_size
        self.frames: list[np.ndarray] = []
        self.recording = False
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

        # Try to set browser window to desired size
        try:
            driver.set_window_size(self.width, self.height)
        except Exception:
            pass

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Start / Stop
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def start(self):
        """Start the background capture thread."""
        if self.recording:
            return
        self.recording = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        print(f"🎬 Recording started (FPS={self.fps}, {self.width}×{self.height})")

    def stop(self):
        """Stop the background capture thread."""
        self.recording = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None
        print(f"⏹  Recording stopped ({len(self.frames)} frames captured)")

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Background Capture Loop
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def _capture_loop(self):
        """Capture screenshots at the configured FPS."""
        interval = 1.0 / self.fps
        while self.recording:
            frame = self._grab_frame()
            if frame is not None:
                with self._lock:
                    self.frames.append(frame)
            time.sleep(interval)

    def _grab_frame(self) -> Optional[np.ndarray]:
        """Take a browser screenshot and convert to a BGR numpy array."""
        try:
            png_data = self.driver.get_screenshot_as_png()
            img = Image.open(io.BytesIO(png_data)).convert("RGB")
            img = img.resize((self.width, self.height), Image.LANCZOS)
            arr = np.array(img)
            return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        except Exception:
            return None

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Element Highlighting (Bounding Box + Label)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def highlight_element(self, element: WebElement, action_text: str = ""):
        """Inject a bounding-box overlay + action label over an element."""
        try:
            label_js = action_text.replace("'", "\\'").replace('"', '\\"')
            self.driver.execute_script("""
                (function() {
                    // Remove any existing highlight
                    var old = document.getElementById('__sel_highlight');
                    if (old) old.remove();
                    var oldLbl = document.getElementById('__sel_label');
                    if (oldLbl) oldLbl.remove();

                    var el = arguments[0];
                    var label = arguments[1];

                    // Scroll element into view
                    el.scrollIntoView({behavior: 'instant', block: 'nearest'});

                    var rect = el.getBoundingClientRect();

                    // Bounding box overlay
                    var box = document.createElement('div');
                    box.id = '__sel_highlight';
                    box.style.cssText = [
                        'position: fixed',
                        'top: ' + (rect.top - 3) + 'px',
                        'left: ' + (rect.left - 3) + 'px',
                        'width: ' + (rect.width + 6) + 'px',
                        'height: ' + (rect.height + 6) + 'px',
                        'border: 3px solid #FF3366',
                        'border-radius: 6px',
                        'background: rgba(255,51,102,0.08)',
                        'box-shadow: 0 0 12px rgba(255,51,102,0.4)',
                        'z-index: 2147483647',
                        'pointer-events: none',
                        'transition: all 0.15s ease'
                    ].join('; ');
                    document.body.appendChild(box);

                    // Action label
                    if (label) {
                        var lbl = document.createElement('div');
                        lbl.id = '__sel_label';
                        var labelTop = rect.top - 28;
                        if (labelTop < 5) labelTop = rect.bottom + 5;
                        lbl.style.cssText = [
                            'position: fixed',
                            'top: ' + labelTop + 'px',
                            'left: ' + rect.left + 'px',
                            'background: #FF3366',
                            'color: #fff',
                            'font-size: 12px',
                            'font-weight: 600',
                            'font-family: system-ui, -apple-system, sans-serif',
                            'padding: 3px 10px',
                            'border-radius: 4px',
                            'z-index: 2147483647',
                            'pointer-events: none',
                            'white-space: nowrap',
                            'box-shadow: 0 2px 8px rgba(0,0,0,0.15)'
                        ].join('; ');
                        lbl.textContent = label;
                        document.body.appendChild(lbl);
                    }
                })();
            """, element, label_js)
        except Exception:
            pass

    def remove_highlight(self):
        """Remove the bounding-box overlay and action label."""
        try:
            self.driver.execute_script("""
                var box = document.getElementById('__sel_highlight');
                if (box) box.remove();
                var lbl = document.getElementById('__sel_label');
                if (lbl) lbl.remove();
            """)
        except Exception:
            pass

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Navigation Banner
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def show_navigation_banner(self, path: str):
        """Inject a pink banner at the top showing the navigation target."""
        try:
            self.driver.execute_script("""
                (function() {
                    var old = document.getElementById('__sel_nav_banner');
                    if (old) old.remove();

                    var banner = document.createElement('div');
                    banner.id = '__sel_nav_banner';
                    banner.style.cssText = [
                        'position: fixed',
                        'top: 10px',
                        'left: 50%',
                        'transform: translateX(-50%)',
                        'background: #FF3366',
                        'color: #fff',
                        'font-size: 14px',
                        'font-weight: 600',
                        'font-family: system-ui, -apple-system, sans-serif',
                        'padding: 8px 20px',
                        'border-radius: 8px',
                        'z-index: 2147483647',
                        'pointer-events: none',
                        'box-shadow: 0 4px 16px rgba(255,51,102,0.3)',
                        'white-space: nowrap'
                    ].join('; ');
                    banner.textContent = 'Navigating to ' + arguments[0];
                    document.body.appendChild(banner);
                })();
            """, path)
        except Exception:
            pass

    def remove_navigation_banner(self):
        """Remove the navigation banner."""
        try:
            self.driver.execute_script("""
                var b = document.getElementById('__sel_nav_banner');
                if (b) b.remove();
            """)
        except Exception:
            pass

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  API Status Overlay (for non-visual operations)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def add_overlay_text(self, message: str, color: str = "#3B82F6"):
        """Inject a status overlay for API/background operations."""
        try:
            safe_msg = message.replace("'", "\\'").replace('"', '\\"')
            safe_color = color.replace("'", "\\'")
            self.driver.execute_script("""
                (function() {
                    var old = document.getElementById('__sel_api_overlay');
                    if (old) old.remove();

                    var overlay = document.createElement('div');
                    overlay.id = '__sel_api_overlay';
                    overlay.style.cssText = [
                        'position: fixed',
                        'bottom: 20px',
                        'right: 20px',
                        'background: ' + arguments[1],
                        'color: #fff',
                        'font-size: 13px',
                        'font-weight: 500',
                        'font-family: system-ui, -apple-system, sans-serif',
                        'padding: 10px 18px',
                        'border-radius: 8px',
                        'z-index: 2147483647',
                        'pointer-events: none',
                        'box-shadow: 0 4px 16px rgba(0,0,0,0.2)',
                        'max-width: 400px'
                    ].join('; ');
                    overlay.textContent = arguments[0];
                    document.body.appendChild(overlay);
                })();
            """, safe_msg, safe_color)
        except Exception:
            pass

    def remove_overlay_text(self):
        """Remove the API status overlay."""
        try:
            self.driver.execute_script("""
                var o = document.getElementById('__sel_api_overlay');
                if (o) o.remove();
            """)
        except Exception:
            pass

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Title Cards (Black Screens Between Phases)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def title_card(self, title: str, subtitle: str = "", duration: float = 5):
        """Generate title card frames and append to the frame buffer."""
        frame = self._make_title_frame(title, subtitle)
        num_frames = int(duration * self.fps)
        with self._lock:
            for _ in range(num_frames):
                self.frames.append(frame.copy())
        print(f"🎬 Title card: \"{title}\" ({duration}s, {num_frames} frames)")

    def _make_title_frame(self, title: str, subtitle: str = "") -> np.ndarray:
        """Render a title card as a PIL image → numpy BGR array."""
        img = Image.new("RGB", (self.width, self.height), (10, 10, 15))
        draw = ImageDraw.Draw(img)

        # Resolve fonts
        title_font = self._get_font(48)
        subtitle_font = self._get_font(28)
        small_font = self._get_font(18)

        # Title — centered
        title_bbox = draw.textbbox((0, 0), title, font=title_font)
        title_w = title_bbox[2] - title_bbox[0]
        title_x = (self.width - title_w) // 2
        title_y = self.height // 2 - 60
        draw.text((title_x, title_y), title, fill=(255, 255, 255), font=title_font)

        # Decorative pink line under title
        line_y = title_y + 65
        line_half = min(title_w // 2 + 30, 300)
        center_x = self.width // 2
        draw.line(
            [(center_x - line_half, line_y), (center_x + line_half, line_y)],
            fill=(255, 51, 102),
            width=3,
        )

        # Subtitle — centered below line
        if subtitle:
            sub_bbox = draw.textbbox((0, 0), subtitle, font=subtitle_font)
            sub_w = sub_bbox[2] - sub_bbox[0]
            sub_x = (self.width - sub_w) // 2
            draw.text(
                (sub_x, line_y + 20), subtitle, fill=(160, 170, 190), font=subtitle_font
            )

        # Timestamp — bottom right
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        draw.text(
            (self.width - 250, self.height - 40),
            ts,
            fill=(100, 110, 120),
            font=small_font,
        )

        # Branding — bottom left
        draw.text(
            (30, self.height - 40),
            "AI Based Email Marketing — E2E Test Suite",
            fill=(100, 110, 120),
            font=small_font,
        )

        arr = np.array(img)
        return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)

    def _get_font(self, size: int) -> ImageFont.FreeTypeFont:
        """Try system fonts in order, fall back to Pillow default."""
        font_candidates = [
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/SFNSMono.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:\\Windows\\Fonts\\arial.ttf",
        ]
        for path in font_candidates:
            if os.path.exists(path):
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    continue
        return ImageFont.load_default()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  Video Compilation
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def compile(self, output_path: Optional[str] = None) -> Optional[str]:
        """Compile all captured frames into an MP4 video."""
        if not self.frames:
            print("⚠️  No frames to compile.")
            return None

        # Auto-generate filename
        if output_path is None:
            os.makedirs(RECORDINGS_DIR, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(RECORDINGS_DIR, f"e2e_test_{ts}.mp4")

        # Ensure output directory exists
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        total = len(self.frames)
        h, w = self.frames[0].shape[:2]
        duration_s = total / self.fps

        print(f"🎬 Compiling video: {total} frames @ {self.fps} FPS ≈ {duration_s:.0f}s")

        # Strategy 1: ffmpeg (preferred)
        ffmpeg_path = shutil.which("ffmpeg")
        if ffmpeg_path:
            result = self._compile_ffmpeg(output_path, w, h, total)
            if result:
                return result

        # Strategy 2: OpenCV fallback
        return self._compile_opencv(output_path, w, h, total)

    def _compile_ffmpeg(
        self, output_path: str, w: int, h: int, total: int
    ) -> Optional[str]:
        """Compile via ffmpeg (writes frames as PNGs to a temp dir)."""
        import subprocess

        tmpdir = tempfile.mkdtemp(prefix="e2e_frames_")
        try:
            print(f"   Writing {total} frames to temp dir...")
            for i, frame in enumerate(self.frames):
                if i == total // 2:
                    print(f"   50% frames written")
                path = os.path.join(tmpdir, f"frame_{i:06d}.png")
                cv2.imwrite(path, frame)
            print(f"   100% frames written")

            print("   Running ffmpeg...")
            cmd = [
                "ffmpeg", "-y",
                "-framerate", str(self.fps),
                "-i", os.path.join(tmpdir, "frame_%06d.png"),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                output_path,
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )
            if result.returncode == 0 and os.path.exists(output_path):
                size_mb = os.path.getsize(output_path) / (1024 * 1024)
                duration_s = total / self.fps
                print(
                    f"✅ Video saved (ffmpeg H.264): {output_path} "
                    f"({size_mb:.1f} MB, {duration_s:.0f}s)"
                )
                return output_path
            else:
                print(f"⚠️  ffmpeg failed: {result.stderr[:200]}")
                return None
        except Exception as e:
            print(f"⚠️  ffmpeg error: {e}")
            return None
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _compile_opencv(
        self, output_path: str, w: int, h: int, total: int
    ) -> Optional[str]:
        """Compile via OpenCV VideoWriter (fallback)."""
        # Try codecs in order
        codecs = [
            ("avc1", ".mp4"),
            ("MJPG", ".avi"),
        ]
        for codec, ext in codecs:
            try:
                out_path = output_path
                if not out_path.endswith(ext):
                    out_path = output_path.rsplit(".", 1)[0] + ext

                fourcc = cv2.VideoWriter_fourcc(*codec)
                writer = cv2.VideoWriter(out_path, fourcc, self.fps, (w, h))

                if not writer.isOpened():
                    continue

                for i, frame in enumerate(self.frames):
                    writer.write(frame)
                writer.release()

                if os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
                    size_mb = os.path.getsize(out_path) / (1024 * 1024)
                    duration_s = total / self.fps
                    print(
                        f"✅ Video saved (OpenCV {codec}): {out_path} "
                        f"({size_mb:.1f} MB, {duration_s:.0f}s)"
                    )
                    return out_path
            except Exception:
                continue

        print("❌ Video compilation failed with all strategies.")
        return None

