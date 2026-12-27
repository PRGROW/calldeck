"""End-to-end validation suite for the built CallDeck.streamDeckPlugin archive."""

from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import unittest
import zipfile
from PIL import Image

from build_plugin import DEVICES, LAYOUTS, PLUGIN_UUID, sd_v2_folder_id

ROOT = Path(__file__).resolve().parent.parent
PKG_PATH = ROOT / "dist" / "CallDeck.streamDeckPlugin"
PREFIX = f"{PLUGIN_UUID}.sdPlugin/"


class TestCallDeckPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert PKG_PATH.exists(), f"Missing built package: {PKG_PATH}"
        cls.zf = zipfile.ZipFile(PKG_PATH, "r")
        cls.names = set(cls.zf.namelist())
        cls.manifest = json.loads(cls.zf.read(f"{PREFIX}manifest.json").decode("utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.zf.close()

    def test_archive_integrity(self):
        self.assertIsNone(self.zf.testzip())

    def test_manifest_and_core_files(self):
        m = self.manifest
        self.assertEqual(m["UUID"], PLUGIN_UUID)
        self.assertEqual(m["Version"], "1.2.1.0")
        self.assertEqual(m["SDKVersion"], 3)
        self.assertEqual(m["Nodejs"]["Version"], "24")
        self.assertEqual(m["CodePath"], "bin/plugin.mjs")
        self.assertEqual(m["PropertyInspectorPath"], "ui/pi.html")
        self.assertEqual(len(m["Actions"]), 8)
        self.assertEqual(len(m["Profiles"]), 10)

        for rel in [
            "bin/plugin.mjs",
            "bin/detector.mjs",
            "bin/icons.mjs",
            "bin/call-bridge.exe",
            "layouts/audio-dial.json",
            "ui/pi.html",
            "ui/pi.js",
        ]:
            self.assertIn(f"{PREFIX}{rel}", self.names, f"Missing {rel}")

        layout = json.loads(self.zf.read(f"{PREFIX}layouts/audio-dial.json").decode("utf-8"))
        item_keys = {it["key"] for it in layout["items"]}
        self.assertEqual(item_keys, {"title", "icon", "value", "indicator"})

        exe_bytes = self.zf.read(f"{PREFIX}bin/call-bridge.exe")
        self.assertGreater(len(exe_bytes), 2048)
        self.assertEqual(exe_bytes[:2], b"MZ")

        pi_html = self.zf.read(f"{PREFIX}ui/pi.html").decode("utf-8")
        self.assertIn('id="micTarget"', pi_html)
        self.assertIn('id="restoreFocus"', pi_html)

    def test_windows_bridge_multi_mic_and_missing_target_safety(self):
        if os.name != "nt":
            self.skipTest("Windows-only CallBridge runtime check")
        bridge = ROOT / "plugin" / "bin" / "call-bridge.exe"
        self.assertTrue(bridge.exists())

        # Default "all" target returns valid schema with enumerated mics list
        res = subprocess.run([str(bridge), "--once"], capture_output=True, text=True, timeout=10, check=True)
        snap = json.loads(res.stdout.strip().splitlines()[-1])
        self.assertEqual(snap["micTarget"], "all")
        self.assertIsInstance(snap["mics"], list)
        self.assertIn("micCount", snap)
        self.assertIn("micMutedCount", snap)
        self.assertIn("micActiveName", snap)
        self.assertFalse(snap["micTargetMissing"])
        # Strict truth invariant: micMuted can ONLY be True when every targeted mic is muted
        if snap["micCount"] == 0:
            self.assertFalse(snap["micMuted"])
        else:
            self.assertEqual(snap["micMuted"], snap["micMutedCount"] == snap["micCount"])

        # Nonexistent specific mic ID must NEVER silently fall back or falsely report MUTED
        res_missing = subprocess.run(
            [str(bridge), "--once", "--target", "{0.0.1.00000000}.{00000000-0000-0000-0000-000000000000}"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        snap_missing = json.loads(res_missing.stdout.strip().splitlines()[-1])
        self.assertFalse(snap_missing["micAvailable"])
        self.assertFalse(snap_missing["micMuted"])
        self.assertTrue(snap_missing["micTargetMissing"])
        self.assertEqual(snap_missing["micCount"], 0)

        # Legacy preset targets must still work cleanly
        for preset in ("default_comm", "default_console"):
            res_p = subprocess.run(
                [str(bridge), "--once", "--target", preset],
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
            snap_p = json.loads(res_p.stdout.strip().splitlines()[-1])
            self.assertEqual(snap_p["micTarget"], preset)
            self.assertFalse(snap_p["micTargetMissing"])

    def test_all_manifest_icons_exist_1x_and_2x(self):
        m = self.manifest
        icon_bases = [m["Icon"], m["CategoryIcon"]]
        for act in m["Actions"]:
            icon_bases.append(act["Icon"])
            for st in act["States"]:
                icon_bases.append(st["Image"])

        for base in icon_bases:
            for suffix in (".png", "@2x.png"):
                arc = f"{PREFIX}{base}{suffix}"
                self.assertIn(arc, self.names, f"Missing icon {arc}")
                img = Image.open(BytesIO(self.zf.read(arc)))
                self.assertGreater(img.width, 0)
                self.assertGreater(img.height, 0)

    def test_all_10_bundled_profiles_have_all_live_actions_and_valid_keys(self):
        expected_keypad_uuids = {a["UUID"] for a in self.manifest["Actions"] if "Keypad" in a["Controllers"]}
        expected_encoder_uuids = {a["UUID"] for a in self.manifest["Actions"] if "Encoder" in a["Controllers"]}
        for prof_entry in self.manifest["Profiles"]:
            prof_rel = f"{prof_entry['Name']}.streamDeckProfile"
            arc = f"{PREFIX}{prof_rel}"
            self.assertIn(arc, self.names, f"Missing bundled profile {arc}")

            dev_id = next(k for k, v in DEVICES.items() if v["type"] == prof_entry["DeviceType"])
            is_mac = "(macOS)" in prof_entry["Name"]
            expected_pages = len(LAYOUTS[dev_id])

            with zipfile.ZipFile(BytesIO(self.zf.read(arc)), "r") as pz:
                self.assertIsNone(pz.testzip())
                pnames = set(pz.namelist())
                root_manifests = [n for n in pnames if n.endswith(".sdProfile/manifest.json")]
                self.assertEqual(len(root_manifests), 1)
                root_path = root_manifests[0]
                sd_root = root_path[: -len("manifest.json")]
                rm = json.loads(pz.read(root_path).decode("utf-8"))

                self.assertEqual(rm["Version"], "2.0")
                self.assertEqual(rm["InstalledByPluginUUID"], PLUGIN_UUID)
                self.assertEqual(rm["Device"]["Model"], DEVICES[dev_id]["model"])

                page_uuids = rm["Pages"]["Pages"]
                self.assertEqual(len(page_uuids), expected_pages)

                def_folder = sd_v2_folder_id(rm["Pages"]["Default"])
                self.assertIn(f"{sd_root}Profiles/{def_folder}/manifest.json", pnames)

                found_keypad = set()
                found_encoder = set()
                for idx, puuid in enumerate(page_uuids):
                    pfolder = sd_v2_folder_id(puuid)
                    pm = json.loads(pz.read(f"{sd_root}Profiles/{pfolder}/manifest.json").decode("utf-8"))
                    actions = pm["Controllers"][0]["Actions"]
                    self.assertEqual(len(actions), DEVICES[dev_id]["cols"] * DEVICES[dev_id]["rows"])

                    checked_static_img = False
                    for coord, act in actions.items():
                        st0 = act["States"][0]
                        if act["UUID"] in expected_keypad_uuids:
                            # Live plugin actions MUST NOT set a profile-level custom "Image"
                            # or Stream Deck will block dynamic setImage() updates!
                            self.assertNotIn(
                                "Image",
                                st0,
                                f"Live action {act['UUID']} in {prof_rel} must not set custom State.Image",
                            )
                            found_keypad.add(act["UUID"])
                        else:
                            img_rel = st0["Image"]
                            img_arc = f"{sd_root}Profiles/{pfolder}/{img_rel}"
                            self.assertIn(img_arc, pnames, f"Missing image {img_arc}")
                            if not checked_static_img:
                                im = Image.open(BytesIO(pz.read(img_arc)))
                                self.assertEqual(im.size, (144, 144))
                                checked_static_img = True
                            if act["UUID"] == "com.elgato.streamdeck.system.hotkey":
                                hk = act["Settings"]["Hotkeys"][0]
                                if not is_mac:
                                    self.assertGreater(hk["VKeyCode"], 0)
                                self.assertGreater(hk["QTKeyCode"], 0)

                    if dev_id == "plus":
                        enc_ctrl = next((c for c in pm["Controllers"] if c["Type"] == "Encoder"), None)
                        self.assertIsNotNone(enc_ctrl, f"Missing Encoder controller in {prof_rel}")
                        for act in enc_ctrl["Actions"].values():
                            if act["UUID"] in expected_encoder_uuids:
                                found_encoder.add(act["UUID"])

                self.assertEqual(found_keypad, expected_keypad_uuids, f"Missing live keypad actions in {prof_rel}")
                if dev_id == "plus":
                    self.assertEqual(found_encoder, expected_encoder_uuids, f"Missing live encoder actions in {prof_rel}")


if __name__ == "__main__":
    unittest.main()
