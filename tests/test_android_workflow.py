import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import android_tools as a


class WorkflowTests(unittest.TestCase):
    @patch.object(a,'adb')
    @patch.object(a,'installed',return_value=True)
    @patch.object(a,'check_device')
    def test_launch_only_resolved_sky_tv_activity(self, check, installed, adb):
        adb.side_effect=['br.com.skymais/.MainActivity','Status: ok']
        a.launch_sky('selected-device')
        self.assertEqual(adb.call_args.args[-1],'br.com.skymais/.MainActivity')

    @patch.object(a,'adb')
    @patch.object(a,'installed',return_value=False)
    @patch.object(a,'check_device')
    def test_missing_package_blocks_launch(self, check, installed, adb):
        with self.assertRaises(RuntimeError):
            a.launch_sky('selected-device')
        adb.assert_not_called()

    @patch.object(a,'adb',return_value='other.package/.MainActivity')
    @patch.object(a,'installed',return_value=True)
    @patch.object(a,'check_device')
    def test_other_package_blocks_launch(self, check, installed, adb):
        with self.assertRaises(RuntimeError):
            a.launch_sky('selected-device')
        self.assertEqual(adb.call_count,1)

    @patch.object(a,'adb',return_value='Error: Activity not started')
    @patch.object(a,'check_device')
    @patch.object(a,'confirmation')
    def test_store_failure_is_not_success(self, confirmation, check, adb):
        with self.assertRaises(RuntimeError):
            a.open_store('selected-device',{'play_store_present':True})

    def test_unsigned_install_blocks(self):
        from argparse import Namespace
        with self.assertRaises(RuntimeError):
            a.verified_install('selected-device',Namespace(apk=None,sha256=None,cert_sha256=None),{})


if __name__=='__main__':
    unittest.main()
