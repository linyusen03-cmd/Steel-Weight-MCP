"""MCP bridge to the copied VB6 steel section calculator."""

import ctypes
import io
import math
import json
import os
import subprocess
import time
from pathlib import Path

import win32api
import win32con
import win32gui
import win32process
import win32ui
from mcp.server.fastmcp import FastMCP, Image
from PIL import Image as PILImage
from pywinauto.controls.win32_controls import ListBoxWrapper


APP_EXE = Path(os.environ.get("STEEL_WEIGHT_EXE") or Path(__file__).with_name("钢材重量.exe")).expanduser().resolve()
APP_DIR = APP_EXE.parent
TAB_X = {
    "H型钢": 32,
    "C型钢": 98,
    "Z型钢": 164,
    "工字钢": 226,
    "槽钢": 290,
    "角钢": 354,
    "圆钢及圆管": 440,
    "矩形管": 532,
}
MCP = FastMCP(
    "steel-weight-calculator",
    instructions=(
        "操作用户提供的钢材重量计算器。先调用 inspect_steel_calculator 查看界面，"
        "再按需切换型材、填写输入框、选择规格，最后调用 calculate_steel_section。"
        "结果在工具返回的窗口图片中，读数和单位以图片为准。"
        "所有尺寸按原程序界面标注输入；不能凭空补齐未给出的尺寸。"
    ),
)


def _process_path(pid):
    try:
        process = win32api.OpenProcess(
            win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ, False, pid
        )
        try:
            return os.path.normcase(win32process.GetModuleFileNameEx(process, 0))
        finally:
            win32api.CloseHandle(process)
    except OSError:
        return ""


def _find_form():
    forms = []

    def collect(hwnd, _):
        if win32gui.GetClassName(hwnd) != "ThunderRT6FormDC":
            return
        if not win32gui.IsWindowVisible(hwnd):
            return
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if _process_path(pid) == os.path.normcase(str(APP_EXE)):
            forms.append(hwnd)

    win32gui.EnumWindows(collect, None)
    return forms[0] if forms else None


def _form():
    if not APP_EXE.is_file():
        raise RuntimeError(f"此接口不含原程序。请将自备的钢材重量.exe 放在脚本旁，或设置 STEEL_WEIGHT_EXE。当前路径为 {APP_EXE}")
    hwnd = _find_form()
    if hwnd:
        return hwnd
    subprocess.Popen([str(APP_EXE)], cwd=str(APP_DIR))
    for _ in range(40):
        time.sleep(0.25)
        hwnd = _find_form()
        if hwnd:
            return hwnd
    raise RuntimeError("未找到兼容的 VB6 计算器窗口，请确认程序可独立运行，所需 OCX 已正确安装。")


def _children(hwnd):
    controls = []
    win32gui.EnumChildWindows(hwnd, lambda child, _: controls.append(child), None)
    return [child for child in controls if win32gui.IsWindowVisible(child)]


def _capture(hwnd):
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width, height = right - left, bottom - top
    window_dc = win32gui.GetWindowDC(hwnd)
    source = win32ui.CreateDCFromHandle(window_dc)
    memory = source.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    bitmap.CreateCompatibleBitmap(source, width, height)
    memory.SelectObject(bitmap)
    try:
        if not ctypes.windll.user32.PrintWindow(hwnd, memory.GetSafeHdc(), 2):
            raise RuntimeError("无法读取计算器窗口画面。")
        raw = bitmap.GetBitmapBits(True)
        picture = PILImage.frombuffer("RGB", (width, height), raw, "raw", "BGRX", 0, 1)
        output = io.BytesIO()
        picture.save(output, format="PNG")
        return output.getvalue()
    finally:
        memory.DeleteDC()
        source.DeleteDC()
        win32gui.ReleaseDC(hwnd, window_dc)
        win32gui.DeleteObject(bitmap.GetHandle())


def _snapshot(hwnd):
    controls = _children(hwnd)
    frames = [
        win32gui.GetWindowText(child)
        for child in controls
        if win32gui.GetClassName(child) == "ThunderRT6Frame"
        and "截面特性" in win32gui.GetWindowText(child)
    ]
    textboxes = [
        win32gui.GetWindowText(child)
        for child in controls
        if win32gui.GetClassName(child) == "ThunderRT6TextBox"
    ]
    options = [
        win32gui.GetWindowText(child).strip().replace("&", "")
        for child in controls
        if win32gui.GetClassName(child) == "ThunderRT6OptionButton"
    ]
    lists = []
    list_handles = sorted(
        (child for child in controls if win32gui.GetClassName(child) == "ThunderRT6ListBox"),
        key=lambda child: win32gui.GetWindowRect(child)[0],
    )
    for number, child in enumerate(list_handles, 1):
        wrapper = ListBoxWrapper(child)
        lists.append(
            {
                "list_number": number,
                "selected_indices": list(wrapper.selected_indices()),
                "items": [{"index": index, "label": label.strip()} for index, label in enumerate(wrapper.item_texts())],
            }
        )
    state = {
        "current_section": frames[0] if frames else "见窗口图片",
        "visible_input_names": textboxes,
        "visible_options": options,
        "catalog_lists": lists,
        "note": "输入值及最终重量绘制在窗口中，请查看图片。",
    }
    return [json.dumps(state, ensure_ascii=False), Image(data=_capture(hwnd), format="png")]


@MCP.tool()
def inspect_steel_calculator() -> list:
    """打开计算器，返回当前页面、可操作控件和窗口图片。"""
    return _snapshot(_form())


@MCP.tool()
def select_steel_section(section: str) -> list:
    """切换型材页。可选：H型钢、C型钢、Z型钢、工字钢、槽钢、角钢、圆钢及圆管、矩形管。"""
    if section not in TAB_X:
        raise ValueError(f"未知型材页：{section}。可选：{', '.join(TAB_X)}")
    hwnd = _form()
    tabs = [
        child for child in _children(hwnd)
        if win32gui.GetClassName(child) == "TabStrip20WndClass"
        and win32gui.GetWindowRect(child)[2] - win32gui.GetWindowRect(child)[0] > 500
    ]
    if not tabs:
        raise RuntimeError("找不到型材切换控件。")
    position = win32api.MAKELONG(TAB_X[section], 12)
    win32api.SendMessage(tabs[0], win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, position)
    win32api.SendMessage(tabs[0], win32con.WM_LBUTTONUP, 0, position)
    time.sleep(0.15)
    return _snapshot(hwnd)


@MCP.tool()
def fill_steel_inputs(values: dict[str, str]) -> list:
    """按 inspect 返回的 Text1、Text2 等控件名填写当前页尺寸，单位以窗口图片为准。"""
    hwnd = _form()
    fields = {
        win32gui.GetWindowText(child): child
        for child in _children(hwnd)
        if win32gui.GetClassName(child) == "ThunderRT6TextBox"
    }
    unknown = set(values) - set(fields)
    if unknown:
        raise ValueError(f"当前页没有这些输入框：{', '.join(sorted(unknown))}")
    for name, value in values.items():
        try:
            if not math.isfinite(float(value)) or float(value) <= 0:
                raise ValueError
        except ValueError as exc:
            raise ValueError(f"{name} 必须是正数。") from exc
        win32api.SendMessage(fields[name], win32con.WM_SETTEXT, 0, str(value))
    return _snapshot(hwnd)


@MCP.tool()
def choose_steel_option(label: str) -> list:
    """选择当前页单选项，例如圆管、圆钢、等边角钢或不等边角钢。"""
    hwnd = _form()
    matches = [
        child for child in _children(hwnd)
        if win32gui.GetClassName(child) == "ThunderRT6OptionButton"
        and label == win32gui.GetWindowText(child).replace("&", "").strip()
    ]
    if len(matches) != 1:
        raise ValueError(f"找到 {len(matches)} 个匹配“{label}”的选项，请用 inspect 查看选项文字。")
    win32api.SendMessage(matches[0], win32con.BM_CLICK, 0, 0)
    time.sleep(0.1)
    return _snapshot(hwnd)


@MCP.tool()
def choose_steel_catalog_item(list_number: int, item_index: int) -> list:
    """从当前页规格表选择型号。先用 inspect 查看 list_number 与各型号的 item_index。"""
    hwnd = _form()
    lists = sorted(
        (child for child in _children(hwnd) if win32gui.GetClassName(child) == "ThunderRT6ListBox"),
        key=lambda child: win32gui.GetWindowRect(child)[0],
    )
    if not 1 <= list_number <= len(lists):
        raise ValueError("当前页没有这个规格表。")
    wrapper = ListBoxWrapper(lists[list_number - 1])
    if not 0 <= item_index < len(wrapper.item_texts()):
        raise ValueError("规格序号超出当前列表范围。")
    wrapper.select(item_index)
    time.sleep(0.15)
    return _snapshot(hwnd)


@MCP.tool()
def calculate_steel_section() -> list:
    """点击“计算”，返回原程序显示的每米重量及截面特性图片。"""
    hwnd = _form()
    buttons = [
        child for child in _children(hwnd)
        if win32gui.GetClassName(child) == "ThunderRT6CommandButton"
        and "计算" in win32gui.GetWindowText(child)
    ]
    if not buttons:
        raise RuntimeError("当前窗口没有计算按钮。")
    win32api.SendMessage(buttons[0], win32con.BM_CLICK, 0, 0)
    time.sleep(0.2)
    return _snapshot(hwnd)


if __name__ == "__main__":
    MCP.run(transport="stdio")
