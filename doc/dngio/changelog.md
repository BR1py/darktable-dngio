# DNGIO changelog

Changes to this fork, based on darktable 5.6.2. See the
[feature overview](features.md) for usage and supported formats.

## 5.6.2-dngio.4 — published

- Added Windows build support for DNGIO with MSYS2 UCRT64. The Adobe DNG SDK
  now uses Windows platform definitions and MinGW's existing pthread library.
  Linux keeps its existing platform definitions and threading implementation.
- Bundled the SDL3 runtime needed by Windows SDL2 compatibility builds, fixing
  GUI startup when MSYS2 is absent from `PATH`. Windows installers also include
  the DNG license records and third-party notices.
- Updated the bundled LibRaw revision and matching integration patch to preserve
  both Bayer green slots when packing pixels after Adobe SDK Stage 2 processing.
- Added a raw import/export workflow diagram and explanation to the feature
  overview, with the editable draw.io source.
- Fixed Windows CLI output paths containing native backslashes and DNG
  transcoding with Unicode input/output filenames. Added output-path regression
  coverage for filenames, directories, relative paths and export templates.
- Updated the application version to `5.6.2-dngio.4`.

Validation of the portability changes: Windows builds with DNGIO enabled and
disabled passed. Using an Olympus raw file, all nine supported DNG target-version
and compression combinations passed export and re-import; the six uncompressed
and lossless combinations preserved raw samples exactly. The installed Windows
CLI also rendered a DNG without MSYS2 on `PATH`. Linux builds passed with DNGIO
enabled and disabled, including all 14 enabled tests and both disabled tests.
The standalone SDK Stage 2 bridge check also confirmed that both Bayer green
planes survive half-size packing of a lossy mosaic JPEG XL DNG.
Final packaged validation on 2026-12-03: the Linux AppImage passed all 17 CLI
and GUI checks. The rebuilt Windows installer passed all nine export/re-import
combinations, six exact raw-sample round trips, native-path and Unicode checks,
two GUI catalog/filmstrip regressions, and silent installation/uninstall.
Uninstall removed the application and registration and preserved exported files.
Earlier Windows packages also passed the interactive installer/uninstaller wizard
and normal GUI Quit; those checks have not been repeated on the final package.

Hosted [CI on the final release commit](https://github.com/BR1py/darktable-dngio/actions/runs/47069679677)
passed all 15 enabled and both disabled CTest cases. The private Apple JPEG XL
brightness fixture is tested locally and is not included in hosted CI.

[Release and binary downloads](https://github.com/BR1py/darktable-dngio/releases/tag/5.6.2-dngio.4).
Both packages have matching SHA-256 checksum attachments; the published
downloads were verified.

OpenCL, older Linux distribution compatibility, and Windows UNC output paths
remain outside final packaged validation.

## 5.6.2-dngio.3 — published

- Fixed Apple ProRAW import by routing full-resolution linear RGB DNGs to
  LibRaw and the Adobe DNG SDK. Apple mosaic DNGs retain the RawSpeed path.
- Fixed severely underexposed JPEG XL ProRAW images with an explicit
  `LinearizationTable`.
  The decoder now applies that table while preserving the existing behavior
  for JPEG XL DNGs without one.
- Added Apple loader and brightness regression checks, with one CC0 fixture
  per available type and source records in the third-party notices. JPEG XL
  ProRAW can be checked with an ignored private local sample; cases without
  an available fixture are skipped.
- Grouped fork-specific README information under **About this darktable fork**
  and documented the import limitation for manufacturer-specific DNG attributes.
- Updated the application version to `5.6.2-dngio.3`.

Validation: brightness and loader checks using external local Apple files,
lossless round trips, and compression/version checks passed. Apple's
profile gain map, embedded tone curve, and baseline exposure adjustment are
not applied by this import path; matching the manufacturer’s preview is not
guaranteed. The x86-64 Linux AppImage passed its version check and all three
Apple import checks, including the JPEG XL brightness regression.

[Release and AppImage download](https://github.com/BR1py/darktable-dngio/releases/tag/5.6.2-dngio.3).

## 5.6.2-dngio.2 — published

- Fixed automatic catalog import after export resetting the lighttable and
  darkroom filmstrip scroll positions. The collection refresh now preserves
  the current position and image selection.
- Documented command-line DNG export in the feature guide, including AppImage
  usage, compression settings, XMP cloning, cropping, persistent catalog import,
  and whole-folder conversion with Bash platform requirements.
- Added **import to catalog** to DNG export, disabled by default. Successful
  **file on disk** exports can be imported automatically after their XMP
  sidecars are written, while retaining the current image selection.
- Fixed overly bright images after re-importing lossy DNGs with cloned XMP.
  Sensor black/white settings are rescaled to the decoded DNG range, while
  exposure edits and representable custom sensor-level adjustments are retained.
- Fixed cropped XMP cloning to keep sensor normalization enabled while
  resetting sensor crop margins. Added handling for legacy sensor parameters
  and brightness regression tests for DNG and camera raw inputs.
- Updated the application version to `5.6.2-dngio.2`. Existing export presets
  retain their settings, with automatic catalog import initially disabled.

The local build passed all 13 configured tests and a packaged brightness/catalog
import check. The scroll-position improvement was also tested manually.

[Release and AppImage download](https://github.com/BR1py/darktable-dngio/releases/tag/5.6.2-dngio.2).

For previously affected images, re-export from the original raw file to a new
filename to generate corrected XMP. Existing catalog histories are not rewritten
automatically.

## 5.6.2-dngio.1 — published

- Added Adobe SDK import support for mosaic and linear JPEG XL DNGs.
- Added raw DNG export with DNG 1.1, 1.4, and 1.7.1 targets, including
  lossless compression and lossy mosaic/linear modes where supported.
- Added embedded previews, sensor-aligned cropping, and optional cloned XMP
  sidecars. Every supported DNG export mode can be imported again.
- Improved export speed by avoiding unused RGB rendering and intermediate
  disk files, and by using DT's thread limit for SDK processing and JPEG XL.
- Added `USE_DNGIO`, repository-owned SDK sources and build/packaging scripts,
  regression tests, an export benchmark, and sanitized CC0 fixtures using Git LFS.

[Release and AppImage download](https://github.com/BR1py/darktable-dngio/releases/tag/5.6.2-dngio.1).
The application version for that release is `5.6.2-dngio-1`.
