import time
import urllib.parse
import pyautogui
import pyperclip
import pythoncom
import win32com.client
import win32con
import win32gui
import win32process
import win32api

def is_explorer_window(hwnd):
    """Checks if the clicked window belongs to Windows File Explorer."""
    try:
        class_name = win32gui.GetClassName(hwnd)
        return class_name in ("CabinetWClass", "ExploreWClass")
    except Exception:
        return False

def get_explorer_path_universal(hwnd):
    """Gets the active folder path from any Windows 10/11 File Explorer window (including multi-tab)."""
    try:
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            try:
                if window.HWND == hwnd:
                    raw_url = window.LocationURL
                    if raw_url and raw_url.startswith("file:///"):
                        return urllib.parse.unquote(raw_url[8:]).replace("/", "\\")
                    folder_path = window.Document.Folder.Self.Path
                    if folder_path and not folder_path.startswith("::{"):
                        return folder_path
            except Exception:
                continue
    except Exception:
        pass

    try:
        old_clip = pyperclip.paste()
        pyperclip.copy("")
        pyautogui.hotkey('alt', 'd')
        time.sleep(0.1)
        pyautogui.hotkey('ctrl', 'c')
        time.sleep(0.1)
        pyautogui.press('esc')
        copied_path = pyperclip.paste().strip()
        pyperclip.copy(old_clip)
        if copied_path and (":\\" in copied_path or copied_path.startswith("\\\\")):
            return copied_path
    except Exception:
        pass

    return None

def force_focus_window(hwnd):
    """Reliably brings the Save dialog back to the front on any Windows PC."""
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        fg_hwnd = win32gui.GetForegroundWindow()
        fg_thread = win32process.GetWindowThreadProcessId(fg_hwnd)[0]
        target_thread = win32process.GetWindowThreadProcessId(hwnd)[0]
        curr_thread = win32api.GetCurrentThreadId()

        if fg_thread != target_thread:
            win32process.AttachThreadInput(curr_thread, fg_thread, True)
            win32process.AttachThreadInput(curr_thread, target_thread, True)
            win32gui.SetForegroundWindow(hwnd)
            win32gui.BringWindowToTop(hwnd)
            win32process.AttachThreadInput(curr_thread, target_thread, False)
            win32process.AttachThreadInput(curr_thread, fg_thread, False)
        else:
            win32gui.SetForegroundWindow(hwnd)
    except Exception:
        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass

def is_save_dialog(hwnd):
    """Detects standard Windows Save / Save As dialogs across different apps and languages."""
    try:
        class_name = win32gui.GetClassName(hwnd)
        title = win32gui.GetWindowText(hwnd).lower()
        # Ignore the "Confirm Save As" overwrite popup so it doesn't re-trigger
        if "confirm" in title:
            return False
        if class_name == "#32770" and any(word in title for word in ("save", "export")):
            return True
        if title in ("save as", "save", "save file", "export"):
            return True
    except Exception:
        pass
    return False

def is_confirm_popup_open():
    """Checks if Windows popped up a 'Confirm Save As' overwrite prompt."""
    try:
        fg_hwnd = win32gui.GetForegroundWindow()
        fg_title = win32gui.GetWindowText(fg_hwnd).lower()
        return "confirm" in fg_title or "replace" in fg_title
    except Exception:
        return False

def run_watcher(is_running):
    pythoncom.CoInitialize()
    last_hwnd = None
    save_dialog_hwnd = None

    try:
        while is_running():
            try:
                hwnd = win32gui.GetForegroundWindow()
                if hwnd and hwnd != last_hwnd:
                    # 1. Detect Save / Export dialog
                    if is_save_dialog(hwnd):
                        save_dialog_hwnd = hwnd

                    # 2. Detect click onto File Explorer while a Save dialog is waiting
                    elif save_dialog_hwnd is not None and win32gui.IsWindow(save_dialog_hwnd):
                        if is_explorer_window(hwnd):
                            time.sleep(0.15)
                            folder_path = get_explorer_path_universal(hwnd)

                            if folder_path:
                                force_focus_window(save_dialog_hwnd)
                                time.sleep(0.25)

                                old_clip = pyperclip.paste()
                                pyperclip.copy(folder_path)
                                pyautogui.hotkey('alt', 'd')
                                time.sleep(0.15)
                                pyautogui.hotkey('ctrl', 'v')
                                pyautogui.press('enter')
                                time.sleep(0.45)

                                # Click the Save button directly (Alt + S)
                                pyautogui.hotkey('alt', 's')
                                time.sleep(0.2)

                                # Only use the fallback if the Save dialog is STILL open AND no overwrite popup appeared
                                if win32gui.IsWindow(save_dialog_hwnd) and not is_confirm_popup_open():
                                    pyautogui.hotkey('alt', 'n')
                                    time.sleep(0.1)
                                    pyautogui.press('enter')

                                time.sleep(0.1)
                                pyperclip.copy(old_clip)

                        save_dialog_hwnd = None

                    last_hwnd = hwnd
            except Exception:
                pass

            time.sleep(0.15)
    finally:
        pythoncom.CoUninitialize()
