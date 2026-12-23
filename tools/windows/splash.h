/* Native, non-activating feedback while the windowed child initializes.
   The launcher owns this window and its lifetime. No threads or extra process. */
static HBITMAP artwork;
static UINT frame;

static BOOL CALLBACK find_ui(HWND window, LPARAM found) {
    DWORD pid;
    GetWindowThreadProcessId(window, &pid);
    if (pid == process.dwProcessId && IsWindowVisible(window) &&
        !(GetWindowLongW(window, GWL_STYLE) & WS_CHILD)) {
        *(BOOL *)found = TRUE;
        return FALSE;
    }
    return TRUE;
}

static BOOL child_visible(void) {
    BOOL found = FALSE;
    EnumWindows(find_ui, (LPARAM)&found);
    return found;
}

static LRESULT CALLBACK feedback(HWND window, UINT msg, WPARAM w, LPARAM l) {
    if (msg == WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    if (msg == WM_ERASEBKGND) return 1;
    if (msg == WM_DPICHANGED) {
        const RECT *r = (const RECT *)l;
        SetWindowPos(window, NULL, r->left, r->top, r->right - r->left,
                     r->bottom - r->top, SWP_NOZORDER | SWP_NOACTIVATE);
        InvalidateRect(window, NULL, FALSE);
        return 0;
    }
    if (msg == WM_PAINT || msg == WM_PRINTCLIENT) {
        PAINTSTRUCT ps;
        RECT r;
        HDC dc = msg == WM_PAINT ? BeginPaint(window, &ps) : (HDC)w;
        GetClientRect(window, &r);
        HDC source = CreateCompatibleDC(dc);
        HGDIOBJ old = SelectObject(source, artwork);
        SetStretchBltMode(dc, HALFTONE);
        SetBrushOrgEx(dc, 0, 0, NULL);
        StretchBlt(dc, 0, 0, r.right, r.bottom, source, 0, 0, 1620, 780, SRCCOPY);
        SelectObject(source, old);
        DeleteDC(source);
        SelectObject(dc, GetStockObject(NULL_PEN));
        SelectObject(dc, GetStockObject(DC_BRUSH));
        for (int i = 0; i < 3; ++i) {
            int x = MulDiv(480 + i * 13, r.right, 540);
            int y = MulDiv(228, r.bottom, 260);
            int d = MulDiv(6, r.right, 540);
            SetDCBrushColor(dc, (UINT)i == frame ? RGB(255,73,89) : RGB(82,97,112));
            Ellipse(dc, x, y, x + d, y + d);
        }
        if (msg == WM_PAINT) EndPaint(window, &ps);
        return 0;
    }
    return DefWindowProcW(window, msg, w, l);
}

static void show_progress(void) {
    POINT pt;
    MONITORINFO screen;
    static WNDCLASSW cls;
    screen.cbSize = sizeof(screen);
    if (!GetCursorPos(&pt) ||
        !GetMonitorInfoW(MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST), &screen)) return;
    cls.lpfnWndProc = feedback;
    cls.hInstance = GetModuleHandleW(NULL);
    cls.lpszClassName = L"LoudspeakerStudioStartup";
    cls.hCursor = LoadCursorW(NULL, MAKEINTRESOURCEW(32512));
    if (!RegisterClassW(&cls)) return;
    artwork = LoadBitmapW(cls.hInstance, MAKEINTRESOURCEW(101));
    if (!artwork) return;
    RECT r = screen.rcWork;
    HWND window = CreateWindowExW(WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        cls.lpszClassName, title, WS_POPUP, r.left, r.top, 1, 1,
        NULL, NULL, cls.hInstance, NULL);
    if (window) {
        int dpi = (int)GetDpiForWindow(window);
        int width = min(MulDiv(540, dpi, 96), r.right - r.left);
        width = min(width, MulDiv(r.bottom - r.top, 540, 260));
        int height = MulDiv(width, 260, 540);
        if (!child_visible() && WaitForSingleObject(process.hProcess, 0) == WAIT_TIMEOUT) {
            SetWindowPos(window, HWND_TOP, (r.left + r.right - width) / 2,
                (r.top + r.bottom - height) / 2, width, height,
                SWP_NOACTIVATE | SWP_SHOWWINDOW);
            UpdateWindow(window);
            ULONGLONG next = GetTickCount64() + 180;
            while (IsWindow(window) && !child_visible()) {
                DWORD result = MsgWaitForMultipleObjects(1, &process.hProcess,
                    FALSE, 16, QS_ALLINPUT);
                if (result == WAIT_OBJECT_0 || result == WAIT_FAILED) break;
                MSG msg;
                while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) {
                    TranslateMessage(&msg);
                    DispatchMessageW(&msg);
                }
                if (GetTickCount64() >= next && IsWindow(window)) {
                    RECT dots = {width * 47 / 54, height * 8 / 10, width, height};
                    frame = (frame + 1) % 3;
                    InvalidateRect(window, &dots, FALSE);
                    next = GetTickCount64() + 180;
                }
            }
        }
        if (IsWindow(window)) DestroyWindow(window);
    }
    DeleteObject(artwork);
}

static void startup_feedback(void) {
    if (WaitForSingleObject(process.hProcess, 500) != WAIT_TIMEOUT || child_visible()) return;
    DPI_AWARENESS_CONTEXT previous =
        SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    show_progress();
    if (previous) SetThreadDpiAwarenessContext(previous);
}
