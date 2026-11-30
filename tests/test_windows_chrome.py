import os,sys,gc,ctypes,unittest
from ctypes import wintypes as W


@unittest.skipUnless(os.name=='nt','Native Windows title bar')
class WindowChromeTests(unittest.TestCase):
    def tearDown(self):gc.collect()

    def test_dark_caption_attributes_and_native_title_remain(self):
        if sys.getwindowsversion().build<22000:self.skipTest('Windows 11 caption colors')
        import tkinter as tk
        from g2500_aldl.windows_chrome import apply
        root=tk.Tk();root.title('ALDLai test title');root.withdraw();root.update_idletasks()
        try:
            result=apply(root)
            self.assertTrue(result);self.assertTrue(all(value==0 for value in result.values()),result)
            self.assertEqual(root.title(),'ALDLai test title');self.assertFalse(root.overrideredirect())
            user=ctypes.WinDLL('user32');user.GetAncestor.argtypes=[W.HWND,W.UINT];user.GetAncestor.restype=W.HWND
            hwnd=user.GetAncestor(root.winfo_id(),2)
            dwm=ctypes.WinDLL('dwmapi');dwm.DwmGetWindowAttribute.argtypes=[W.HWND,W.DWORD,ctypes.c_void_p,W.DWORD]
            for attribute,expected in ((35,0x202020),(36,0xffffff),(33,2)):
                value=W.DWORD();self.assertEqual(dwm.DwmGetWindowAttribute(hwnd,attribute,ctypes.byref(value),ctypes.sizeof(value)),0)
                self.assertEqual(value.value,expected)
        finally:root.destroy()
