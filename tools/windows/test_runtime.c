/* Synthetic observations only. Never change system libraries or registry keys. */
#include <stddef.h>
#include "runtime_policy.h"
#define CHECK(condition) do { if (!(condition)) return __LINE__; } while (0)

int main(void) {
    Package missing = {ABSENT, 0}, broken = {INVALID, 0};
    Package installed = {INSTALLED, MINIMUM};
    Package newer = {INSTALLED, VERSION_OF(14, 52, 37029)};
    CHECK(check_runtime(reconcile(missing, missing), 0) == MISSING); /* Also x86 only */
    CHECK(check_runtime(broken, 1) == REPAIR);
    CHECK(check_runtime(reconcile(installed, newer), 1) == REPAIR);
    CHECK(check_runtime(reconcile(installed, missing), 1) == READY);
    CHECK(check_runtime(reconcile(missing, newer), 1) == READY);
    CHECK(check_runtime(newer, 0) == REPAIR);
    CHECK(check_runtime(newer, compatible_file(VERSION_OF(14, 34, 31931), 1)) == REPAIR);
    CHECK(compatible_file(VERSION_OF(14, 34, 31931), 0));
    CHECK(!compatible_file(0, 0));
    CHECK(compatible_file(MINIMUM, 1));
    CHECK(parse_version(MINIMUM_TEXT) == MINIMUM);
    installed.version = parse_version(L"v14.34.31931.0");
    CHECK(check_runtime(installed, 1) == UPDATE);
    installed.version = parse_version(L"14.44.35210");
    CHECK(check_runtime(installed, 1) == UPDATE);
    installed.version = parse_version(L"14.44.35211");
    CHECK(check_runtime(installed, 1) == READY);
    installed.version = parse_version(L"14.51.36246");
    CHECK(check_runtime(installed, 1) == READY);
    installed.version = parse_version(L"14.100.1");
    CHECK(check_runtime(installed, 1) == READY);
    CHECK(!parse_version(L"14.52"));
    CHECK(!parse_version(L"14.51.36247.0.0"));
    CHECK(!parse_version(L"14.65536.1"));
    installed.version = parse_version(L"v14.52.37bad");
    CHECK(check_runtime(installed, 1) == REPAIR);
    return 0;
}
