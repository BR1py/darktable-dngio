"""Exercise libdngio import through darktable-cli."""

import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageStat


CLI = os.environ.get("DARKTABLE_CLI")
FIXTURES = Path(os.environ.get("APPLE_DNG_DIR") or os.environ.get("DNGIO_FIXTURE_DIR")
                or Path(__file__).parent / "fixtures")
DT = "{http://darktable.sf.net/}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
XMP = "{adobe:ns:meta/}"

for prefix, namespace in (("x", XMP), ("rdf", RDF), ("darktable", DT)):
    ET.register_namespace(prefix, namespace[1:-1])

def opcodes(*items):
    return struct.pack(">I", len(items)) + b"".join(
        struct.pack(">4I", opcode, 0x01060000 if opcode == 14 else 0x01030000, 0, len(parameters))
        + parameters
        for opcode, parameters in items
    )

def gain_map(width, height, planes, gains):
    return 9, struct.pack(">10I4dI4f", 0, 0, height, width, 0, planes, 1, 1, 2, 2,
                         1.0, 1.0, 0.0, 0.0, 1, *gains)

def linear_dng(path, corrected, extra=(), stage1=False, trim_stage=None, mosaic=False):
    width, height = 192, 128
    pixels = b"".join(struct.pack("<HHH", 10000 + 32 * x, 12000 + 32 * y, 15000 + 16 * x)
                       for y in range(height) for x in range(width))
    # Each entry is (TIFF field type, count, little-endian data).
    def short(*values):
        return 3, len(values), struct.pack("<" + "H"*len(values), *values)
    def long(*values):
        return 4, len(values), struct.pack("<" + "I"*len(values), *values)
    def string(value):
        return 2, len(value) + 1, value + b"\0"
    def bytes_field(values, field_type=1):
        return field_type, len(values), values
    tags = {
        254: long(0), 256: long(width), 257: long(height),
        258: short(16, 16, 16), 259: short(1), 262: short(34892),
        271: string(b"Apple"), 272: string(b"iPhone 14 Pro"),
        273: long(0), 274: short(1), 277: short(3), 278: long(height),
        279: long(len(pixels)), 284: short(1),
        50706: bytes_field(b"\x01\x04\x00\x00"),
        50707: bytes_field(b"\x01\x03\x00\x00"),
        50708: string(b"Apple iPhone 14 Pro"),
        50717: long(65535, 65535, 65535),
        50721: (10, 9, struct.pack("<18i", 7,10, -1,10, -1,10,
                                   -3,10, 15,10, 1,10, -1,10, 2,10, 8,10)),
        50728: (5, 3, struct.pack("<6I", 1,2, 1,1, 2,3)),
        50778: short(21),
    }
    if mosaic:
        pixels = b"".join(struct.pack("<H", 10000 + 32 * x + 24 * y)
                          for y in range(height) for x in range(width))
        tags.update({258: short(16), 262: short(32803), 277: short(1), 279: long(len(pixels)),
                     33421: short(2, 2), 33422: bytes_field(b"\x00\x01\x01\x02"),
                     50710: bytes_field(b"\x00\x01\x02"), 50711: short(1),
                     50717: long(65535), 50829: long(0, 0, height, width)})
    if corrected:
        if any(opcode == 14 for opcode, _ in extra):
            tags[50706] = tags[50707] = bytes_field(b"\x01\x06\x00\x00")
        tags[51009] = bytes_field(opcodes(gain_map(width, height, 1 if mosaic else 3, (1.15, 1.15, 1.15, 1.15))), 7)
        tags[51022] = bytes_field(opcodes(gain_map(width, height, 3, (1.2, 1.2, 1.2, 1.2)),
                                         (3, struct.pack(">7d", 0.4, 0, 0, 0, 0, 0.5, 0.5)), *extra), 7)
    if stage1 == "polynomial":
        polynomial = struct.pack(">9I2d", 0, 0, height, width, 0, 3, 1, 1, 1, 17.0, 1.05)
        tags[51008] = bytes_field(opcodes((8, polynomial)), 7)
    elif stage1 == "gainmap":
        tags[51008] = bytes_field(opcodes(gain_map(width, height, 3, (1.05,) * 4)), 7)
    if trim_stage:
        trim = (6, struct.pack(">4I", 1, 3, height - 1, width - 1))
        tags[{1: 51008, 2: 51009, 3: 51022}[trim_stage]] = bytes_field(opcodes(trim), 7)
    offset = 8 + 2 + 12 * len(tags) + 4
    payload = bytearray()
    entries = []
    for tag, (kind, count, data) in sorted(tags.items()):
        if len(data) > 4:
            value = struct.pack("<I", offset + len(payload))
            payload.extend(data)
            if len(payload) % 2:
                payload.append(0)
        else:
            value = data.ljust(4, b"\0")
        entries.append(struct.pack("<HHI", tag, kind, count) + value)
    entries[sorted(tags).index(273)] = struct.pack("<HHII", 273, 4, 1, offset + len(payload))
    path.write_bytes(b"II*\0\x08\0\0\0" + struct.pack("<H", len(tags))
                     + b"".join(entries) + b"\0"*4 + payload + pixels)

def corrections_xmp(path, gainmap, lens_enabled):
    # Reuse the upstream embedded lens history so the test enables the actual
    # lens correction method, including its legacy parameter conversion.
    integration = Path(__file__).resolve().parents[2] / "src/tests/integration"
    reference = next(integration.glob("0146-lens-metadata-xtransIV-modversion-7/*.xmp"))
    lens = next(el.attrib.copy() for el in ET.parse(reference).iter(RDF + "li")
                if el.get(DT + "operation") == "lens")
    lens.update({DT + "num": "1", DT + "enabled": str(int(lens_enabled))})
    root = ET.Element(XMP + "xmpmeta")
    description = ET.SubElement(ET.SubElement(root, RDF + "RDF"), RDF + "Description", {
        RDF + "about": "", DT + "xmp_version": "4", DT + "history_end": "2",
        DT + "iop_order_version": "2",
    })
    history = ET.SubElement(ET.SubElement(description, DT + "history"), RDF + "Seq")
    rawparams = struct.pack("<4i5H2xi", 0, 0, 0, 0, 0, 0, 0, 0, 65535, int(gainmap))
    attrs = {"num": "0", "operation": "rawprepare", "enabled": "1", "modversion": "2",
             "params": rawparams.hex(), "multi_priority": "0", "blendop_version": "0"}
    ET.SubElement(history, RDF + "li", {DT + key: value for key, value in attrs.items()})
    ET.SubElement(history, RDF + "li", lens)
    ET.ElementTree(root).write(path, encoding="UTF-8", xml_declaration=True)


@unittest.skipUnless(CLI, "set DARKTABLE_CLI to the darktable-cli under test")
class DngImportTests(unittest.TestCase):
    def render(self, source, xmp=None, succeeds=True):
        with tempfile.TemporaryDirectory(prefix="dt-dng-render-") as directory:
            work = Path(directory)
            output = work / "render.png"
            inputs = [str(source)] + ([str(xmp)] if xmp else [])
            result = subprocess.run(
                [CLI, *inputs, str(output), "--width", "256", "--height", "256",
                 "--core", "--configdir", str(work / "config"), "--cachedir", str(work / "cache"),
                 "--disable-opencl", "-t", "2", "-d", "imageio", "-d", "pipe",
                 "--conf", "write_sidecar_files=never"],
                capture_output=True, text=True, timeout=180, check=False,
            )
            log = result.stdout + result.stderr
            if not succeeds:
                self.assertNotEqual(result.returncode, 0, log)
                self.assertFalse(output.is_file(), log)
                self.assertIn("unsupported native DNG layout or corrections", log)
                return None, log
            self.assertEqual(result.returncode, 0, log)
            self.assertTrue(output.is_file(), log)
            with Image.open(output) as image:
                return image.convert("RGB"), log

    def test_decoded_gain_maps_and_vignette_are_not_repeated(self):
        with tempfile.TemporaryDirectory(prefix="dt-dng-opcodes-") as directory:
            work = Path(directory)
            plain = work / "plain.dng"
            corrected = work / "corrected.dng"
            linear_dng(plain, False)
            linear_dng(corrected, True)
            disabled = work / "off.xmp"
            gainmap = work / "gainmap.xmp"
            lens = work / "lens.xmp"
            corrections_xmp(disabled, False, False)
            corrections_xmp(gainmap, True, False)
            corrections_xmp(lens, False, True)

            baseline, plain_log = self.render(plain, disabled)
            self.assertIn("native uncompressed DNG", plain_log)
            baked, log = self.render(corrected, disabled)
            gainmap_render, gainmap_log = self.render(corrected, gainmap)
            lens_render, lens_log = self.render(corrected, lens)
            self.assertIn("native uncompressed DNG, OpcodeList2=1 OpcodeList3=1", log)
            self.assertIn("OpcodeList3 GainMap parsed", gainmap_log)
            self.assertNotIn("dng gainmap", gainmap_log)
            self.assertRegex(lens_log, r"modules:[^\n]*\blens\b")
            self.assertIsNotNone(ImageChops.difference(baseline, baked).getbbox())
            self.assertIsNone(ImageChops.difference(baked, gainmap_render).getbbox())
            self.assertIsNone(ImageChops.difference(baked, lens_render).getbbox())

    def test_camera_fixtures(self):
        cases = [
            ("apple-proraw-ljpeg-linear-12bit.dng", "lossless JPEG", 0),
            ("apple-proraw-jxl-linearization.dng", "JPEG XL", 40),
            ("TEST2_lossy_dng_converter.dng", "JPEG XL", 0),
            ("apple-mosaic-ljpeg-16bit.dng", None, 0),
        ]
        for name, codec, min_brightness in cases:
            with self.subTest(name=name):
                source = FIXTURES / name
                if not source.is_file():
                    self.skipTest(f"fixture unavailable: {source}")
                image, log = self.render(source)
                if codec:
                    self.assertIn(f"native {codec} DNG", log)
                else:
                    self.assertIn("[rawspeed_open]", log)
                self.assertGreater(sum(ImageStat.Stat(image).mean) / 3, min_brightness)

    def test_jpeg_xl_mosaic(self):
        for variable, stage2 in (("DNGIO_JXL_FIXTURE", 1), ("DNGIO_JXL_LOSSLESS_FIXTURE", 0)):
            with self.subTest(fixture=variable):
                source = os.environ.get(variable)
                if not source:
                    self.skipTest(f"set {variable} to a mosaic JPEG XL DNG fixture")
                image, log = self.render(Path(source))
                self.assertIn(f"native JPEG XL DNG, OpcodeList2={stage2} OpcodeList3=0", log)
                self.assertRegex(log, r"modules:[^\n]*\bdemosaic\b")
                self.assertGreater(sum(ImageStat.Stat(image).mean) / 3, 0)

    def test_native_mosaic_dng(self):
        for name in ("TEST6.dng", "TEST2.lossy-d0.50-3ev.dng"):
            with self.subTest(name=name):
                source = FIXTURES / name
                if not source.is_file():
                    self.skipTest(f"fixture unavailable: {source}")
                image, log = self.render(source)
                self.assertIn("native JPEG XL DNG", log)
                self.assertRegex(log, r"modules:[^\n]*\bdemosaic\b")
                self.assertGreater(sum(ImageStat.Stat(image).mean) / 3, 0)

    def test_jpeg_xl_mosaic_gain_maps(self):
        source = os.environ.get("DNGIO_JXL_GAINMAP_FIXTURE")
        if not source:
            self.skipTest("set DNGIO_JXL_GAINMAP_FIXTURE to a mosaic JPEG XL DNG with both gain maps")
        with tempfile.TemporaryDirectory(prefix="dt-dng-cfa-") as directory:
            work = Path(directory)
            disabled, enabled = work / "off.xmp", work / "on.xmp"
            corrections_xmp(disabled, False, False)
            corrections_xmp(enabled, True, False)
            baked, _ = self.render(Path(source), disabled)
            history, log = self.render(Path(source), enabled)
            self.assertIn("native JPEG XL DNG, OpcodeList2=1 OpcodeList3=0", log)
            self.assertIn("OpcodeList2 GainMap parsed", log)
            self.assertRegex(log, r"dng gainmap[^\n]*\bdemosaic\b[^\n]*OpcodeList3")
            self.assertIsNone(ImageChops.difference(baked, history).getbbox())

    def test_linear_stage3_warps(self):
        cases = (
            (1, struct.pack(">I8d", 1, 1, 0.18, -0.02, 0, 0.01, -0.02, 0.5, 0.5)),
            (2, struct.pack(">I6d", 1, 1, 0.14, 0, 0, 0.5, 0.5)),
            (14, struct.pack(">I21dI", 1, 1, -0.08, 0.04, *([0] * 12),
                             0.01, -0.01, 0.03, 0.92, 0.5, 0.5, 1)),
        )
        with tempfile.TemporaryDirectory(prefix="dt-native-warps-") as directory:
            for warp in cases:
                with self.subTest(opcode=warp[0]):
                    source = Path(directory) / f"warp-{warp[0]}.dng"
                    linear_dng(source, True, (warp,))
                    _, log = self.render(source)
                    self.assertIn("native uncompressed DNG, OpcodeList2=1 OpcodeList3=1", log)

    def test_mosaic_stage3(self):
        with tempfile.TemporaryDirectory(prefix="dt-native-mosaic-stage3-") as directory:
            source = Path(directory) / "mosaic.dng"
            trim = (6, struct.pack(">4I", 1, 3, 127, 191))
            linear_dng(source, True, (trim,), mosaic=True)
            image, log = self.render(source)
            self.assertIn("native uncompressed DNG, OpcodeList2=1 OpcodeList3=1", log)
            self.assertEqual(image.size, (188, 126))
            self.assertGreater(sum(ImageStat.Stat(image).mean), 0)

    def test_unsupported_required_opcode(self):
        with tempfile.TemporaryDirectory(prefix="dt-native-unknown-opcode-") as directory:
            source = Path(directory) / "unknown.dng"
            linear_dng(source, True, ((32767, b""),))
            self.render(source, succeeds=False)

    def test_stage1_corrections(self):
        with tempfile.TemporaryDirectory(prefix="dt-stage1-") as directory:
            for opcode in ("polynomial", "gainmap"):
                with self.subTest(opcode=opcode):
                    source = Path(directory) / f"{opcode}.dng"
                    linear_dng(source, False, stage1=opcode)
                    _, log = self.render(source)
                    self.assertIn("native uncompressed DNG", log)

    def test_trim_bounds(self):
        with tempfile.TemporaryDirectory(prefix="dt-trim-bounds-") as directory:
            for stage in (1, 2, 3):
                with self.subTest(stage=stage):
                    source = Path(directory) / f"stage{stage}.dng"
                    linear_dng(source, False, trim_stage=stage)
                    image, log = self.render(source)
                    self.assertIn("native uncompressed DNG", log)
                    self.assertEqual(image.size, (192, 128) if stage == 1 else (188, 126))


if __name__ == "__main__":
    unittest.main()
