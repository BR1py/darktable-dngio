# Replacing Adobe DNG decoding in LibRaw with Rawler

## Assessment

Using dnglab's **Rawler** library for LibRaw's DNG decoding is technically plausible, but requires a new integration and compatibility testing. It is not an SDK substitution at build time. Keep Adobe for export under this scope; replacing LibRaw's decoder alone does not remove the application's Adobe dependency.

This source review uses the local `dnglab-analysis` checkout at commit
[`c73133170f5d98a37451159d20e5414a62b480a5`](https://github.com/dnglab/dnglab/tree/c73133170f5d98a37451159d20e5414a62b480a5).
It does not establish runtime parity or performance. The library package declares version 0.8.0; the conclusions apply to this commit, not necessarily a published release.

## Current responsibilities

The current path is darktable → LibRaw → Adobe DNG SDK. Its responsibilities extend beyond decompression:

- [`dngsdk_glue.cpp`](../../src/external/LibRaw/src/integration/dngsdk_glue.cpp) selects the raw image directory, decodes samples, optionally runs Stage 2/3, and transfers integer or floating-point buffers into LibRaw. It also handles CFA phase, black levels, explicit linearization tables, and ownership. Stage 2 maps raw samples to linear reference values and applies corrections; Stage 3 can demosaic the image.
- [`imageio_libraw.c`](../../src/imageio/imageio_libraw.c) supplies an SDK host and requests processing when opcode lists are present. Adobe's lossy mosaic JXL exports require an OpcodeList2 polynomial map. Returning decompressed samples alone would change their meaning.
- [`imageio_libraw_dngsdk.cc`](../../src/imageio/imageio_libraw_dngsdk.cc) contains both the host bridge and export transcoding. [`format/dng.c`](../../src/imageio/format/dng.c) calls the transcoding functions. The exporter must retain these functions and its SDK linkage.

## Rawler capabilities and gaps

| Requirement | Evidence at the inspected commit | Integration consequence |
| --- | --- | --- |
| Mosaic and linear DNG | DNG decoder handles CFA, LinearRaw and monochrome photometric interpretations. | Map geometry, samples per pixel, CFA and levels into LibRaw consistently. |
| Compressed DNG | Dispatch supports uncompressed, lossless JPEG, lossy JPEG, Deflate and JXL integer data; floating-point dispatch supports uncompressed, Deflate and JXL. | Broad format coverage is promising; fixture coverage remains necessary. |
| DNG opcodes | Decoder extracts lists 1–3. `RawImage::apply_opcode_list` applies them explicitly; implementations include MapPolynomial and GainMap. | Construct the stage sequence explicitly. Decoding does not automatically reproduce the SDK stages. |
| C/C++ integration | Rawler exposes Rust APIs; its manifest provides no ready C ABI library target. | Add a small wrapper with a C ABI and explicit allocation/free functions. |
| Build | Edition 2024, minimum Rust 1.89, Cargo dependencies including `jxl-oxide`. | Add a pinned Cargo build to CMake and AppImage preparation. |

Sources: [DNG decoder](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/src/decoders/dng.rs), [compression dispatch](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/src/decoders/mod.rs), [RawImage operations](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/src/rawimage.rs), [opcode implementation](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/src/dng/opcodes/mod.rs), [Cargo manifest](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/Cargo.toml).

Rawler's JXL decoder documents a known problem with lossless modular half-float zeros and subnormals: zero can become `2^-15`. Its floating-point path requires TIFF BitsPerSample 16, while accepting other float formats declared inside the codestream. This limits any claim of floating-point parity. See the [JXL decoder](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/src/decompressors/jpegxl.rs).

Rawler declares LGPL-2.1. Distribution needs a dependency/license review for the chosen linking arrangement. Adobe notices remain relevant to the retained exporter. Upstream describes dnglab as alpha and explicitly prioritizes debugging over panic freedom; the wrapper must translate errors and catch unwinding panics at its boundary, while recognizing that aborts cannot be caught this way. See the [manifest](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/rawler/Cargo.toml) and [upstream README](https://github.com/dnglab/dnglab/blob/c73133170f5d98a37451159d20e5414a62b480a5/README.md).

## Proposed integration

Add a separate optional Rawler backend to bundled LibRaw's unpack path, retaining native LibRaw decoding for other formats. Keep the Adobe backend available for comparison during development. Replace the import host setup with backend selection, while retaining the export portion of the shared bridge. Separate the import feature definition from `HAVE_ADOBE_DNG_SDK`: it currently also controls DNG routing. CMake currently ties `ENABLE_DNG_SDK` to `USE_DNGIO` in [`src/CMakeLists.txt`](../../src/CMakeLists.txt), so those settings need separation too.

The C ABI should return stored samples or explicitly processed samples plus matching metadata: dimensions, stride, sample type, channels, CFA, active area, black/white levels, and applied processing stages. Keep Rust allocations behind a Rust release function, or copy into LibRaw-owned memory. Account for file buffering, intermediate float images and LibRaw's memory limit before decoding.

For unchanged Stage 1 data, preserve sample values and calibration. For processed data, reproduce the SDK's ordering of linearization, normalization and opcodes, then update levels and CFA geometry to match the returned image. Prevent darktable from applying corrections twice. Rawler's `apply_scaling` and `apply_opcode_list` provide building blocks, but their presence does not prove SDK equivalence.

This is a moderate integration project with most uncertainty in processing and metadata parity. A decoder-only proof of concept is much smaller than a production replacement; source review cannot support a reliable day estimate.

## Validation before switching

Use [`tests/dngio`](../../tests/dngio/README.md) as the regression baseline. Compare both backends on lossless and lossy mosaic/linear JXL, tiled files, Bayer and X-Trans, Apple ProRAW, lossless JPEG and Deflate, floating-point inputs, and mandatory opcodes. Include explicit linearization tables, nonzero margins, multiple image directories and large inputs.

Check exact raw samples for unchanged lossless paths, dimensions/CFA/levels for all paths, and rendered comparisons for normalized or demosaiced paths. Re-import every supported export mode. Measure peak memory and decode time separately. Until these checks pass, retaining Adobe as the production import backend is the lower-risk choice.

No application code was changed and no build, fixture comparison or performance benchmark was run for this assessment.
