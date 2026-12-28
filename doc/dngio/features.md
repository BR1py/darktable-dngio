# DNG import and export in 5.8.0-dngio.7

Import, convert, and reopen supported DNG files in this darktable 5.8.0 fork.
The build uses libdngio 1.1.0 with patched LibRaw and has no Adobe DNG SDK
dependency. [libdngio 1.1.0](https://github.com/BR1py/libdngio/releases/tag/v1.1.0)

For a local `.7` build, enable `USE_DNGIO=ON`. The published `.6` release
provides a Linux x86_64 AppImage and a Windows x64 installer.
[Published releases](https://github.com/BR1py/darktable-dngio/releases) ·
[Build instructions](../../README.md#build-and-test-dngio)

## Import

Import DNG files through the usual darktable workflow. Mosaic DNGs retain the
sensor's color filter array (CFA). LinearRaw DNGs contain demosaiced camera RGB.
This build can reopen every export mode in the table below for compatible inputs.

- JPEG XL mosaic import covers lossless Bayer and X-Trans as well as tiled
  and single-strip lossy Bayer, including Adobe DNG Converter files that
  use grayscale sRGB tiles with a Stage 2 curve.
- LinearRaw import includes integer JPEG XL and legacy lossy JPEG.
  Supported Apple ProRAW files include JPEG XL, lossless JPEG, and
  uncompressed 16-bit layouts.
- Patched LibRaw and libdngio apply supported Stage 1 and Stage 2 opcodes to
  raw samples and supported Stage 3 opcodes to LinearRaw. For mosaics,
  darktable handles a supported full-frame Stage 3 GainMap during demosaicing.
  When supported Stage 3 corrections require demosaiced RGB, libdngio can
  demosaic and apply those corrections during import.

The DNGIO import path runs on the CPU. The standalone library also
offers optional OpenCL correction APIs. Some manufacturer-specific layouts or
required opcodes can prevent import, and the rendered image may differ from
the camera preview.
[Supported corrections](https://github.com/BR1py/libdngio/blob/v1.1.0/README.md#dng-corrections) ·
[OpenCL corrections](https://github.com/BR1py/libdngio/blob/v1.1.0/README.md#opencl-corrections)

In the recorded benchmark, libdngio opened and unpacked a 61-megapixel lossy
tiled JPEG XL DNG in a median of 0.68 s, compared with 5.07 s for the Adobe
DNG SDK. The measurement used a warm file cache and covered CPU import up to
unpacking. [Benchmark details](https://github.com/BR1py/libdngio/blob/v1.1.0/README.md#lossy-jpeg-xl-import-benchmark)

## Export

For scripting and batch workflows, see [command-line DNG export](#dng-export-from-the-command-line).

Select **DNG** as the file format in the export panel to convert a supported
camera raw file or transcode an existing DNG. DNG export writes raw image
data. Clone the XMP sidecar to carry darkroom settings such as exposure,
color grading, and sharpening alongside the DNG. To export the edited
appearance as pixels, choose a rendered format such as JPEG or TIFF.

### Target version and compression

Choose a **DNG target version** to see its available compression modes.

| Compression | DNG 1.1 | DNG 1.4 | DNG 1.7.1 |
| --- | --- | --- | --- |
| Uncompressed | Yes | Yes | Yes |
| Lossless | Lossless JPEG | Lossless JPEG | Lossless JPEG XL |
| Lossy mosaic (Bayer) | — | — | Tiled or single-strip JPEG XL |
| Lossy, linear raw | — | JPEG | JPEG XL |

Lossless compression preserves the samples supplied to the encoder. DNG 1.1
and 1.4 lossless exports store samples in sensor order with lossless JPEG.
DNG 1.7.1 lossless Bayer exports use tiled JPEG XL and group samples by
Bayer phase. Tiled JPEG XL export uses up to eight OpenMP workers for both
lossless and lossy output, subject to darktable's thread limit.
Lossy mosaic modes retain the Bayer CFA layout. **lossy_mosaic_tile** pads the
stored dimensions for tile alignment and records the visible area.
**lossy_mosaic_single** keeps the original stored dimensions and needs a
full-frame encoding buffer. Use uncompressed or lossless export to preserve
an X-Trans mosaic.
Lossy LinearRaw writes demosaiced camera RGB. Choose a compression mode
supported by the application that will read the file.

For lossy modes, **quality** ranges from 1 to 100 (default 90). Higher values
preserve more detail and generally produce larger files. JPEG XL lossy modes
also expose **encoding effort**, from 1 to 9 (default 7); higher effort can
reduce file size at the cost of encoding time.

### Preview, crop, and editing settings

- **Preview size** controls the embedded JPEG preview generated from
  darktable's thumbnail cache. It ranges from 0 to 100% of the visible raw
  dimensions and defaults to 50%. Set it to 0 to omit the preview.
- **Consider crop** exports an enclosing raw rectangle corresponding to the
  current crop, mapped back into the original sensor orientation. **Extend
  crop** adds surrounding raw data toward the full image (0–99%, default 0%).
  This retains raw data rather than baking geometric transformations into it.
- **Clone XMP sidecar** writes the current darktable settings next to the
  exported file as `<filename>.dng.xmp`. With cropping enabled, the control
  becomes **partly clone XMP sidecar**. Cropping resets masks and geometric
  operations because the raw image coordinates have changed. A full clone
  can also preserve external raster masks in a `<filename>.dng.dtdata`
  sidecar. Both clone options are off by default.
  For lossy LinearRaw exports, cloned sensor black and white settings are
  rescaled to the decoded DNG range. Out-of-range sensor adjustments produce
  a sidecar error and leave the exported DNG on disk.
- **Import to catalog** adds the exported DNG to darktable's catalog after a
  successful **file on disk** export, preserving the current image selection
  and lighttable or filmstrip scroll position. It is off by default. If an XMP
  sidecar is cloned, it is written before the file is imported, so darktable can read
  those settings. Other storage targets do not import their temporary files.

The default export is DNG 1.7.1 with lossless JPEG XL compression, a 50%
preview, and cropping disabled.

### Transfer source metadata

The writer uses Exiv2 to transfer supported capture EXIF, GPS, embedded
XMP and IPTC, and supported MakerNotes. It rebuilds image-dependent fields
for the output. DNG re-exports retain embedded color and forward matrices,
illuminants, and camera calibration matrices. Lossless Bayer re-exports
that preserve the raw layout also retain the noise profile and source black
and white levels. Manufacturer metadata
that refers to data elsewhere in the source file may remain unreadable.
Embedded metadata and cloned darktable XMP sidecars serve separate purposes.
[Metadata transfer details](https://github.com/BR1py/libdngio/blob/v1.1.0/README.md#transfer-source-metadata)

## DNG export from the command line

Use `darktable-cli` from a DNGIO-enabled build to convert a supported camera
raw file or transcode an existing DNG. The `.dng` output extension selects
the DNG exporter. The available settings match the
[DNG export panel](#export).

DNG export stores raw data. Exposure, color grading, and other development
settings can accompany it in an XMP sidecar; they are not baked into the raw
pixels. Lossy compression and physical cropping discard information, so keep
the original raw file if you need its complete data.

### Run the CLI

For an installed build:

```bash
darktable-cli input.ARW output.dng
```

On Windows, CLI paths accept native backslashes or forward slashes, including
paths containing spaces and Unicode filenames.

With a DNGIO AppImage, use its actual filename in place of `darktable-dngio.AppImage`.

```bash
./darktable-dngio.AppImage darktable-cli input.ARW output.dng
```

If FUSE is unavailable, prefix the AppImage command with
`APPIMAGE_EXTRACT_AND_RUN=1`.

### Export a lossy mosaic DNG with cloned XMP

This example uses DNG 1.7.1, JPEG XL mosaic compression, quality 92, and a 50%
embedded preview. A separate configuration directory keeps these CLI settings
apart from the GUI configuration.

```bash
darktable-cli input.ARW output.dng --core \
  --configdir ./dngio-cli-config \
  --disable-opencl \
  --conf write_sidecar_files=never \
  --conf plugins/imageio/format/dng_jxl/target_version=2 \
  --conf plugins/imageio/format/dng_jxl/compression=2 \
  --conf plugins/imageio/format/dng_jxl/quality=92 \
  --conf plugins/imageio/format/dng_jxl/effort=7 \
  --conf plugins/imageio/format/dng_jxl/preview_size=50 \
  --conf plugins/imageio/format/dng_jxl/consider_crop=false \
  --conf plugins/imageio/format/dng_jxl/clone_xmp=true \
  --conf plugins/imageio/format/dng_jxl/import_to_catalog=false
```

The result is `output.dng` plus `output.dng.xmp`. Use a Bayer input and set
`compression=4` in the same example to write a single strip. The
`write_sidecar_files=never` setting suppresses normal input-sidecar writing;
the explicit DNG **clone XMP** option still creates the output sidecar.

To use the AppImage for this or the following examples, replace
`darktable-cli` with the AppImage invocation shown above.

### Convert a whole folder of raw files

This example runs in **Bash on Linux** with a DNGIO-enabled `darktable-cli`
installed on `PATH`. To run the loop with the Linux AppImage, use the
AppImage invocation shown above. A Windows batch conversion needs a
PowerShell or Command Prompt script.

Save the following as `convert-folder.sh`, change the two folder paths, and run
`bash convert-folder.sh`. It converts matching files directly inside the input
folder, without descending into subfolders. Extend the extension list for
other camera formats supported by your build.

```bash
#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob nocaseglob

input_dir="$HOME/Pictures/raw"
output_dir="$HOME/Pictures/dng"
config_dir="$HOME/.config/darktable-dngio-batch"
mkdir -p "$output_dir" "$config_dir"

files=("$input_dir"/*.{arw,cr2,cr3,nef,nrw,raf,orf,rw2,pef,srw,dng})
for input in "${files[@]}"; do
  [[ -f "$input" ]] || continue
  output="$output_dir/${input##*/}.dng"
  if [[ -e "$output" || -e "$output.xmp" ]]; then
    printf 'Skipping existing output: %s\n' "$output"
    continue
  fi

  printf 'Converting: %s\n' "$input"
  darktable-cli "$input" "$output" --core \
    --configdir "$config_dir" \
    --disable-opencl \
    --conf write_sidecar_files=never \
    --conf plugins/imageio/format/dng_jxl/target_version=2 \
    --conf plugins/imageio/format/dng_jxl/compression=1 \
    --conf plugins/imageio/format/dng_jxl/preview_size=50 \
    --conf plugins/imageio/format/dng_jxl/consider_crop=false \
    --conf plugins/imageio/format/dng_jxl/clone_xmp=true \
    --conf plugins/imageio/format/dng_jxl/import_to_catalog=false
done
```

The example produces lossless JPEG XL DNGs and cloned XMP sidecars. It keeps
the original extension in each output name: `photo.ARW` becomes
`photo.ARW.dng` plus `photo.ARW.dng.xmp`, avoiding collisions between sources
such as `photo.ARW` and `photo.NEF`. Filenames containing spaces work, and
extension matching ignores case. An empty input folder produces no exports.

Files are processed sequentially. The script stops if a conversion fails;
inspect any partial output before rerunning, because existing outputs are
skipped. Keep the output folder separate from the input folder when processing
DNG sources. To use the Linux AppImage, replace `darktable-cli` in the loop
with its absolute path followed by `darktable-cli`, as shown above.

### DNG settings

Pass each setting as `--conf plugins/imageio/format/dng_jxl/<setting>=<value>`
after `--core`.

| Setting | Values | Default |
| --- | --- | --- |
| `target_version` | `0` for DNG 1.1, `1` for DNG 1.4, `2` for DNG 1.7.1 | `2` |
| `compression` | `0` uncompressed, `1` lossless, `2` lossy mosaic tiled, `3` lossy LinearRaw, `4` lossy mosaic single strip | `1` |
| `quality` | `1–100`, for lossy compression | `90` |
| `effort` | `1–9`, exposed for lossy JPEG XL encoding | `7` |
| `preview_size` | `0–100` percent; `0` omits embedded previews | `50` |
| `consider_crop` | `true` or `false` | `false` |
| `crop_extension` | `0–99` percent, when cropping | `0` |
| `clone_xmp` | `true` or `false` | `false` |
| `import_to_catalog` | `true` or `false`, for disk exports | `false` |

These are fresh-configuration defaults; saved settings can differ. Set the
values explicitly when scripting repeatable exports.

Lossy mosaic requires target `2`. Lossy linear raw requires target `1` or `2`.
Lossless target `2` uses JPEG XL; older targets use lossless JPEG. Unsupported
target/compression combinations fail. See the
[compatibility table](#target-version-and-compression).

### Apply a crop from an XMP sidecar

Place the source XMP between the input and output filenames:

```bash
darktable-cli input.ARW input.ARW.xmp cropped.dng --core \
  --configdir ./dngio-cli-config \
  --conf write_sidecar_files=never \
  --conf plugins/imageio/format/dng_jxl/target_version=2 \
  --conf plugins/imageio/format/dng_jxl/compression=1 \
  --conf plugins/imageio/format/dng_jxl/consider_crop=true \
  --conf plugins/imageio/format/dng_jxl/crop_extension=0 \
  --conf plugins/imageio/format/dng_jxl/clone_xmp=true \
  --conf plugins/imageio/format/dng_jxl/import_to_catalog=false
```

This stores an enclosing sensor-aligned rectangle for the current crop. The
cloned sidecar resets geometric operations and masks for the new coordinates
while retaining sensor normalization. See [crop behavior](#preview-crop-and-editing-settings).

### Add the export to a persistent catalog

The CLI normally uses an in-memory catalog, which disappears when it exits.
Supply `--library` before `--core` to retain imported files:

```bash
darktable-cli input.ARW catalog-output.dng \
  --library ./dngio-catalog.db --core \
  --configdir ./dngio-cli-config \
  --conf write_sidecar_files=never \
  --conf plugins/imageio/format/dng_jxl/target_version=2 \
  --conf plugins/imageio/format/dng_jxl/compression=1 \
  --conf plugins/imageio/format/dng_jxl/consider_crop=false \
  --conf plugins/imageio/format/dng_jxl/clone_xmp=true \
  --conf plugins/imageio/format/dng_jxl/import_to_catalog=true
```

The CLI registers its input and the successfully exported DNG in that catalog.
Import reads the cloned sidecar after it has been written. With `--library`,
the CLI uses the catalog history by default. You can apply an explicit source
XMP by supplying its path before the output filename. Close any GUI instance
using the same catalog before running the CLI against it. The example uses a
dedicated CLI catalog.

## Scope and verification

The raw DNG exporter accepts supported single-channel 16-bit Bayer and
X-Trans data and supported LinearRaw input. For rendered inputs such as JPEG
or TIFF, use a rendered output format.

CI checks import corrections, all ten target and compression combinations,
X-Trans round trips, and XMP mask sidecars on Linux and native Windows x64.
The integration suite also covers camera fixtures, previews, cropping,
catalog import, and path handling when the required fixtures are available.
[Integration tests](../../tests/dngio/) ·
[CI workflow](../../.github/workflows/ci.yml)

> This product includes DNG technology under license by Adobe.

See the [darktable license](../../LICENSE) and
[libdngio licensing and DNG patent notice](https://github.com/BR1py/libdngio/blob/v1.1.0/README.md#license).
