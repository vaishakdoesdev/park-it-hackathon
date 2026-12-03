"""
aruco_calibrator.py - ArUco Marker-Based Camera Perspective Correction for PARKIT.

Provides:
  - Printable ArUco marker PNG generation (DICT_4X4_50, IDs 0..3) and A4 PDF layout.
  - ArucoPerspectiveCorrector:
      * Detects the 4 corner markers (0: TL, 1: TR, 2: BL, 3: BR).
      * Computes a homography to a configurable top-down output resolution.
      * Caches and reuses the last valid homography when markers are temporarily occluded.
      * Avoids unnecessary recalculation when marker positions are stable.
      * Handles startup with missing markers and invalid frames gracefully.
"""

import copy
import json
import logging
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

logger = logging.getLogger("parkit.aruco")

DEFAULT_ARUCO_CONFIG_PATH = Path(__file__).resolve().parent / "aruco_config.json"
DEFAULT_ARUCO_MARKERS_DIR = Path(__file__).resolve().parent / "aruco_markers"

# Marker ID -> role mapping
MARKER_ROLES: Dict[int, str] = {
    0: "Top-Left",
    1: "Top-Right",
    2: "Bottom-Left",
    3: "Bottom-Right",
}

DEFAULT_ARUCO_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "dictionary": "DICT_4X4_50",
    "marker_ids": [0, 1, 2, 3],
    "output_width": 1280,
    "output_height": 720,
    "dest_margin_px": 40,
    "recompute_threshold_px": 2.5,
}


# ---------------------------------------------------------------------------
# Configuration Management
# ---------------------------------------------------------------------------

def load_aruco_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Load ArUco perspective correction settings from JSON, creating defaults if missing."""
    path = Path(config_path) if config_path else DEFAULT_ARUCO_CONFIG_PATH
    config = copy.deepcopy(DEFAULT_ARUCO_CONFIG)

    if not path.is_file():
        save_aruco_config(config, path)
        return config

    try:
        with open(path, "r", encoding="utf-8") as f:
            user_cfg = json.load(f)
            if isinstance(user_cfg, dict):
                config.update(user_cfg)
    except Exception as exc:
        logger.warning("Failed to read ArUco config '%s': %s. Using defaults.", path, exc)

    return config


def save_aruco_config(config: Dict[str, Any], config_path: Optional[Union[str, Path]] = None) -> bool:
    """Save ArUco perspective correction settings to JSON."""
    path = Path(config_path) if config_path else DEFAULT_ARUCO_CONFIG_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
        return True
    except Exception as exc:
        logger.error("Failed to save ArUco config '%s': %s", path, exc)
        return False


# ---------------------------------------------------------------------------
# OpenCV ArUco Compatibility Helpers
# ---------------------------------------------------------------------------

def _get_aruco_dictionary(dict_name: str = "DICT_4X4_50"):
    """Return the OpenCV predefined ArUco dictionary."""
    dict_const = getattr(cv2.aruco, dict_name, cv2.aruco.DICT_4X4_50)
    return cv2.aruco.getPredefinedDictionary(dict_const)


def _create_detector(aruco_dict):
    """Create an ArUcoDetector (OpenCV 4.7+/5.x) or return None for legacy fallback."""
    if hasattr(cv2.aruco, "ArucoDetector"):
        params = cv2.aruco.DetectorParameters()
        return cv2.aruco.ArucoDetector(aruco_dict, params)
    return None


def _detect_markers(gray_or_bgr: np.ndarray, aruco_dict, detector=None):
    """Detect ArUco markers across OpenCV 4.x and 5.x APIs."""
    if detector is not None:
        return detector.detectMarkers(gray_or_bgr)
    params = cv2.aruco.DetectorParameters_create()
    return cv2.aruco.detectMarkers(gray_or_bgr, aruco_dict, parameters=params)


def _generate_marker_image(aruco_dict, marker_id: int, side_px: int) -> np.ndarray:
    """Generate a single ArUco marker image (grayscale uint8)."""
    if hasattr(cv2.aruco, "generateImageMarker"):
        return cv2.aruco.generateImageMarker(aruco_dict, marker_id, side_px)
    return cv2.aruco.drawMarker(aruco_dict, marker_id, side_px)


# ---------------------------------------------------------------------------
# Printable Marker & A4 PDF Generation
# ---------------------------------------------------------------------------

def _write_rgb_image_as_a4_pdf(rgb_image: np.ndarray, pdf_path: Path) -> None:
    """
    Write an RGB numpy image to a valid single-page A4 PDF (595 x 842 pt)
    using only standard library zlib (no Pillow/reportlab required).
    """
    h, w, _ = rgb_image.shape
    raw_bytes = rgb_image.tobytes()
    compressed = zlib.compress(raw_bytes, level=6)

    # A4 dimensions in PDF points (72 dpi): 595 x 842
    page_w, page_h = 595.0, 842.0

    objects: List[bytes] = []
    # 1: Catalog
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    # 2: Pages
    objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    # 3: Page
    objects.append(
        f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w:.0f} {page_h:.0f}] "
        f"/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>\nendobj\n".encode("ascii")
    )
    # 4: Image XObject
    img_header = (
        f"4 0 obj\n<< /Type /XObject /Subtype /Image /Width {w} /Height {h} "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode "
        f"/Length {len(compressed)} >>\nstream\n"
    ).encode("ascii")
    objects.append(img_header + compressed + b"\nendstream\nendobj\n")

    # 5: Content stream (draw image across full A4 page)
    content = f"q\n{page_w:.2f} 0 0 {page_h:.2f} 0 0 cm\n/Im0 Do\nQ\n".encode("ascii")
    objects.append(
        f"5 0 obj\n<< /Length {len(content)} >>\nstream\n".encode("ascii")
        + content
        + b"\nendstream\nendobj\n"
    )

    pdf_bytes = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: List[int] = [0]
    for obj in objects:
        offsets.append(len(pdf_bytes))
        pdf_bytes.extend(obj)

    xref_offset = len(pdf_bytes)
    pdf_bytes.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf_bytes.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_bytes.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf_bytes.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with open(pdf_path, "wb") as f:
        f.write(pdf_bytes)


def generate_aruco_markers(
    output_dir: Optional[Union[str, Path]] = None,
    marker_size_px: int = 600,
    border_px: int = 100,
    dict_name: str = "DICT_4X4_50",
    generate_pdf: bool = True,
) -> Dict[str, Any]:
    """
    Generate printable high-resolution PNG files for marker IDs 0..3
    and an optional A4 printable PDF with clear external labels.
    """
    out_dir = Path(output_dir) if output_dir else DEFAULT_ARUCO_MARKERS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    aruco_dict = _get_aruco_dictionary(dict_name)
    saved_pngs: List[str] = []

    for mid in (0, 1, 2, 3):
        raw_marker = _generate_marker_image(aruco_dict, mid, marker_size_px)
        # Add generous white quiet-zone border for reliable detection
        padded = cv2.copyMakeBorder(
            raw_marker,
            border_px,
            border_px,
            border_px,
            border_px,
            cv2.BORDER_CONSTANT,
            value=255,
        )
        png_path = out_dir / f"marker_{mid}.png"
        cv2.imwrite(str(png_path), padded)
        saved_pngs.append(str(png_path))

    pdf_path_str: Optional[str] = None
    if generate_pdf:
        # 150 DPI A4 canvas: 1240 x 1754 px
        a4_w, a4_h = 1240, 1754
        canvas = np.full((a4_h, a4_w, 3), 255, dtype=np.uint8)

        # Title header at top
        cv2.putText(
            canvas,
            "PARKIT - Printable ArUco Corner Markers (DICT_4X4_50)",
            (70, 95),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.05,
            (20, 20, 20),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            "Cut along outer dashed guides. Keep white border intact around each marker.",
            (70, 140),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (80, 80, 80),
            1,
            cv2.LINE_AA,
        )

        # 2x2 layout cells
        cell_centers = [
            (0, 340, 520),   # ID 0: Top-Left
            (1, 900, 520),   # ID 1: Top-Right
            (2, 340, 1180),  # ID 2: Bottom-Left
            (3, 900, 1180),  # ID 3: Bottom-Right
        ]
        pdf_marker_px = 340
        pdf_quiet_px = 55

        for mid, cx, cy in cell_centers:
            raw = _generate_marker_image(aruco_dict, mid, pdf_marker_px)
            padded = cv2.copyMakeBorder(
                raw,
                pdf_quiet_px,
                pdf_quiet_px,
                pdf_quiet_px,
                pdf_quiet_px,
                cv2.BORDER_CONSTANT,
                value=255,
            )
            padded_bgr = cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR)
            ph, pw = padded_bgr.shape[:2]

            x1 = cx - pw // 2
            y1 = cy - ph // 2
            canvas[y1 : y1 + ph, x1 : x1 + pw] = padded_bgr

            # Thin light-gray cut guide outside the white quiet zone
            cv2.rectangle(canvas, (x1 - 2, y1 - 2), (x1 + pw + 2, y1 + ph + 2), (180, 180, 180), 1)

            # Label strictly outside the marker & quiet zone
            role = MARKER_ROLES.get(mid, "")
            label = f"ID {mid}  ({role})"
            cv2.putText(
                canvas,
                label,
                (x1 + 35, y1 + ph + 45),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (15, 15, 15),
                2,
                cv2.LINE_AA,
            )

        pdf_file = out_dir / "aruco_markers_a4.pdf"
        rgb_canvas = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        _write_rgb_image_as_a4_pdf(rgb_canvas, pdf_file)
        pdf_path_str = str(pdf_file)

    return {
        "output_dir": str(out_dir),
        "png_files": saved_pngs,
        "pdf_file": pdf_path_str,
    }


# ---------------------------------------------------------------------------
# Runtime Perspective Correction
# ---------------------------------------------------------------------------

class ArucoPerspectiveCorrector:
    """
    Maintains camera-to-top-down perspective correction using 4 ArUco corner markers.

    Marker ID mapping:
      0 -> Top-Left
      1 -> Top-Right
      2 -> Bottom-Left
      3 -> Bottom-Right
    """

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        config_path: Optional[Union[str, Path]] = None,
    ) -> None:
        cfg = copy.deepcopy(config) if config is not None else load_aruco_config(config_path)

        self.enabled: bool = bool(cfg.get("enabled", True))
        self.dict_name: str = str(cfg.get("dictionary", "DICT_4X4_50"))
        self.marker_ids: List[int] = [int(i) for i in cfg.get("marker_ids", [0, 1, 2, 3])]
        self.output_width: int = int(cfg.get("output_width", 1280))
        self.output_height: int = int(cfg.get("output_height", 720))
        self.dest_margin_px: int = int(cfg.get("dest_margin_px", 40))
        self.recompute_threshold_px: float = float(cfg.get("recompute_threshold_px", 2.5))

        self._aruco_dict = _get_aruco_dictionary(self.dict_name)
        self._detector = _create_detector(self._aruco_dict)

        self._last_homography: Optional[np.ndarray] = None
        self._last_src_pts: Optional[np.ndarray] = None

        # Destination points corresponding to outer corners of IDs 0, 1, 2, 3
        m = self.dest_margin_px
        w = self.output_width
        h = self.output_height
        self._dst_pts = np.array(
            [
                [m, m],          # ID 0 (Top-Left)
                [w - m, m],      # ID 1 (Top-Right)
                [m, h - m],      # ID 2 (Bottom-Left)
                [w - m, h - m],  # ID 3 (Bottom-Right)
            ],
            dtype=np.float32,
        )

    @property
    def has_homography(self) -> bool:
        """Return True if a valid homography has been computed and cached."""
        return self._last_homography is not None

    def reset(self) -> None:
        """Clear cached homography state."""
        self._last_homography = None
        self._last_src_pts = None

    def _extract_reference_points(
        self, corners: Any, ids: Any
    ) -> Tuple[Optional[np.ndarray], List[int]]:
        """
        Validate detected marker IDs and extract the 4 outer corner points
        in order [ID 0, ID 1, ID 2, ID 3].

        OpenCV orders each marker's 4 corners as [top-left, top-right, bottom-right, bottom-left].
        We pick:
          - ID 0 -> corner[0] (top-left of TL marker)
          - ID 1 -> corner[1] (top-right of TR marker)
          - ID 2 -> corner[3] (bottom-left of BL marker)
          - ID 3 -> corner[2] (bottom-right of BR marker)
        """
        if ids is None or corners is None or len(ids) == 0:
            return None, []

        flat_ids = [int(x) for x in ids.flatten()]
        corner_map: Dict[int, np.ndarray] = {}

        for idx, mid in enumerate(flat_ids):
            if mid in self.marker_ids and mid not in corner_map:
                pts = np.asarray(corners[idx], dtype=np.float32).reshape(4, 2)
                corner_map[mid] = pts

        detected_valid = sorted(corner_map.keys())
        if len(detected_valid) < len(self.marker_ids):
            return None, detected_valid

        # Ensure all 4 required IDs are present
        if not all(req_id in corner_map for req_id in self.marker_ids):
            return None, detected_valid

        tl_id, tr_id, bl_id, br_id = self.marker_ids[:4]
        src_pts = np.array(
            [
                corner_map[tl_id][0],  # outer top-left
                corner_map[tr_id][1],  # outer top-right
                corner_map[bl_id][3],  # outer bottom-left
                corner_map[br_id][2],  # outer bottom-right
            ],
            dtype=np.float32,
        )
        return src_pts, detected_valid

    def process_frame(self, frame: Optional[np.ndarray]) -> Tuple[Optional[np.ndarray], Dict[str, Any]]:
        """
        Detect ArUco markers, update homography if all 4 markers are visible and moved,
        and warp the frame into the aligned top-down coordinate space.

        If < 4 markers are visible:
          - Reuses last valid homography if available.
          - Returns original frame unchanged during startup before first lock.
        """
        info: Dict[str, Any] = {
            "enabled": self.enabled,
            "warped": False,
            "homography_ready": self.has_homography,
            "detected_ids": [],
            "missing_ids": list(self.marker_ids),
            "reused_cached": False,
        }

        if not self.enabled:
            return frame, info

        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return frame, info

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
        corners, ids, _ = _detect_markers(gray, self._aruco_dict, self._detector)

        src_pts, detected_valid = self._extract_reference_points(corners, ids)
        info["detected_ids"] = detected_valid
        info["missing_ids"] = [mid for mid in self.marker_ids if mid not in detected_valid]

        if src_pts is not None:
            should_recompute = True
            if self._last_src_pts is not None and self._last_homography is not None:
                max_shift = float(np.max(np.linalg.norm(src_pts - self._last_src_pts, axis=1)))
                if max_shift < self.recompute_threshold_px:
                    should_recompute = False

            if should_recompute:
                H, _ = cv2.findHomography(src_pts, self._dst_pts, method=0)
                if H is not None:
                    self._last_homography = H
                    self._last_src_pts = src_pts.copy()
        elif self._last_homography is not None:
            info["reused_cached"] = True

        if self._last_homography is not None:
            warped = cv2.warpPerspective(
                frame,
                self._last_homography,
                (self.output_width, self.output_height),
            )
            info["warped"] = True
            info["homography_ready"] = True
            return warped, info

        return frame, info
