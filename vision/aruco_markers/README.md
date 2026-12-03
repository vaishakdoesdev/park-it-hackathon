# PARKIT — Printable ArUco Corner Markers

These four markers (`DICT_4X4_50`, IDs `0–3`) anchor the camera's perspective to a fixed top-down view of your miniature parking lot. Once placed, moving or bumping the camera will automatically re-align the view without breaking your parking slot calibration.

## Files in This Folder
- `marker_0.png` — **ID 0 (Top-Left)**
- `marker_1.png` — **ID 1 (Top-Right)**
- `marker_2.png` — **ID 2 (Bottom-Left)**
- `marker_3.png` — **ID 3 (Bottom-Right)**
- `aruco_markers_a4.pdf` — All 4 markers arranged on a single printable **A4** sheet with external labels.

## Printing Instructions
1. Print `aruco_markers_a4.pdf` at **100% scale (Actual Size / Do Not Scale)** on **matte white paper** (glossy paper causes overhead glare that hurts detection).
   - Alternatively, print `marker_0.png` through `marker_3.png` individually at equal sizes.
2. When cutting out each marker, **leave the white border (quiet zone) intact** around the black square. Do not cut right up to the black edge.
3. Keep the ID labels outside the white border or on the back so they never cover the marker pattern.

## Physical Placement on Your Parking Model
Stick the 4 markers flat on the surface around the **outer corners** of your 6 parking bays (outside the bays so toy cars never drive over or cover them):

```text
  [ ID 0: Top-Left ] -------------------- [ ID 1: Top-Right ]
          |                                       |
          |       6-Bay Miniature Parking Lot     |
          |                                       |
  [ ID 2: Bottom-Left ] -------------- [ ID 3: Bottom-Right ]
```

- Make sure all 4 markers are visible inside the camera frame at startup.
- Keep each marker upright (not rotated upside down relative to its label, though OpenCV handles rotation automatically).
