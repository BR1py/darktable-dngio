"""DNG integration checks run by CTest against the selected darktable build."""

from contextlib import closing
import json
import hashlib
import os
import shutil
import sqlite3
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET


FIXTURES = Path(os.environ.get("DNGIO_FIXTURE_DIR", Path(__file__).parent / "fixtures"))
INTEGRATION = Path(__file__).resolve().parents[2] / "src/tests/integration"
CLI = os.environ.get("DARKTABLE_CLI") or os.environ.get("DT_CLI")
EXIFTOOL = os.environ.get("EXIFTOOL", "exiftool")


def raw_samples(path):
    """Read the 16-bit, uncompressed CFA plane."""
    data = path.read_bytes()
    endian = {b"II": "<", b"MM": ">"}[data[:2]]

    def values(offset, code, count=1):
        return struct.unpack_from(endian + str(count) + code, data, offset)

    if values(2, "H")[0] != 42:
        raise ValueError("Expected classic TIFF")
    pending = [values(4, "I")[0]]
    seen = set()
    while pending:
        offset = pending.pop()
        if not offset or offset in seen:
            continue
        seen.add(offset)
        count = values(offset, "H")[0]
        tags = {}
        for i in range(count):
            entry = offset + 2 + 12 * i
            tag, kind, size = values(entry, "H")[0], values(entry + 2, "H")[0], values(entry + 4, "I")[0]
            if kind not in (1, 3, 4, 13):
                continue
            code, width = {1: ("B", 1), 3: ("H", 2), 4: ("I", 4), 13: ("I", 4)}[kind]
            start = entry + 8 if width * size <= 4 else values(entry + 8, "I")[0]
            tags[tag] = values(start, code, size)
        pending.append(values(offset + 2 + 12 * count, "I")[0])
        pending.extend(tags.get(330, ()))
        if tags.get(262) != (32803,) or tags.get(254, (0,))[0] & 1:
            continue
        if tags.get(259) != (1,) or tags.get(258) != (16,):
            raise ValueError("Expected an uncompressed 16-bit CFA plane")
        offsets, counts = tags.get(273), tags.get(279)
        if not offsets or not counts or len(offsets) != len(counts):
            raise ValueError("Expected matching strip offsets and byte counts")
        samples = b"".join(data[o:o + n] for o, n in zip(offsets, counts))
        width, height = tags[256][0], tags[257][0]
        if len(samples) != width * height * 2:
            raise ValueError("Unexpected CFA payload size")
        return width, height, samples, endian
    raise ValueError("No CFA plane found")


@unittest.skipUnless(CLI, "set DARKTABLE_CLI to the build under test")
class DngTests(unittest.TestCase):
    threads = 2

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dt-dngio-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.counter = 0

    def fixture(self, name):
        path = FIXTURES / name
        self.assertTrue(path.is_file(), f"Missing required fixture: {path}")
        return path

    def metadata(self, path):
        result = subprocess.run([EXIFTOOL, "-j", "-n", str(path)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)[0]

    def export(self, source, name, target=2, compression=1, xmp=None, succeeds=True,
               library=None, **settings):
        self.counter += 1
        job = self.work / str(self.counter)
        job.mkdir()
        output = job / name
        command = [CLI, str(source)]
        if xmp:
            command.append(str(xmp))
        command += [str(output)]
        if library is not None:
            command += ["--library", str(library)]
        if output.suffix == ".png":
            command += ["--width", "256", "--height", "256"]
        command += ["--core", "--configdir", str(job / "config"), "--cachedir", str(job / "cache"),
                    "--disable-opencl", "-t", str(self.threads), "--conf", "write_sidecar_files=never",
                    "--conf", f"worker_threads={self.threads}", "--conf", "resourcelevel=reference"]
        options = dict(target_version=target, compression=compression, effort=1,
                       preview_size=0, consider_crop="false", clone_xmp="false")
        options.update(settings)
        for key, value in options.items():
            command += ["--conf", f"plugins/imageio/format/dng_jxl/{key}={value}"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=180)
        log = result.stdout + result.stderr
        if succeeds:
            self.assertEqual(result.returncode, 0, log)
            self.assertTrue(output.is_file() and output.stat().st_size > 0, log)
        else:
            self.assertNotEqual(result.returncode, 0, log)
            self.assertFalse(output.exists(), log)
        return output, log

    def test_cli_output_paths(self):
        source = self.fixture("TEST6.dng").resolve()
        cases = [("forward", self.work / "forward" / "output.dng", "file"),
                 ("native", self.work / "native" / "output.dng", "file"),
                 ("spaces_unicode", self.work / "photos ä" / "résultat.dng", "file"),
                 ("relative", Path("relative folder") / "output.dng", "file"),
                 ("directory", self.work / "directory", "directory"),
                 ("pattern", self.work / "pattern" / "$(FILE_NAME).dng", "pattern")]
        unc = os.environ.get("DNGIO_WINDOWS_UNC_DIR")
        if os.name == "nt" and unc:
            network = tempfile.TemporaryDirectory(prefix="dt-cli-", dir=unc)
            self.addCleanup(network.cleanup)
            cases.append(("unc", Path(network.name) / "output.dng", "file"))
        if os.name != "nt":
            cases.append(("literal_backslash", self.work / "literal\\name.dng", "file"))

        for index, (name, path, kind) in enumerate(cases):
            with self.subTest(path=name):
                expected = path / "TEST6.dng" if kind == "directory" else path
                if kind == "pattern":
                    expected = path.with_name("TEST6.dng")
                if not expected.is_absolute():
                    expected = self.work / expected
                expected.parent.mkdir(parents=True, exist_ok=True)
                output = path.as_posix()
                if os.name == "nt" and name != "forward":
                    output = output.replace("/", "\\")
                elif name == "literal_backslash":
                    output = output.replace("\\", "\\\\")
                if kind == "directory":
                    output += "\\" if os.name == "nt" else "/"
                job = self.work / "jobs" / str(index)
                command = [CLI, source.as_posix(), output, "--out-ext", "dng", "--core",
                           "--configdir", (job / "config").as_posix(),
                           "--cachedir", (job / "cache").as_posix(), "--disable-opencl",
                           "-t", "2", "--conf", "write_sidecar_files=never",
                           "--conf", "plugins/imageio/format/dng_jxl/compression=0",
                           "--conf", "plugins/imageio/format/dng_jxl/preview_size=0"]
                result = subprocess.run(command, cwd=self.work, capture_output=True,
                                        text=True, timeout=180)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(expected.is_file() and expected.stat().st_size > 0,
                                f"Missing output at {expected}: {result.stdout}{result.stderr}")
                if name == "spaces_unicode":
                    roundtrip = self.work / "unicode-roundtrip.dng"
                    command[1:3] = [expected.as_posix(), roundtrip.as_posix()]
                    result = subprocess.run(command, cwd=self.work, capture_output=True,
                                            text=True, timeout=180)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertTrue(roundtrip.is_file() and roundtrip.stat().st_size > 0)

    def test_import_to_catalog(self):
        for enabled, crop, source in ((False, False, "TEST6.dng"),
                                      (True, False, "TEST6.dng"),
                                      (True, True, "TEST6.dng"),
                                      (True, False, "TEST1.ARW")):
            with self.subTest(enabled=enabled, crop=crop, source=source):
                library = self.work / f"library-{self.counter}.db"
                output, _ = self.export(self.fixture(source), "catalog.dng", library=library,
                                        import_to_catalog=str(enabled).lower(),
                                        consider_crop=str(crop).lower(), clone_xmp="true")
                with closing(sqlite3.connect(library)) as db:
                    rows = db.execute("SELECT film_rolls.folder FROM images JOIN film_rolls "
                                      "ON images.film_id = film_rolls.id WHERE images.filename = ?",
                                      (output.name,)).fetchall()
                self.assertEqual([Path(folder) for folder, in rows],
                                 [output.parent] if enabled else [])

        library = self.work / "failed.db"
        output, _ = self.export(self.fixture("TEST6.dng"), "failed.dng", target=0,
                                compression=2, succeeds=False, library=library,
                                import_to_catalog="true")
        with closing(sqlite3.connect(library)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM images WHERE filename = ?",
                                        (output.name,)).fetchone()[0], 0)

    def test_cloned_xmp_brightness(self):
        from PIL import Image, ImageStat

        def mean(path):
            with Image.open(path) as image:
                return sum(ImageStat.Stat(image.convert("RGB")).mean) / 3

        for name in ("TEST6.dng", "TEST1.ARW"):
            source = self.fixture(name)
            before, _ = self.export(source, "before.png")
            reference = mean(before)
            for mode, crop in ((1, False), (2, False), (3, False), (4, False),
                               (1, True), (2, True), (3, True), (4, True)):
                with self.subTest(source=name, mode=mode, crop=crop):
                    output, _ = self.export(source, "edited.dng", compression=mode,
                                            clone_xmp="true", consider_crop=str(crop).lower())
                    after, _ = self.export(output, "after.png", xmp=Path(str(output) + ".xmp"))
                    self.assertAlmostEqual(mean(after) / reference, 1.0, delta=0.02)

        # A deliberate sensor-level edit must be rescaled, not reset to defaults.
        params = struct.pack("<4i5H2x", 0, 0, 0, 0, 600, 600, 600, 600, 10000).hex()
        exposure = struct.pack("<i4f2i", 0, 0.0, 1.0, 50.0, -4.0, 0, 1).hex()
        xmp = self.work / "levels.xmp"
        xmp.write_text(f'''<x:xmpmeta xmlns:x="adobe:ns:meta/">
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description xmlns:darktable="http://darktable.sf.net/" darktable:xmp_version="5"
 darktable:history_end="2" darktable:iop_order_version="4">
<darktable:history><rdf:Seq><rdf:li darktable:num="0" darktable:operation="rawprepare"
 darktable:enabled="1" darktable:modversion="1" darktable:params="{params}"
 darktable:multi_priority="0" darktable:multi_name=""/>
<rdf:li darktable:num="1" darktable:operation="exposure"
 darktable:enabled="1" darktable:modversion="7" darktable:params="{exposure}"
 darktable:multi_priority="0" darktable:multi_name=""/>
</rdf:Seq></darktable:history></rdf:Description></rdf:RDF></x:xmpmeta>''')
        source = self.fixture("TEST6.dng")
        before, _ = self.export(source, "custom-before.png", xmp=xmp)
        output, _ = self.export(source, "custom.dng", xmp=xmp, compression=2, clone_xmp="true")
        after, _ = self.export(output, "custom-after.png", xmp=Path(str(output) + ".xmp"))
        self.assertAlmostEqual(mean(after) / mean(before), 1.0, delta=0.02)
        ns = "{http://darktable.sf.net/}"
        copied_exposure = [entry for entry in ET.parse(str(output) + ".xmp").iter()
                           if entry.get(ns + "operation") == "exposure"]
        self.assertTrue(any(entry.get(ns + "params") == exposure for entry in copied_exposure))

    def test_import_fixtures(self):
        for name in ("TEST1.ARW", "TEST2.dng", "TEST2_loss_dng_converter.dng",
                     "TEST2_lossy_dng_converter.dng", "TEST2.lossy-d0.50-3ev.dng",
                     "TEST3.dng", "TEST4.dng", "TEST5.ORF", "TEST6.dng"):
            self.fixture(name)
        files = sorted(p for p in FIXTURES.iterdir() if p.suffix.lower() in (".dng", ".arw", ".orf"))
        self.assertGreaterEqual(len(files), 1)
        for source in files:
            with self.subTest(source=source.name):
                output, _ = self.export(source, "render.png")
                image = self.metadata(output)
                self.assertGreater(image["ImageWidth"], 0)
                self.assertGreater(image["ImageHeight"], 0)
                self.assertLessEqual(max(image["ImageWidth"], image["ImageHeight"]), 256)

    def test_fixture_privacy(self):
        for line in (FIXTURES / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ", 1)
            source = self.fixture(name)
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), digest)
                result = subprocess.run([EXIFTOOL, "-j", "-G1", "-a", str(source)],
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stderr)
                for key, value in json.loads(result.stdout)[0].items():
                    tag = key.split(":")[-1]
                    if name.startswith("apple-"):
                        self.assertFalse(tag.startswith("GPS"), key)
                    if "Serial" in tag:
                        self.assertFalse(str(value).strip("0 "), key)
                    if tag in ("Artist", "Copyright", "Creator", "Rights"):
                        self.assertIn(value, ("", "BR1py", ["BR1py"]), key)
                    if tag == "OriginalRawFileName":
                        self.assertNotIn("/", str(value), key)
                        self.assertNotIn("\\", str(value), key)

    def test_lossless_roundtrip(self):
        for name in ("TEST2.dng", "TEST6.dng"):
            with self.subTest(source=name):
                source = self.fixture(name)
                baseline, _ = self.export(source, "baseline.dng", compression=0)
                compressed, _ = self.export(source, "lossless.dng")
                decoded, _ = self.export(compressed, "decoded.dng", compression=0)
                self.assertEqual(raw_samples(baseline), raw_samples(decoded))
                before, after = self.metadata(source), self.metadata(compressed)
                for tag in ("ActiveArea", "DefaultCropOrigin", "DefaultCropSize", "CFAPattern2",
                            "ColorMatrix1", "ColorMatrix2", "AsShotNeutral", "BlackLevel", "WhiteLevel"):
                    if tag in before:
                        self.assertEqual(after.get(tag), before[tag], tag)
                self.export(compressed, "roundtrip.png")

    def test_camera_raw_conversion(self):
        for name in ("TEST1.ARW", "TEST5.ORF"):
            with self.subTest(source=name):
                output, _ = self.export(self.fixture(name), "converted.dng")
                info = self.metadata(output)
                self.assertEqual(info["Compression"], 52546)
                self.assertEqual(info["PhotometricInterpretation"], 32803)
                self.assertIn("ColorMatrix1", info)
                self.assertIn("AsShotNeutral", info)
                before = self.metadata(self.fixture(name))
                if before.get("Make") == "SONY":
                    self.assertEqual(info.get("Make"), "SONY")
                    if "ShutterCount" in before:
                        self.assertEqual(info.get("ShutterCount"), before["ShutterCount"])
                for tag in ("DateTimeOriginal", "ExposureTime", "ISO", "FNumber"):
                    # An unknown aperture recorded as zero may be omitted.
                    if tag == "FNumber" and before.get(tag) == 0:
                        continue
                    if tag in before:
                        self.assertEqual(info.get(tag), before[tag], tag)
                self.export(output, "roundtrip.png")

    def test_xtrans_roundtrip(self):
        source = INTEGRATION / "images/mire1-xtrans.raf"
        uncompressed, _ = self.export(source, "xtrans-original.dng", compression=0)
        compressed, _ = self.export(source, "xtrans-jxl.dng")
        decoded, _ = self.export(compressed, "xtrans-decoded.dng", compression=0)
        self.assertEqual(raw_samples(uncompressed), raw_samples(decoded))
        before, after = self.metadata(uncompressed), self.metadata(compressed)
        self.assertEqual(after["CFARepeatPatternDim"], "6 6")
        self.assertNotIn("RowInterleaveFactor", after)
        self.assertNotIn("ColumnInterleaveFactor", after)
        for tag in ("CFAPattern2", "ActiveArea", "DefaultCropOrigin", "DefaultCropSize",
                    "ColorMatrix1", "AsShotNeutral", "BlackLevel", "WhiteLevel"):
            self.assertEqual(before[tag], after[tag], tag)
        self.export(compressed, "xtrans-render.png")

    def test_xmp_mask_sidecar(self):
        fixture = INTEGRATION / "0181-external-raster-mask/external-raster-mask"
        source = self.work / "source.arw"
        shutil.copyfile(INTEGRATION / "images/hlrecovery.arw", source)
        source_data = source.with_suffix(".arw.dtdata")
        shutil.copyfile(fixture.with_suffix(".dtdata"), source_data)
        xmp = fixture.with_suffix(".xmp")

        cloned, _ = self.export(source, "clone.dng", xmp=xmp, clone_xmp="true")
        clone_data = cloned.with_suffix(".dng.dtdata")
        self.assertEqual(source_data.read_bytes(), clone_data.read_bytes())
        ns = "{http://darktable.sf.net/}"
        clone_rows = list(ET.parse(cloned.with_suffix(".dng.xmp")).iter())
        self.assertTrue(any(row.get(ns + "operation") == "rasterfile"
                            and row.get(ns + "enabled") == "1" for row in clone_rows))
        self.export(cloned, "mask-render.png")

        cropped, _ = self.export(source, "partial.dng", xmp=xmp,
                                 clone_xmp="true", consider_crop="true")
        self.assertFalse(cropped.with_suffix(".dng.dtdata").exists())
        crop_rows = list(ET.parse(cropped.with_suffix(".dng.xmp")).iter())
        rasterfile = [row for row in crop_rows if row.get(ns + "operation") == "rasterfile"]
        self.assertTrue(rasterfile)
        for row in rasterfile:
            self.assertEqual(row.get(ns + "enabled"), "0")
            self.assertEqual(row.get(ns + "params"), "")

    def test_preview_and_threading(self):
        samples = []
        previews = []
        for threads in (1, 4):
            with self.subTest(threads=threads):
                self.threads = threads
                output, _ = self.export(self.fixture("TEST6.dng"), "preview.dng", preview_size=25)
                metadata = subprocess.run([EXIFTOOL, "-j", "-G1", "-n", str(output)],
                                          capture_output=True, text=True, timeout=60)
                self.assertEqual(metadata.returncode, 0, metadata.stderr)
                info = json.loads(metadata.stdout)[0]
                self.assertEqual(info["IFD0:ImageWidth"], 256)
                self.assertEqual(info["SubIFD:Compression"], 52546)
                preview = subprocess.run([EXIFTOOL, "-b", "-PreviewImage", str(output)],
                                         capture_output=True, timeout=60)
                self.assertEqual(preview.returncode, 0, preview.stderr)
                self.assertTrue(preview.stdout.startswith(b"\xff\xd8"), "missing JPEG preview")
                previews.append(hashlib.sha256(preview.stdout).digest())
                self.export(output, "render.png")
                decoded, _ = self.export(output, "decoded.dng", compression=0)
                samples.append(raw_samples(decoded))
        self.assertEqual(samples[0], samples[1])
        self.assertEqual(previews[0], previews[1], "thread count changed the generated preview")

    def test_compression_and_versions(self):
        source = FIXTURES / "TEST6.dng"
        if not source.is_file():
            source = INTEGRATION / "images/hlrecovery.arw"
        for target, modes in ((0, (0, 1)), (1, (0, 1, 3)), (2, (0, 1, 2, 3, 4))):
            for mode in modes:
                with self.subTest(target=target, compression=mode):
                    output, _ = self.export(source, "encoded.dng", target, mode)
                    info = self.metadata(output)
                    # DNGVersion identifies the writer's format; compatibility is DNGBackwardVersion.
                    backward = tuple(map(int, info["DNGBackwardVersion"].split()))
                    self.assertLessEqual(backward, ((1, 1, 0, 0), (1, 4, 0, 0), (1, 7, 1, 0))[target])
                    self.assertEqual(info["PhotometricInterpretation"], 34892 if mode == 3 else 32803)
                    expected = 1 if mode == 0 else (52546 if target == 2 else (34892 if mode == 3 else 7))
                    self.assertEqual(info["Compression"], expected)
                    if mode == 2:
                        self.assertIn("TileWidth", info)
                        self.assertIn("TileLength", info)
                    if mode == 4:
                        self.assertEqual(info["RowsPerStrip"], info["ImageHeight"])
                        self.assertNotIn("TileWidth", info)
                    for tag in ("RowInterleaveFactor", "ColumnInterleaveFactor"):
                        if target == 2 and mode in (1, 2, 4):
                            self.assertEqual(info[tag], 2)
                        else:
                            self.assertNotIn(tag, info)
                    minimum = (1, 7, 0, 0) if expected == 52546 else ((1, 4, 0, 0) if mode == 3 else (1, 1, 0, 0))
                    self.assertGreaterEqual(backward, minimum)
                    self.export(output, "roundtrip.png")

    def test_crop_and_xmp(self):
        params = struct.pack("<4f2i", 0.25, 0.25, 0.75, 0.75, 0, 1).hex()
        xmp = self.work / "crop.xmp"
        xmp.write_text(f'''<x:xmpmeta xmlns:x="adobe:ns:meta/">
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description xmlns:darktable="http://darktable.sf.net/" darktable:xmp_version="5"
 darktable:history_end="1" darktable:iop_order_version="4">
<darktable:history><rdf:Seq><rdf:li darktable:num="0" darktable:operation="crop"
 darktable:enabled="1" darktable:modversion="3" darktable:params="{params}"
 darktable:multi_priority="0" darktable:multi_name=""/>
</rdf:Seq></darktable:history></rdf:Description></rdf:RDF></x:xmpmeta>''')
        source = self.fixture("TEST6.dng")
        output, _ = self.export(source, "crop.dng", xmp=xmp, consider_crop="true", clone_xmp="true", crop_extension=0)
        before, after = self.metadata(source), self.metadata(output)
        for dimension in ("ImageWidth", "ImageHeight"):
            self.assertAlmostEqual(after[dimension], before[dimension] / 2, delta=4)
            self.assertEqual(after[dimension] % 2, 0)
        self.assertEqual(after["CFAPattern2"], before["CFAPattern2"])
        sidecar = Path(str(output) + ".xmp")
        self.assertTrue(sidecar.is_file())
        ns = "{http://darktable.sf.net/}"
        for entry in ET.parse(sidecar).iter():
            if entry.get(ns + "operation") == "crop":
                self.assertEqual(entry.get(ns + "enabled"), "0", "crop must not be applied twice")
        self.export(output, "cropped.png")

    def test_reject_invalid_exports(self):
        source = self.fixture("TEST6.dng")
        for target, mode in ((0, 2), (0, 3), (1, 2), (1, 4)):
            with self.subTest(target=target, compression=mode):
                _, log = self.export(source, "invalid.dng", target, mode, succeeds=False)
                self.assertIn("could not export", log)
        rgb, _ = self.export(source, "render.png")
        _, log = self.export(rgb, "invalid.dng", succeeds=False)
        self.assertIn("could not export", log)


if __name__ == "__main__":
    unittest.main()
