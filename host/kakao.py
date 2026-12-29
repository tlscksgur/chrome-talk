"""PC 카카오톡 채팅방 열기/읽기/보내기 (Windows 전용, 외부 패키지 없음)."""
import ctypes as C
import re
import time
from contextlib import contextmanager
from ctypes import wintypes as W

u = C.WinDLL("user32", use_last_error=True)
k = C.WinDLL("kernel32", use_last_error=True)

ENUMPROC = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


def _sig(fn, res, *args):
    fn.restype, fn.argtypes = res, args


_sig(u.EnumWindows, W.BOOL, ENUMPROC, W.LPARAM)
_sig(u.EnumChildWindows, W.BOOL, W.HWND, ENUMPROC, W.LPARAM)
_sig(u.GetClassNameW, C.c_int, W.HWND, W.LPWSTR, C.c_int)
_sig(u.GetWindowTextW, C.c_int, W.HWND, W.LPWSTR, C.c_int)
_sig(u.IsWindow, W.BOOL, W.HWND)
_sig(u.IsWindowVisible, W.BOOL, W.HWND)
_sig(u.ShowWindow, W.BOOL, W.HWND, C.c_int)
_sig(u.GetParent, W.HWND, W.HWND)
_sig(u.GetWindowLongW, W.LONG, W.HWND, C.c_int)
_sig(u.RegisterClipboardFormatW, W.UINT, W.LPCWSTR)
_sig(u.GetWindowThreadProcessId, W.DWORD, W.HWND, C.POINTER(W.DWORD))
_sig(u.SendMessageW, C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, C.c_void_p)
_sig(u.PostMessageW, W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
_sig(u.MapVirtualKeyW, W.UINT, W.UINT, W.UINT)
_sig(u.AttachThreadInput, W.BOOL, W.DWORD, W.DWORD, W.BOOL)
_sig(u.GetKeyboardState, W.BOOL, C.c_void_p)
_sig(u.SetKeyboardState, W.BOOL, C.c_void_p)
_sig(u.OpenClipboard, W.BOOL, W.HWND)
_sig(u.GetClipboardData, W.HANDLE, W.UINT)
_sig(u.EnumClipboardFormats, W.UINT, W.UINT)
_sig(u.GetClipboardFormatNameW, C.c_int, W.UINT, W.LPWSTR, C.c_int)
_sig(u.SetClipboardData, W.HANDLE, W.UINT, W.HANDLE)
_sig(u.GetClipboardSequenceNumber, W.DWORD)
_sig(k.OpenProcess, W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
_sig(k.CloseHandle, W.BOOL, W.HANDLE)
_sig(k.QueryFullProcessImageNameW, W.BOOL, W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD))
_sig(k.GlobalAlloc, W.HGLOBAL, W.UINT, C.c_size_t)
_sig(k.GlobalLock, C.c_void_p, W.HGLOBAL)
_sig(k.GlobalUnlock, W.BOOL, W.HGLOBAL)
_sig(k.GlobalSize, C.c_size_t, W.HGLOBAL)
_sig(k.CreateMutexW, W.HANDLE, C.c_void_p, W.BOOL, W.LPCWSTR)
_sig(k.WaitForSingleObject, W.DWORD, W.HANDLE, W.DWORD)
_sig(k.ReleaseMutex, W.BOOL, W.HANDLE)

WM_CLOSE = 0x10
WM_GETTEXT, WM_GETTEXTLENGTH, WM_KEYDOWN, WM_KEYUP = 0x0D, 0x0E, 0x100, 0x101
EM_SETSEL, EM_REPLACESEL = 0xB1, 0xC2
VK_RETURN, VK_CONTROL, VK_END, VK_HOME = 0x0D, 0x11, 0x23, 0x24
GWL_STYLE, WS_VISIBLE = -16, 0x10000000
CF_UNICODETEXT = 13
PLACEHOLDER = "메시지 입력"
HEADER = re.compile(r"\[(.+?)\] \[([^\]]*\d{1,2}:\d\d[^\]]*)\] (.*)")
DATE = re.compile(r"\d{4}년 \d{1,2}월 \d{1,2}일 .요일")

_hidden = []  # 이 프로그램이 열어서 숨긴 창


_mutex = k.CreateMutexW(None, False, "chrome-talk")


@contextmanager
def lock():
    """호스트가 둘이면(크롬 프로필 여러 개) 서로 연 방을 엉뚱한 방으로 알고 닫으므로 하나씩만 카톡을 만진다"""
    if k.WaitForSingleObject(_mutex, 20_000) == 0x102:  # WAIT_TIMEOUT
        raise RuntimeError("다른 크롬 창이 카카오톡을 쓰고 있어요")
    try:
        yield
    finally:
        k.ReleaseMutex(_mutex)


class WrongRoom(RuntimeError):
    """검색으로 요청한 방을 열지 못했다. 다시 시도하면 엉뚱한 방이 또 열릴 수 있다."""


def _text(fn, hwnd):
    buf = C.create_unicode_buffer(512)
    fn(hwnd, buf, 512)
    return buf.value


def _is_kakao(hwnd):
    pid = W.DWORD()
    u.GetWindowThreadProcessId(hwnd, C.byref(pid))
    proc = k.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
    if not proc:
        return False
    buf, size = C.create_unicode_buffer(1024), W.DWORD(1024)
    ok = k.QueryFullProcessImageNameW(proc, 0, buf, C.byref(size))
    k.CloseHandle(proc)
    return bool(ok) and buf.value.lower().endswith("\\kakaotalk.exe")


def _windows(parent=None):
    found = []
    cb = ENUMPROC(lambda h, _: found.append(h) or True)
    u.EnumChildWindows(parent, cb, 0) if parent else u.EnumWindows(cb, 0)
    return found


def chats():
    """열려 있는(숨긴 창 포함) 채팅방: [{title, top, input, log}]"""
    rooms = []
    for top in _windows():
        if _text(u.GetClassNameW, top) != "EVA_Window_Dblclk" or not _is_kakao(top):
            continue
        kids = {_text(u.GetClassNameW, c).lower(): c for c in reversed(_windows(top))}
        box, log = kids.get("richedit50w"), kids.get("eva_vh_listcontrol_dblclk")
        if box and log:
            rooms.append({"title": _text(u.GetWindowTextW, top), "top": top, "input": box, "log": log})
    return rooms


def _search(view_name):
    """탭 하나의 (검색창, 검색 결과 목록)"""
    for top in _windows():
        if not _is_kakao(top):
            continue
        kids = _windows(top)
        for view in kids:
            if _text(u.GetWindowTextW, view).startswith(view_name):
                mine = [c for c in kids if u.GetParent(c) == view]
                box = [c for c in mine if _text(u.GetClassNameW, c) == "Edit"]
                results = [c for c in mine if _text(u.GetWindowTextW, c).startswith("SearchListCtrl")]
                if box and results:
                    return box[0], results[0]
    raise RuntimeError("카카오톡이 꺼져 있거나 로그인되어 있지 않아요")


def _open(name, known, view_name, wait):
    """검색해서 맨 위 결과를 연다. 새로 열린 채팅방 중 이름이 같은 것 또는 None. 다른 방이 열렸으면 닫는다."""
    box, results = _search(view_name)
    _type(box, "")
    _type(box, name)
    try:
        for _ in range(100):
            # 검색이 걸리면 전체 목록 대신 결과 목록이 켜진다. 전체 목록에서 Enter를 치면 엉뚱한 방이 열린다
            if u.GetWindowLongW(results, GWL_STYLE) & WS_VISIBLE:
                break
            time.sleep(0.02)
        else:
            raise RuntimeError("카카오톡 검색이 되지 않아요")
        time.sleep(0.8)  # 결과가 다 바뀔 시간
        _key(box, VK_RETURN)
        new = []
        end = time.monotonic() + wait
        while time.monotonic() < end:
            # 창이 뜬 직후에는 제목이 비어 있고, 그 사이 사용자가 다른 방을 열 수도 있다
            new = [r for r in chats() if r["top"] not in known and r["title"]]
            for r in new:
                if r["title"] == name:
                    return r
            time.sleep(0.01)
    finally:
        _type(box, "")
    for r in new:
        u.PostMessageW(r["top"], WM_CLOSE, 0, 0)
    return None


def room(name):
    """이름이 정확히 같은 채팅방. 안 열려 있으면 열어서 숨긴다."""
    before = chats()
    same = [r for r in before if r["title"] == name]
    if len(same) > 1:
        raise RuntimeError(f"'{name}' 채팅방이 여러 개 열려 있어요")
    if same:
        top = same[0]["top"]
        if u.IsWindowVisible(top) or top in _hidden:
            return same[0]
        # 다른 호스트가 숨긴 창이다. 방금 종료한 호스트라면 곧 닫히므로 기다렸다가 새로 연다
        end = time.monotonic() + 1
        while u.IsWindow(top):
            if time.monotonic() > end:
                return same[0]
            time.sleep(0.02)

    known = {r["top"] for r in before}
    # 채팅방 검색은 그 사람이 들어 있는 단체방까지 찾으므로 친구부터 찾는다
    # shortcut: 채팅방 검색은 맨 위 결과만 연다, 친구가 아닌 사람의 1:1 방은 사용자가 직접 열어 둬야 한다
    opened = _open(name, known, "ContactListView_", 1.5) or _open(name, known, "ChatRoomListView_", 3)
    if not opened:
        raise WrongRoom(f"'{name}' 채팅방을 찾지 못했어요. 이름을 확인하거나, 카톡에서 그 방을 직접 열어 둔 채 다시 연결하세요")
    u.ShowWindow(opened["top"], 0)
    _hidden.append(opened["top"])
    time.sleep(0.5)  # 대화가 로드될 시간
    return opened


def close_hidden():
    for top in _hidden:
        if not u.IsWindowVisible(top):
            u.PostMessageW(top, WM_CLOSE, 0, 0)
    _hidden.clear()


def _open_clipboard():
    for _ in range(50):
        if u.OpenClipboard(None):
            return
        time.sleep(0.02)
    raise RuntimeError("다른 프로그램이 클립보드를 쓰고 있어요")


def _get_clipboard():
    """클립보드 내용 {형식: 바이트}. 글자, 이미지, 파일 목록 모두."""
    _open_clipboard()
    try:
        items, fmt = {}, 0
        while fmt := u.EnumClipboardFormats(fmt):
            # 메모리가 아닌 그리기 핸들(비트맵 등)은 건너뛴다. 이미지는 DIB 형식으로도 들어 있다
            if fmt in (2, 3, 9, 14) or 0x80 <= fmt < 0x90 or 0x300 <= fmt < 0x400:
                continue
            # 복사한 프로그램의 창을 가리키므로 되돌려 놓아도 쓸 수 없다
            if _text(u.GetClipboardFormatNameW, fmt) in ("DataObject", "Ole Private Data"):
                continue
            handle = u.GetClipboardData(fmt)
            ptr = handle and k.GlobalLock(handle)
            if ptr:
                items[fmt] = C.string_at(ptr, k.GlobalSize(handle))
                k.GlobalUnlock(handle)
        if not items and u.CountClipboardFormats():
            raise RuntimeError("클립보드에 되돌려 놓을 수 없는 내용이 있어서 건드리지 않고 멈췄어요")
        return items
    finally:
        u.CloseClipboard()


def _set_clipboard(items):
    _open_clipboard()
    try:
        u.EmptyClipboard()
        if not items:
            return
        # 되돌려 놓는 내용(비밀번호일 수도 있음)이 Win+V 기록에 남지 않게 한다
        private = u.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")
        for fmt, data in {private: b"\0", **items}.items():
            handle = k.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
            C.memmove(k.GlobalLock(handle), data, len(data))
            k.GlobalUnlock(handle)
            u.SetClipboardData(fmt, handle)
    finally:
        u.CloseClipboard()


def _key(hwnd, vk, ctrl=False):
    scan = u.MapVirtualKeyW(vk, 0) << 16
    me, target = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None)
    old = (C.c_ubyte * 256)()
    if ctrl:
        if not u.AttachThreadInput(me, target, True):
            raise RuntimeError("카톡 창에 키 입력을 연결하지 못했어요")
        u.GetKeyboardState(old)
        new = (C.c_ubyte * 256)(*old)
        new[VK_CONTROL] |= 0x80
        u.SetKeyboardState(new)
    try:
        u.PostMessageW(hwnd, WM_KEYDOWN, vk, 1 | scan)
        time.sleep(0.05)
        u.PostMessageW(hwnd, WM_KEYUP, vk, 0xC0000001 | scan)
        time.sleep(0.05)
    finally:
        if ctrl:
            u.SetKeyboardState(old)
            u.AttachThreadInput(me, target, False)


def read(room):
    """채팅방에 로드된 대화 전체를 글자로 돌려준다. 클립보드에 있던 것은 되돌려 놓는다."""
    saved = _get_clipboard()
    before = u.GetClipboardSequenceNumber()
    for i in range(150):
        if i % 50 == 0:  # 첫 복사가 가끔 무시돼서 1초마다 다시 시도
            _key(room["log"], ord("A"), ctrl=True)
            _key(room["log"], ord("C"), ctrl=True)
        if u.GetClipboardSequenceNumber() != before:
            break
        time.sleep(0.02)
    else:
        raise RuntimeError("복사가 안 됐어요 (클립보드 변화 없음)")
    try:
        return _get_clipboard().get(CF_UNICODETEXT, b"").decode("utf-16-le", "replace").split("\0")[0]
    finally:
        _set_clipboard(saved)


def _draft(box):
    """입력창에 쓰던 글. 카톡 안내 문구는 빈 칸으로 본다."""
    buf = C.create_unicode_buffer(u.SendMessageW(box, WM_GETTEXTLENGTH, 0, None) + 1)
    u.SendMessageW(box, WM_GETTEXT, len(buf), C.cast(buf, C.c_void_p))
    return "" if buf.value == PLACEHOLDER else buf.value


def _type(box, text):
    # WM_SETTEXT로 넣으면 카톡이 입력을 알아채지 못해 Enter가 무시된다
    u.SendMessageW(box, EM_SETSEL, 0, C.c_void_p(-1))
    u.SendMessageW(box, EM_REPLACESEL, 1, C.cast(C.c_wchar_p(text), C.c_void_p))


def history(room, count):
    """최근 메시지를 count개 이상(대화가 모자라면 있는 만큼). 카톡은 맨 위로 스크롤해야 이전 대화를 불러온다."""
    messages = parse(read(room))
    while len(messages) < count:
        _key(room["log"], VK_HOME)
        time.sleep(0.5)
        more = parse(read(room))
        _key(room["log"], VK_END)
        if len(more) <= len(messages):
            break
        messages = more
    return messages


def send(room, text):
    box = room["input"]
    if _draft(box):
        raise RuntimeError("입력창에 쓰던 글이 있어서 보내지 않았어요")
    _type(box, text)
    time.sleep(0.2)
    _key(box, VK_RETURN)
    for _ in range(50):
        if not _draft(box):
            return
        time.sleep(0.02)
    _type(box, "")
    raise RuntimeError("Enter가 먹지 않아서 보내지 못했어요")


def parse(text):
    """복사한 대화 글자 -> [{who, time, text}]"""
    messages = []
    for line in text.splitlines():
        if m := HEADER.fullmatch(line):
            messages.append(dict(zip(("who", "time", "text"), m.groups())))
        elif messages and not DATE.fullmatch(line):
            messages[-1]["text"] += "\n" + line  # 여러 줄 메시지
    for m in messages:
        m["text"] = m["text"].strip()
    return messages
