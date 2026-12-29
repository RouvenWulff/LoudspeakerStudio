/* Native x64 entry point. No CRT, Python or Qt until the check has passed. */
#define _WIN32_WINNT 0x0A00
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#ifdef _MSC_VER
#pragma comment(linker, "\"/manifestdependency:type='win32' name='Microsoft.Windows.Common-Controls' version='6.0.0.0' processorArchitecture='amd64' publicKeyToken='6595b64144ccf1df' language='*'\"")
#endif
#include <winver.h>
#include <commctrl.h>
#include <shellapi.h>
#include "runtime_policy.h"
#include "required.h"  /* Generated from normal and delayed PE imports. */

static const WCHAR title[] = L"LoudspeakerStudio";
static const WCHAR download[] = L"https://aka.ms/vc14/vc_redist.x64.exe";
static const WCHAR key[] = L"SOFTWARE\\Microsoft\\VisualStudio\\14.0\\VC\\Runtimes\\x64";
static WCHAR path[32768], command[32768];
static TASKDIALOGCONFIG dialog;
static STARTUPINFOW startup;
static PROCESS_INFORMATION process;

static LONG number(HKEY h, LPCWSTR name, DWORD *out) {
    DWORD bytes = sizeof(*out);
    return RegGetValueW(h, NULL, name, RRF_RT_REG_DWORD, NULL, out, &bytes);
}

static Package read_view(REGSAM view) {
    HKEY h;
    Package p = {INVALID, 0};
    LONG result = RegOpenKeyExW(HKEY_LOCAL_MACHINE, key, 0, KEY_QUERY_VALUE | view, &h);
    if (result == ERROR_FILE_NOT_FOUND || result == ERROR_PATH_NOT_FOUND) p.state = ABSENT;
    if (result != ERROR_SUCCESS) return p;
    DWORD installed, a, b, c;
    WCHAR value[64];
    DWORD size = sizeof(value);
    if (number(h, L"Installed", &installed) == ERROR_SUCCESS && installed == 1) {
        LONG text = RegGetValueW(h, NULL, L"Version", RRF_RT_REG_SZ, NULL, value, &size);
        Version parsed = text == ERROR_SUCCESS ? parse_version(value) : 0;
        LONG major = number(h, L"Major", &a);
        LONG minor = number(h, L"Minor", &b);
        LONG build = number(h, L"Bld", &c);
        if (major == ERROR_SUCCESS && minor == ERROR_SUCCESS && build == ERROR_SUCCESS
            && a <= 65535 && b <= 65535 && c <= 65535) {
            p.version = VERSION_OF(a, b, c);
            if (text == ERROR_FILE_NOT_FOUND || parsed == p.version) p.state = INSTALLED;
        } else if (major == ERROR_FILE_NOT_FOUND && minor == ERROR_FILE_NOT_FOUND
                   && build == ERROR_FILE_NOT_FOUND && parsed) {
            p.version = parsed;
            p.state = INSTALLED;
        }
    }
    RegCloseKey(h);
    return p;
}

/* Read headers and fixed version resources as data. Never call LoadLibrary on a VC DLL. */
static Version file_version(void) {
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE,
                           NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) return 0;
    IMAGE_DOS_HEADER dos;
    IMAGE_NT_HEADERS64 nt;
    DWORD bytes;
    BOOL valid = ReadFile(f, &dos, sizeof(dos), &bytes, NULL) && bytes == sizeof(dos)
        && dos.e_magic == IMAGE_DOS_SIGNATURE && dos.e_lfanew > 0
        && SetFilePointer(f, dos.e_lfanew, NULL, FILE_BEGIN) != INVALID_SET_FILE_POINTER
        && ReadFile(f, &nt, sizeof(nt), &bytes, NULL) && bytes == sizeof(nt)
        && nt.Signature == IMAGE_NT_SIGNATURE && nt.FileHeader.Machine == IMAGE_FILE_MACHINE_AMD64
        && (nt.FileHeader.Characteristics & IMAGE_FILE_DLL)
        && nt.OptionalHeader.Magic == IMAGE_NT_OPTIONAL_HDR64_MAGIC;
    CloseHandle(f);
    if (!valid) return 0;
    DWORD size = GetFileVersionInfoSizeW(path, NULL);
    if (!size) return 0;
    void *data = HeapAlloc(GetProcessHeap(), 0, size);
    if (!data) return 0;
    VS_FIXEDFILEINFO *info;
    UINT length;
    Version v = 0;
    if (GetFileVersionInfoW(path, 0, size, data)
        && VerQueryValueW(data, L"\\", (LPVOID *)&info, &length)
        && length >= sizeof(*info) && info->dwSignature == VS_FFI_SIGNATURE)
        v = VERSION_OF(HIWORD(info->dwFileVersionMS), LOWORD(info->dwFileVersionMS),
                       HIWORD(info->dwFileVersionLS));
    HeapFree(GetProcessHeap(), 0, data);
    return v;
}

static int files_ok(void) {
    UINT n = GetSystemDirectoryW(path, ARRAYSIZE(path));
    if (!n || n >= ARRAYSIZE(path) - 128) return 0;
    path[n++] = L'\\';
    for (unsigned i = 0; i < ARRAYSIZE(required); ++i) {
        LPCWSTR name = required[i];
        lstrcpyW(path + n, name);  /* Short names checked during generation. */
        int primary = !lstrcmpiW(name, L"msvcp140.dll") || !lstrcmpiW(name, L"vcruntime140.dll");
        if (!compatible_file(file_version(), primary)) return 0;
    }
    return 1;
}

static void requirement(Decision reason, Version version) {
    static const TASKDIALOG_BUTTON buttons[] = {{100, L"Download Update"}, {IDCANCEL, L"Close"}};
    static WCHAR message[512];
    int button = IDCANCEL;
    LPCWSTR heading = reason == UPDATE ? L"Microsoft Visual C++ Runtime Update Required"
        : reason == MISSING ? L"Microsoft Visual C++ Runtime Required"
        : L"Microsoft Visual C++ Runtime Repair Required";
    lstrcpyW(message, L"LoudspeakerStudio requires Microsoft Visual C++ Redistributable "
                      L"(x64) version " MINIMUM_TEXT L" or later.\n\n");
    if (version) {
        WCHAR installed[64];
        wsprintfW(installed, L"Installed version: %u.%u.%u\n\n",
                  (unsigned)(version >> 32), (unsigned)(version >> 16) & 65535,
                  (unsigned)version & 65535);
        lstrcatW(message, installed);
    }
    lstrcatW(message, reason == REPAIR ? L"Please repair or reinstall" :
                      reason == UPDATE ? L"Please update" : L"Please install");
    lstrcatW(message, L" the Microsoft Visual C++ Runtime and restart LoudspeakerStudio.");
    dialog.cbSize = sizeof(dialog);
    dialog.pszWindowTitle = title;
    dialog.pszMainInstruction = heading;
    dialog.pszContent = message;
    dialog.dwFlags = TDF_ALLOW_DIALOG_CANCELLATION | TDF_SIZE_TO_CONTENT;
    dialog.cButtons = ARRAYSIZE(buttons);
    dialog.pButtons = buttons;
    dialog.nDefaultButton = IDCANCEL;
    if (FAILED(TaskDialogIndirect(&dialog, &button, NULL, NULL))) {
        MessageBoxW(NULL, message, heading, MB_OK | MB_ICONINFORMATION);
    } else if (button == 100 &&
               (INT_PTR)ShellExecuteW(NULL, L"open", download, NULL, NULL, SW_SHOWNORMAL) <= 32) {
        MessageBoxW(NULL, download, L"Open this Microsoft link in your browser", MB_OK);
    }
}

#include "splash.h"

static DWORD run(BOOL probe, BOOL feedback_enabled) {
    static const WCHAR suffix[] = L"app\\LoudspeakerStudio.exe";
    DWORD n = GetModuleFileNameW(NULL, path, ARRAYSIZE(path));
    if (!n || n >= ARRAYSIZE(path) - ARRAYSIZE(suffix)) return ERROR_BAD_PATHNAME;
    while (n && path[n - 1] != L'\\') --n;
    if (!n) return ERROR_BAD_PATHNAME;
    lstrcpyW(path + n, suffix);
    /* Explicit image, original quoted Unicode command line and working directory. */
    lstrcpyW(command, GetCommandLineW());
    startup.cb = sizeof(startup);
    if (!CreateProcessW(path, command, NULL, NULL, FALSE, 0, NULL, NULL, &startup, &process))
        return GetLastError();
    CloseHandle(process.hThread);
    if (feedback_enabled) startup_feedback();
    DWORD code;
    DWORD wait = WaitForSingleObject(process.hProcess, probe ? 60000 : INFINITE);
    if (wait == WAIT_TIMEOUT) {
        TerminateProcess(process.hProcess, ERROR_TIMEOUT);
        code = ERROR_TIMEOUT;
    } else if (wait != WAIT_OBJECT_0 || !GetExitCodeProcess(process.hProcess, &code)) {
        code = GetLastError();
        if (!code) code = ERROR_GEN_FAILURE;
    }
    CloseHandle(process.hProcess);
    return code;
}

void WINAPI start(void) {
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32);
    SetDllDirectoryW(L"");
    /* A presence marker, not a single-instance lock. Windows closes the handle
       when this process exits, after the child has finished. Only the installer's
       non-interactive Qt probe may run while the install tree is changing. */
    int argc = 0;
    LPWSTR *argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv) ExitProcess(ERROR_INVALID_PARAMETER);
    BOOL probe = argc == 2 && !lstrcmpW(argv[1], L"--internal-setup-check");
    BOOL preflight = argc == 2 && !lstrcmpW(argv[1], L"--internal-runtime-check");
    BOOL smoke = argc == 2 && !lstrcmpW(argv[1], L"--internal-smoke-test");
    LocalFree(argv);
    if (probe || preflight) {
        SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    } else {
        HANDLE marker = CreateMutexW(NULL, FALSE, L"Global\\LoudspeakerStudio.Running");
        HANDLE maintenance = OpenMutexW(SYNCHRONIZE, FALSE, L"Global\\LoudspeakerStudio.Maintenance");
        if (!marker || maintenance || GetLastError() != ERROR_FILE_NOT_FOUND) {
            MessageBoxW(NULL, L"Cannot start safely. Finish installation or removal and try again.",
                        title, MB_ICONWARNING | MB_OK);
            ExitProcess(ERROR_BUSY);
        }
    }
    WCHAR test[2];
    BOOL unattended = probe || preflight ||
        (GetEnvironmentVariableW(L"LSS_BUILD_TEST", test, 2) == 1 && test[0] == L'1');
    Package package = reconcile(read_view(KEY_WOW64_32KEY), read_view(KEY_WOW64_64KEY));
    Decision reason = check_runtime(package, package.state == INSTALLED
                                    && package.version >= MINIMUM && files_ok());
    if (preflight) ExitProcess((DWORD)reason);
    if (reason != READY) {
        if (!unattended) requirement(reason, package.version);
        ExitProcess(ERROR_INSTALL_FAILURE + (DWORD)reason);
    }
    DWORD code = run(probe, !probe && !smoke);
    if (code && !unattended) {
        WCHAR message[256];
        wsprintfW(message, L"LoudspeakerStudio could not start or closed unexpectedly "
                  L"(code 0x%08lX).\nPlease check the extracted files and local diagnostics.", code);
        MessageBoxW(NULL, message, title, MB_ICONERROR | MB_OK);
    }
    ExitProcess(code);
}
