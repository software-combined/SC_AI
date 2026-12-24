# Bootstrap runtime licences

On 23 December 2026, all six install-only CPython 3.14.11 archives in
[`runtime.lock`](../../router/packaging/runtime.lock) matched the sizes and
SHA-256 hashes from [build 20261215](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215).
Each contained the required interpreter and licence. All 15,441 regular
files matched the corresponding files in the six verified full archives.

| Platform | Install-only archive bytes | Regular files matched |
|---|---:|---:|
| macOS arm64 | 24,283,713 | 1,788 |
| macOS x86_64 | 24,174,851 | 1,785 |
| Linux x86_64 | 68,364,258 | 3,619 |
| Linux arm64 | 53,047,687 | 3,619 |
| Windows x86_64 | 51,811,021 | 2,315 |
| Windows arm64 | 48,947,341 | 2,315 |

Both Windows interpreters (`python.exe` and `pythonw.exe`) have the expected
machine type for their target. These are archive checks, not installation
tests or a new approval to distribute the binaries.

[The install-only inventory](../../router/packaging/runtime-notices.json) records the
43 licence and notice files per macOS and Linux archive and 44 per Windows
archive. They mainly cover Python and pip's bundled libraries. Preserve
the original notices in the runtime archives.

[The native inventory](../../router/packaging/runtime-components.json) records full
archive hashes, platform linking metadata, SPDX identifiers, exact upstream
source locations and notice sections. The application bundle now includes
[24 native notice sections](../../router/packaging/RUNTIME-NOTICES.txt).
The full archives have identical notices after line-ending normalisation.
The public copy omits two contributor email addresses in Fontconfig credits.
The inventory also records the hash of the original Fontconfig notice.

These cover Python/CNRI, bzip2, libffi, ncurses, mpdecimal, Expat, OpenSSL,
liblzma, SQLite, Tcl/Tk/Tix, libuuid, libedit, X11 libraries, zlib and Berkeley
DB. They also cover the Linux font libraries, including Fontconfig and FreeType.
This build includes the Zstandard and zlib-ng notices. Zstandard uses its
BSD-3-Clause option. No licence is changed to Apache-2.0 by this inventory.

## Source availability

The Linux `_dbm` extension links Berkeley DB 6.0.19 under the Sleepycat
licence. The exact source archive was downloaded and its pinned hash verified;
its licence confirms the source-availability condition recorded in the build.
The inventory supplies the Berkeley DB, CPython and build-source URLs and
hashes. A distributor must also provide complete application source with the
runtime distribution. Publish the reviewed `public-source.tar.gz` companion
beside the application bundle, and retain those source locations and notices.
Do not promote a binary distribution while its source companion is private
or unavailable. Existing mirrors and downloads need a separate approved
distribution change; local preparation does not repair them.

## Windows runtime basis

Both Windows archives contain `vcruntime140.dll` and `vcruntime140_1.dll`.
The x86_64 files are version 14.44.35211.0. The ARM64 package now contains
version 14.52.37029.0. The [upstream build configuration](https://github.com/astral-sh/python-build-standalone/blob/20261215/ci-targets.yaml)
selects Visual Studio 2022 for x86_64 and 2026 for ARM64. The Python-free
application bundle contains neither file.

**Before publishing any Windows ARM64 runtime**, confirm its distribution
basis with the owner. Do not treat the earlier decision as approval for these
new files. This applies to the runtime mirror and native packages, including beta.

On 20 October 2026 the repository owner accepted this basis for redistributing
the Visual Studio 2022 files without a purchased Visual Studio licence:

- SC AI Router is published as open source under Apache-2.0, an Open Source
  Initiative (OSI) approved licence.
- Clause 1.b.i of the [Visual Studio Community 2022 licence](https://visualstudio.microsoft.com/license-terms/vs2022-ga-community/)
  lets any number of an organisation's users develop and test applications
  released under OSI-approved licences.
- Microsoft's [2022 distributable list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
  lets a validly licensed Community 2022 user copy and distribute with a program
  the unmodified files in `VC\redist`, subject to the licence terms.

Section 4 of that licence, read on 20 October 2026, sets the distribution
conditions. For any distributed file, the licensee must add significant primary
functionality to it in its application (the router is that application), and
must require distributors and external end users to agree to terms that protect
the file at least as much as the licence. It may not distribute preview or beta
components, use Microsoft's trademarks in an application's name, or bring the
files under a licence that requires source disclosure.

Both Windows install paths ask for that agreement before the files arrive. The
installer shows [windows-runtime-terms.txt](../../router/packaging/native/windows-runtime-terms.txt)
as a page that must be accepted. `bootstrap.ps1` prints the same terms and
downloads the runtime only after the user types ACCEPT, or when IT runs it with
`-AcceptMicrosoftRuntimeTerms`. A silent installer run (`/SILENT` or
`/VERYSILENT`) skips the page, so IT that deploys silently accepts on users'
behalf, as with that switch. Installations that received the runtime before
this step did not see the terms.

The repository owner approved the terms text as written on 20 October 2026.
On 24 December 2026 Brent Maxwell, with the repository owner's authority,
approved changing the product name in it from SCG Router to Softcom AI. Nothing
else in it changed.
Every stable release publishes `bootstrap.ps1`, and every release ships the
notice, so any later change to the terms needs the owner's approval before it
merges.

Keep these conditions while relying on it: ship the DLLs unmodified, exactly as
in the checksum-pinned upstream archive; ship them only inside the router's
runtime; keep the end-user terms on both install paths; keep the router under
an OSI-approved licence; and keep the notice in
[RUNTIME-NOTICES.txt](../../router/packaging/RUNTIME-NOTICES.txt) that they remain
Microsoft's software under Microsoft's terms.

This is the owner's acceptance, not legal review. If the router stops being
OSI-licensed, or legal advice differs, stop
redistributing the DLLs: ship the runtime without them and have setup install
Microsoft's Visual C++ Redistributable from Microsoft instead.

## Windows ARM64 menu helper

The Windows ARM64 installer also includes a self-contained .NET 10 Windows Forms
menu helper. Its build retains the licence and third-party notices from the
Microsoft .NET and Windows Desktop ARM64 runtime packages under
`control/dotnet-notices/` in the staged resources. These files travel with the
helper in both the installer and the update resources.

The inventory and supplied notices close the technical inspection gap. They
do not assert universal legal clearance, ownership of earlier removed text,
or permission to change already published distributions.
