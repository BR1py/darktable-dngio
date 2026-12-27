#!/usr/bin/env bash
set -euo pipefail
source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
build_dir="${BUILD_DIR:-$source_dir/build-dngio}"
install_dir="${INSTALL_DIR:-$source_dir/install-dngio}"
jobs="${JOBS:-$(getconf _NPROCESSORS_ONLN)}"
dngio="${DNGIO:-ON}"
native_args=()

if [[ "$dngio" == ON ]]; then
  native_dir="${DNG_NATIVE_SOURCE_DIR:-$source_dir/../libdngio}"
  patch_file="$(realpath "$native_dir/patches/libraw.patch")"
  libraw_dir="$source_dir/src/external/LibRaw"
  if ! git -C "$libraw_dir" apply --reverse --check "$patch_file" 2>/dev/null; then
    git -C "$libraw_dir" apply "$patch_file"
  fi
  native_args=(-DDNG_NATIVE_SOURCE_DIR="$native_dir")
fi

cmake -S "$source_dir" -B "$build_dir/darktable" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$install_dir" \
  -DUSE_DNGIO="$dngio" \
  -DUSE_LIBRAW=ON -DDONT_USE_INTERNAL_LIBRAW=OFF -DBUILD_TESTING=ON "${native_args[@]}" "$@"
cmake --build "$build_dir/darktable" --parallel "$jobs"
ctest --test-dir "$build_dir/darktable" --output-on-failure --parallel "$jobs"
cmake --install "$build_dir/darktable"
