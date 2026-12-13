# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the acquisition workflow with simulated read-only USB responses."""

import importlib.util
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/acquire-device-inputs.py'
spec = importlib.util.spec_from_file_location('acquire_device', SCRIPT)
acquire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acquire)


class AcquisitionTest(unittest.TestCase):
    def test_scatter_offsets_used_for_readback(self):
        self.assertEqual(acquire.PARTITIONS,
                         {'UBOOT': (80128, 768), 'BOOTIMG': (80896, 12288),
                          'ANDROID': (556032, 2097152)})

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.inputs = self.root / 'inputs'
        self.inputs.mkdir()
        self.build = self.root / 'build'
        self.config = self.root / 'device.env'
        self.cid = bytes(range(16))
        self.da_cid = (self.cid[4:8] + self.cid[:4] + self.cid[12:16] + self.cid[8:12]).hex()
        self.commands = []
        for name, value in (('INPUTS', self.inputs), ('BUILD', self.build),
                            ('CONFIG', self.config), ('MTK', Path(sys.executable)),
                            ('PYTHON', Path(sys.executable)),
                            ('PINNED_DA', Path(sys.executable))):
            patcher = patch.object(acquire, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(acquire, 'reconnect', lambda: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def simulate(self, label, command, output, log, timeout):
        self.commands.append(command)
        log.parent.mkdir(parents=True, exist_ok=True)
        lines = [f'm_emmc_cid = {self.da_cid}']
        if label == 'Preloader':
            data = bytearray(acquire.BOOT1_SIZE)
            data[:9] = b'EMMC_BOOT'
            data[100:116] = b'MTK_BLOADER_INFO'
            output.write_bytes(data)
        elif label == 'UBOOT + BOOTIMG':
            lk = output.parent / 'lk.bin'
            with lk.open('wb') as stream:
                stream.write(bytes.fromhex('88168858'))
                stream.truncate(acquire.UBOOT_SIZE)
            with output.open('wb') as stream:
                header = bytearray(64)
                header[:8] = b'ANDROID!'
                header[48:51] = b'249'
                stream.write(header)
                stream.truncate(acquire.BOOTIMG_SIZE)
            lines += [f'Dumped sector {acquire.PARTITIONS[name][0]} with sector count '
                      f'{acquire.PARTITIONS[name][1]} as {output}'
                      for name in ('UBOOT', 'BOOTIMG')]
        else:
            self.assertEqual(label, 'ANDROID')
            with output.open('wb') as stream:
                stream.truncate(acquire.ANDROID_SIZE)
            sector, count = acquire.PARTITIONS['ANDROID']
            lines.append(f'Dumped sector {sector} with sector count {count} as {output}')
        log.write_text('\n'.join(lines) + '\n')
        return self.cid.hex()

    @staticmethod
    def fake_firmware(system, destination):
        destination.mkdir()
        hashes = {}
        for name in acquire.names():
            data = f'synthetic {name}'.encode()
            (destination / name).write_bytes(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
        return hashes

    def test_complete_read_uses_only_read_commands_and_keeps_only_inputs(self):
        with patch.object(acquire, 'run_mtk', side_effect=self.simulate), \
             patch.object(acquire, 'firmware_from_system', side_effect=self.fake_firmware), \
             patch.object(sys, 'argv', [str(SCRIPT)]):
            acquire.main()
        self.assertEqual([command[2] for command in self.commands], ['ro', 'r', 'r'])
        self.assertEqual(self.commands[0][3:5], ['0x0', hex(acquire.BOOT1_SIZE)])
        self.assertIn('--parttype', self.commands[0])
        self.assertEqual(self.commands[1][3], 'UBOOT,BOOTIMG')
        self.assertEqual(self.commands[2][3], 'ANDROID')
        self.assertEqual((self.inputs / 'device-boot.img').stat().st_size, acquire.BOOTIMG_SIZE)
        self.assertEqual(len(list((self.inputs / 'firmware').iterdir())), 6)
        self.assertFalse(any(self.inputs.glob('**/android.img')))
        self.assertIn(self.cid.hex(), self.config.read_text())
        acquire.verify_existing_firmware()

    def test_cid_change_stops_before_publishing_inputs(self):
        def changed(label, command, output, log, timeout):
            result = self.simulate(label, command, output, log, timeout)
            return 'f' * 32 if label == 'UBOOT + BOOTIMG' else result
        with patch.object(acquire, 'run_mtk', side_effect=changed), \
             patch.object(sys, 'argv', [str(SCRIPT), '--boot-only']), \
             patch.object(acquire, 'verify_existing_firmware'):
            with self.assertRaisesRegex(SystemExit, 'Different eMMC CID'):
                acquire.main()
        self.assertFalse((self.inputs / 'device-boot.img').exists())
        self.assertFalse(self.config.exists())

    def test_da_cid_word_order_matches_sysfs_format(self):
        log = self.root / 'cid.log'
        log.write_text(f'm_emmc_cid = {self.da_cid}\n')
        self.assertEqual(acquire.normal_cid(log), self.cid.hex())

    def test_mtk_state_stays_in_private_log_directory(self):
        runner = self.root / 'fake-mtk.py'
        runner.write_text('from pathlib import Path\n'
                          'import sys\n'
                          "Path('.state').write_text('private')\n"
                          'Path(sys.argv[2]).write_bytes(b"read")\n'
                          'print("m_emmc_cid = " + sys.argv[1])\n')
        logs = self.build / 'device-acquisition' / 'test'
        logs.mkdir(parents=True)
        output = self.root / 'result.bin'
        cid = acquire.run_mtk('simulated', [sys.executable, str(runner),
                                             self.da_cid, str(output)],
                              output, logs / 'mtk.log', 15)
        self.assertEqual(cid, self.cid.hex())
        self.assertTrue((logs / '.state').is_file())
        self.assertFalse((acquire.REPO / '.state').exists())

    def test_replace_refuses_unidentified_existing_inputs(self):
        (self.inputs / 'device-boot.img').write_bytes(b'old')
        with patch.object(sys, 'argv', [str(SCRIPT), '--boot-only', '--replace']), \
             patch.object(acquire, 'verify_existing_firmware'):
            with self.assertRaisesRegex(SystemExit, 'no recorded CID'):
                acquire.main()
        self.assertEqual((self.inputs / 'device-boot.img').read_bytes(), b'old')


if __name__ == '__main__':
    unittest.main()
