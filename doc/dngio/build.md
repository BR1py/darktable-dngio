# Build and validate dngio

The repository contains the Adobe SDK source and matching JPEG XL sources at
`src/external/adobe-dng-sdk/`. No Adobe download is required. Other system
libraries are installed through the platform package manager.

## Checkout and build

Install Git LFS before cloning the repository, then obtain the submodules and
approved test images:

```bash
git clone --branch dngio-main --recurse-submodules https://github.com/BR1py/darktable-dngio.git
cd darktable-dngio
git lfs pull
sudo tools/install-dngio-build-deps.sh
tools/build-dngio.sh
```

The root `.lfsconfig` directs image downloads to the standalone
[`BR1py/darktable-dngio-fixtures`](https://github.com/BR1py/darktable-dngio-fixtures)
repository. Source code remains in the DT fork; no extra checkout is needed
for the test images. GitHub restricts new LFS uploads to public forks when
their upstream repository network has no existing LFS objects.

The helper builds and installs the bundled JPEG XL sources, configures DT with
`USE_DNGIO=ON`, builds it, runs CTest, and installs into `install-dngio/`.
`BUILD_DIR`, `INSTALL_DIR`, and `JOBS` environment variables override its paths
and concurrency. Additional arguments are passed to DT's CMake configuration.

To validate the disabled configuration in a separate build:

```bash
DNGIO=OFF BUILD_DIR="$PWD/build-dngio-disabled" \
  INSTALL_DIR="$PWD/install-dngio-disabled" tools/build-dngio.sh
```

`USE_DNGIO` replaces the earlier `USE_ADOBE_DNG_SDK` build option. It defaults
to OFF in direct CMake builds. Enabled builds require bundled LibRaw and use
the repository SDK path by default. Disabled builds omit SDK support, DNG
export, and dngio integration tests, and report the base version without the
DNGIO suffix. Other shared DT source changes remain part of this fork.

LibRaw is a submodule pinned to published commit
`68cc79e105be64e80f9a98cb1e5493e5525cc15f` in `BR1py/LibRaw`, on branch
`5.6.2-dngio.3` (LibRaw 0.22.0). The integration patch is also recorded in
`patches/libraw/`; the build helper recognizes that the pinned source already
contains it.

## Create an AppImage

After building and testing the enabled configuration:

```bash
packaging/AppImage/build-dngio.sh
```

This packages `install-dngio/` into `dist/`, including DT and DNG license texts.
It downloads linuxdeploy and its GTK plugin if they are absent from
`build-appimage/tools/`. Packaging tools may require network access and executable
temporary storage. `INSTALL_DIR`, `APPDIR`, `OUTPUT_DIR`, and `TOOLS_DIR` can
select other locations. `APPIMAGE_OUTPUT` overrides the full output filename.

For this release the default artifact name is
`darktable-5.6.2-dngio.4-x86_64.AppImage` on x86-64. Test the actual artifact,
not only its installation directory, before publishing it. Building on a recent
Linux distribution does not establish compatibility with older systems.

## Build the Windows x86-64 installer

Install the MSYS2 UCRT64 toolchain and dependencies from the
[Windows build instructions](../../packaging/windows/README.md), then run these
commands in the UCRT64 terminal from the repository root:

```bash
cmake -G Ninja -S . -B build-windows-dngio \
  -DCMAKE_BUILD_TYPE=Release -DBINARY_PACKAGE_BUILD=ON \
  -DCMAKE_INSTALL_PREFIX="$PWD/install-dngio" \
  -DUSE_DNGIO=ON -DUSE_LIBRAW=ON -DDONT_USE_INTERNAL_LIBRAW=OFF \
  -DBUILD_TESTING=OFF
cmake --build build-windows-dngio --parallel 4
cmake --install build-windows-dngio
cpack -G NSIS --config build-windows-dngio/CPackConfig.cmake \
  -D CPACK_PACKAGE_FILE_NAME=darktable-5.6.2-dngio.4-win64 -B dist
```

The validated Windows build uses the repository Adobe SDK and bundled LibRaw
with MSYS2's libjxl 0.13.0. DNGIO requires libjxl 0.11 or later. These manual
Windows commands use the installed codec libraries; the Linux helper above
builds the matching repository JPEG XL sources.

The result is `dist/darktable-5.6.2-dngio.4-win64.exe`, containing the x86-64
application, runtime DLLs, resources, and DNG license records. SDL2 compatibility
builds require SDL3, which the Windows packaging rules include explicitly.
Final Windows validation covers CLI and GUI regressions plus silent
installation/uninstall on Windows 11 x64. Earlier packages also passed an
interactive install/GUI/uninstall cycle; see [publication preparation](publication.md).

## Publication remains separate

The dedicated dngio CI workflow builds enabled and disabled configurations and
runs their configured tests. Release branches such as `5.6.2-dngio.4` are outside
its push filter; select the branch with **Run workflow** in GitHub Actions.
The [release-branch CI run](https://github.com/BR1py/darktable-dngio/actions/runs/46976596279)
passed with 14 enabled and two disabled CTest cases after recursive checkout
and fixture fetching. Tagging and binary release publication remain separate
from build validation.
