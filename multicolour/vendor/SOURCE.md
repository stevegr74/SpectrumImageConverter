# NIRVANA+ provenance

Engine author: Einar Saukas. Original engine source is `nirvana+.asm`.

Source archive downloaded from:
<https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030002/NIRVANA%2BENGINE_SourceCode.zip>

Upstream instructions/attribution licence downloaded from:
<https://raw.githubusercontent.com/z88dk/z88dk/master/libsrc/target/zx/nirvanap/readme.txt>

Retrieved 2026-12-06. The original source is preserved. `../viewer/nirvana_engine.asm`
adds an attribution/adaptation header and replaces the final `JP $38` with `EI; RETI`,
following the ROM-independent interrupt-tail approach also used by the z88dk port.
The three-byte replacement preserves subsequent code addresses. The wrapper supplies
explicit 48K/128K PAL timing rather than calling the ROM-detecting start routine.

The archive's example tile image is not bundled. No assembler executable or ROM is
included. `../assets.json` records SHA-256 hashes for rebuilt engine/viewer binaries.
See `../LICENSE.md` and `upstream_readme.txt` for permissions and required attribution.
