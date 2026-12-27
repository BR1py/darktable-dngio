#!/usr/bin/env bash
set -euo pipefail

if [ -n "${MSYSTEM:-}" ]; then
  SRC_DIR="$(cygpath -u "$SRC_DIR")"
fi
cd "$SRC_DIR"
suite=src/tests/integration
# Extend the sparse unit-test checkout on Linux, or fetch these fixtures on Windows.
fixtures=(
  /images/mire1-xtrans.raf
  /images/hlrecovery.arw
  /0146-lens-metadata-xtransIV-modversion-7/lens-metadata-xtransIV-modversion-7.xmp
  /0181-external-raster-mask/external-raster-mask.xmp
  /0181-external-raster-mask/external-raster-mask.dtdata
)
if [ ! -e "$suite/.git" ]; then
  DNGIO_SPARSE_PATHS="$(printf '%s\n' "${fixtures[@]}")"
  export DNGIO_SPARSE_PATHS
  sparse_update='!f() { printf "%s\n" "$DNGIO_SPARSE_PATHS" | git sparse-checkout set --no-cone --stdin && git checkout -f -q "$1"; }; f'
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
