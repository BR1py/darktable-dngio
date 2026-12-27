#!/usr/bin/env bash
set -euo pipefail

if [ -n "${MSYSTEM:-}" ]; then
  SRC_DIR="$(cygpath -u "$SRC_DIR")"
fi
cd "$SRC_DIR"
suite=src/tests/integration
# Extend the sparse unit-test checkout on Linux, or fetch these fixtures on Windows.
fixtures=(/images/mire1-xtrans.raf /images/hlrecovery.arw /0181-external-raster-mask/external-raster-mask.xmp /0181-external-raster-mask/external-raster-mask.dtdata)
if [ ! -e "$suite/.git" ]; then
  sparse_update='!f() { git sparse-checkout set --no-cone /images/mire1-xtrans.raf /images/hlrecovery.arw /0181-external-raster-mask/external-raster-mask.xmp /0181-external-raster-mask/external-raster-mask.dtdata && git checkout -f -q "$1"; }; f'
  git -c "submodule.$suite.update=$sparse_update" submodule update --init --depth 1 --filter=blob:none "$suite"
else
  git -C "$suite" sparse-checkout add "${fixtures[@]}"
fi

export DARKTABLE_CLI="$INSTALL_PREFIX/bin/darktable-cli"
if [ -n "${MSYSTEM:-}" ]; then
  export DARKTABLE_CLI="$(cygpath -m "$DARKTABLE_CLI.exe")"
  export EXIFTOOL="$(cygpath -m "$ChocolateyInstall/bin/exiftool.exe")"
fi
test -x "$DARKTABLE_CLI"
cd tests/dngio
python3 -m unittest -v test_import \
  test_dng.DngTests.test_xtrans_roundtrip \
  test_dng.DngTests.test_xmp_mask_sidecar \
  test_dng.DngTests.test_compression_and_versions
