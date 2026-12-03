# Publication preparation for 5.6.2-dngio.4

The Linux x86-64 AppImage and Windows x86-64 installer have passed local
validation. Hosted CI passed on release branch `5.6.2-dngio.4` at commit
`c143ddfd7ee99495379351685fc61919c48178bd`, before the final Windows path fixes.
The final source still needs a new hosted CI run before tagging and publication.

## Source and dependency records

| Item | Repository location | State |
| --- | --- | --- |
| LibRaw integration | `src/external/LibRaw/`, `patches/libraw/` | Pins published commit `68cc79e105be64e80f9a98cb1e5493e5525cc15f` on [BR1py/LibRaw branch 5.6.2-dngio.3](https://github.com/BR1py/LibRaw/tree/5.6.2-dngio.3), including the Bayer green-slot fix. |
| Adobe SDK records | `src/external/adobe-dng-sdk/` | The original archive checksum and all 159 SDK source hashes were verified. The recorded patch reconstructs the current sources exactly; nine files differ from the archive. |
| Test fixtures | `tests/dngio/fixtures/`, `.lfsconfig` | Hosted CI fetched the licensed fixtures through the standalone [fixture repository](https://github.com/BR1py/darktable-dngio-fixtures) and passed fixture privacy/checksum tests. The private Apple JPEG XL sample is not distributed. |
| Linux packaging | `packaging/AppImage/build-dngio.sh` | Includes DT and DNG license records. The final AppImage refresh uses the committed runtime source and retains the previously bundled dependencies. |
| Windows packaging | `cmake/windows-macros.cmake`, `packaging/CMakeLists.txt` | Includes SDL3 for SDL2 compatibility builds, DNG license records, runtime DLLs, and resources. |

## Package provenance

Runtime source is committed as `75bd837f27` (Windows CLI paths and Unicode DNG
transcoding). A comparison of 3,845 source/configuration files, including all checked-out
runtime submodules and translation catalogs, found no missing or differing files
in the Windows build snapshot.
The Linux AppImage was refreshed from the same committed runtime source.
Documentation commits do not change those build inputs.

The Adobe SDK archive checksum, all 159 recorded SDK file hashes, the local patch
reconstruction, and all 778 bundled JPEG XL files were verified. The Windows
package's nine DNG license records match the repository. Workspace records in
`dist/release-provenance-20261203.json` and
`dist/release-dependency-verification-20261203.json` associate the source, package
checksums, dependency checks and packaged test logs. Both checksum files must
match the final artifacts before upload.

## Completed validation

| Configuration | Result |
| --- | --- |
| Local Linux builds | Enabled source after the path fixes: 15/15 CTest cases passed; CLI/path checks passed again after committing. Earlier disabled build: 2/2 passed. |
| Linux AppImage | All 17 final packaged CLI/GUI tests passed, including native-path/Unicode checks and catalog/filmstrip position checks. |
| Windows UCRT64 builds | Enabled and disabled builds passed. All nine DNG target/compression combinations passed export and re-import; the six uncompressed/lossless combinations preserved raw samples exactly. |
| Final Windows 11 x64 installer | The repackaged installer passed all nine export/re-import combinations, six exact raw-sample round trips, native-path/Unicode checks, two GUI catalog/filmstrip regressions, and silent installation/uninstall. Application files and registration were removed; exported data was preserved. |
| Earlier Windows installer | Interactive installation, GUI import/export/catalog re-import, normal Quit with exit code 0, and interactive uninstall passed. Those interactive checks have not been repeated on the final package. |
| Earlier Windows runtime isolation | The packaged CLI rendered a JPEG XL DNG without MSYS2 on `PATH`; the installed GUI validation also ran without MSYS2 on `PATH`. |
| Bayer bridge regression | The standalone check confirmed that both green planes survive half-size packing after SDK Stage 2 processing of a lossy mosaic JPEG XL DNG. |
| Hosted Linux CI | [Run 46976596279](https://github.com/BR1py/darktable-dngio/actions/runs/46976596279): enabled 14/14, disabled 2/2 CTest cases passed after recursive source checkout and fixture fetching in Ubuntu 26.04 containers. |

The Linux AppImage checks cover import, all supported export combinations,
lossless raw-sample round trips, previews, threading, crop/XMP behavior,
brightness, catalog import, fixture privacy, and invalid exports. The private
Apple JPEG XL brightness case passed locally but is absent from hosted CI.

OpenCL and compatibility with older Linux distributions remain untested.
Windows validation covers a Windows 11 x64 VM. Native CLI backslashes and
Unicode input/output paths pass on the final package. Windows UNC output paths,
the interactive installer/uninstaller wizard, and normal GUI Quit remain outside
final-package validation. GUI regression setup on Windows reused rendered JPEG
thumbnails, used forward-slash export templates, and explicitly closed SQLite
connections before removing temporary catalogs; assertions were unchanged.

## Release artifacts

The workspace `dist/` directory contains:

- `darktable-5.6.2-dngio.4-x86_64.AppImage`
- `darktable-5.6.2-dngio.4-win64.exe`
- A matching `.sha256` file for each binary.
- Packaged test logs and Windows installer validation results.

Verify the checksums from `dist/` before uploading:

```bash
sha256sum --check darktable-5.6.2-dngio.4-x86_64.AppImage.sha256
sha256sum --check darktable-5.6.2-dngio.4-win64.exe.sha256
```

## Remaining publication steps

1. Push the reviewed release source and documentation, then run the DNGIO
   workflow on the final commit and require both configurations to pass. Keep
   generated binaries, private samples, editor backups, and unfinished drafts
   out of Git.
2. Repeat the interactive Windows installer/uninstaller wizard and normal GUI
   Quit check on the final package, or disclose that only earlier packages
   received those checks.
3. Tag the validated release source as `5.6.2-dngio.4` and push the tag.
4. Publish the GitHub release with both binaries and their checksum files. Use
   the `.4` [changelog entry](changelog.md) for release notes, including the
   documented limitations. Verify the downloaded asset checksums after publishing.

The source-license and bundled-dependency considerations in
[LICENSING.md](../../LICENSING.md) still apply. No raw2dng or raw2pic source,
script, or notice is part of this release.
