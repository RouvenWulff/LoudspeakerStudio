/* Setup-only, statically linked verifier. Never execute the input here. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wincrypt.h>
#include <wintrust.h>
#include <softpub.h>
#include <winver.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

static int microsoft_signature(LPCWSTR path) {
    WINTRUST_FILE_INFO file = {0};
    WINTRUST_DATA trust = {0};
    GUID policy = WINTRUST_ACTION_GENERIC_VERIFY_V2;
    file.cbStruct = sizeof(file);
    file.pcwszFilePath = path;
    trust.cbStruct = sizeof(trust);
    trust.dwUIChoice = WTD_UI_NONE;
    trust.fdwRevocationChecks = WTD_REVOKE_WHOLECHAIN;
    trust.dwUnionChoice = WTD_CHOICE_FILE;
    trust.pFile = &file;
    trust.dwStateAction = WTD_STATEACTION_VERIFY;
    trust.dwProvFlags = WTD_REVOCATION_CHECK_CHAIN_EXCLUDE_ROOT;
    LONG result = WinVerifyTrust((HWND)INVALID_HANDLE_VALUE, &policy, &trust);
    printf("Authenticode status 0x%08lX\n", (unsigned long)result);
    int valid = 0;
    if (result == ERROR_SUCCESS) {
        CRYPT_PROVIDER_DATA *data = WTHelperProvDataFromStateData(trust.hWVTStateData);
        CRYPT_PROVIDER_SGNR *signer = data ? WTHelperGetProvSignerFromChain(data, 0, FALSE, 0) : NULL;
        CRYPT_PROVIDER_CERT *leaf = signer ? WTHelperGetProvCertFromChain(signer, 0) : NULL;
        WCHAR name[256];
        valid = leaf && leaf->pCert &&
            CertGetNameStringW(leaf->pCert, CERT_NAME_ATTR_TYPE, 0, szOID_COMMON_NAME,
                               name, ARRAYSIZE(name)) > 1 &&
            wcscmp(name, L"Microsoft Corporation") == 0;
    }
    trust.dwStateAction = WTD_STATEACTION_CLOSE;
    WinVerifyTrust((HWND)INVALID_HANDLE_VALUE, &policy, &trust);
    return valid;
}

/* The trusted x64 bundle has a 32-bit bootstrapper. Check the signed product
   and original filename, not the bootstrapper's PE machine or download name. */
static int product(LPCWSTR path) {
    DWORD size = GetFileVersionInfoSizeW(path, NULL);
    void *info = size ? malloc(size) : NULL;
    WCHAR *name = NULL;
    UINT length = 0;
    int valid = info && GetFileVersionInfoW(path, 0, size, info)
        && VerQueryValueW(info, L"\\StringFileInfo\\040904E4\\OriginalFilename",
                          (LPVOID *)&name, &length)
        && !wcscmp(name, L"VC_redist.x64.exe")
        && VerQueryValueW(info, L"\\StringFileInfo\\040904E4\\ProductName",
                          (LPVOID *)&name, &length)
        && !wcscmp(name, L"Microsoft Visual C++ v14 Redistributable (x64) - 14.52.37025");
    free(info);
    return valid;
}

int wmain(int argc, wchar_t **argv) {
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32);
    SetDllDirectoryW(L"");
    if (argc != 2 || !microsoft_signature(argv[1])) return 1;
    return product(argv[1]) ? 0 : 2;
}
