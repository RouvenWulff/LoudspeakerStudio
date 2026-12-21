/* Windows v14 x64 prerequisite policy. Versions compare as three numeric words. */
typedef unsigned long long Version;
#define VERSION_OF(a, b, c) (((Version)(a) << 32) | ((Version)(b) << 16) | (c))
#define MINIMUM VERSION_OF(14, 44, 35211)
#define MINIMUM_TEXT L"14.44.35211"

typedef enum { ABSENT, INVALID, INSTALLED } State;
typedef struct { State state; Version version; } Package;
/* Stable exit codes for the setup-only runtime check. */
typedef enum { READY = 0, MISSING = 1, UPDATE = 2, REPAIR = 3 } Decision;

static Version parse_version(const wchar_t *s) {
    unsigned parts[4] = {0, 0, 0, 0};
    unsigned i;
    if (*s == L'v' || *s == L'V') ++s;
    for (i = 0; i < 4; ++i) {
        if (*s < L'0' || *s > L'9') return 0;
        do {
            parts[i] = parts[i] * 10 + (*s++ - L'0');
            if (parts[i] > 65535) return 0;
        } while (*s >= L'0' && *s <= L'9');
        if (!*s && i >= 2) return VERSION_OF(parts[0], parts[1], parts[2]);
        if (*s++ != L'.') return 0;
    }
    return 0;
}

static Package reconcile(Package a, Package b) {
    if (a.state == ABSENT) return b;
    if (b.state != ABSENT && (b.state != a.state || a.version != b.version))
        a.state = INVALID;
    return a;
}

static Decision check_runtime(Package package, int files_ok) {
    if (package.state == ABSENT) return MISSING;
    if (package.state != INSTALLED || (package.version >> 32) != 14) return REPAIR;
    if (package.version < MINIMUM) return UPDATE;
    return files_ok ? READY : REPAIR;
}

static int compatible_file(Version version, int primary) {
    /* Auxiliary DLLs can have their own servicing history. */
    return (version >> 32) == 14 && (!primary || version >= MINIMUM);
}
