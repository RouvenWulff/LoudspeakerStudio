# Public Windows releases

All four pre-releases were published on 20 December 2026 (UTC).
The [changelog](../../../CHANGELOG.md) describes changes for users.
The tag identifies the released tree even as `main` moves on.

| Release | Commit | Published UTC |
| --- | --- | --- |
| [Alpha 1](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.1) | `3f244490ed5fe4d126e35e934b67503b48c68674` | 14:57:50 |
| [Alpha 2](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.2) | `aa1df3e1fc7f02a1617771be5b9a3f2402fb6b12` | 16:27:53 |
| [Alpha 3](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.3) | `d9722360396392099d657263d7871da6f8c6255d` | 17:31:49 |
| [Alpha 4](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4) | `29eeae8040474abc77f88cfa368665cff95180d4` | 19:01:09 |

## Alpha 4 evidence

The earlier [rehearsal](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50658841691)
at `061b3c3` failed native visual review. Deferring the progress message left
blank frames when a compatible plot contained mirrored or partial data.
See [intermediate paints](../../science/live-spatial.md#checking-intermediate-paints).

On the Intel iMac six synthetic native Qt replays recorded 516 empty
plot composites out of 1,047 before the correction and 0 out of 397 after
it. Extra clears caused extra paints. These counts describe the sampled
Qt output, not physical display refreshes. Median wheel handling for two
and three ways changed from 13.5 to 13.3 ms and 16.4 to 17.15 ms.
Median times to finish the isolated edits in the same comparison changed
from 436.65 to 290.45 ms and 687.3 to 403.65 ms. These are focused
observations, not general performance guarantees.

The maintainer accepted the corrected behavior on macOS and then the
Windows build. The [CI run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50663846102)
and [acceptance run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50663862982)
verified the same commit. Attempt 1 produced Windows artifact `17381586231`
and complete artifact `17381571850`. The distribution checks covered 324
Windows files and 3,592 corresponding source entries.

[Publication](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50666463507)
reused the complete artifact. A transient HTTP 503 on the rehearsal lookup
required retrying the failed job. Both build and package jobs were skipped.
The release was public after 148 seconds and the workflow finished after
153 seconds. All five assets were accessible without authentication.
The downloaded Windows ZIP matched the accepted binary byte for byte.
The public source digest and checksum matched the verified companion.

| Archive | SHA-256 |
| --- | --- |
| Windows x64 | `0374ded8e91fb8f4153d28adb36bc20b436dade725bb744697322a4b5a312d5d` |
| Corresponding source | `0145e800cd0fd5acc84a8eb1854a6e933d0be52b56ee1a766108f3d5d6917725` |

Workflow artifacts have limited retention. Use the public release assets
for long-term downloads. See [current status](../development-status.md)
for the scope of native and hosted verification.
