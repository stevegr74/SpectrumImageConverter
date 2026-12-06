# NIRVANA+ attribution and integration code licence

## NIRVANA+ engine

Designed and implemented by **Einar Saukas**, based on a 32-column multicolour
routine by Alone Coder and Einar Saukas. Original source is retained in `vendor`.
The full upstream instructions and licence are in `vendor/upstream_readme.txt`
(included as `NIRVANA_UPSTREAM_README.txt` in developer packs).

The upstream permission states:

> You can freely use the NIRVANA+ ENGINE to develop your own programs (even for
> commercial projects), as long as you clearly mention that it was developed using
> the NIRVANA+ ENGINE. It doesn't matter how you choose to do so.

The suggested attribution is **Powered by NIRVANA+**. Keep that attribution in
your distribution. Our adapted source changes the final ROM interrupt jump to
EI/RETI, so the standalone viewer does not require BASIC system variables.

Sources:

- <https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030002/NIRVANA%2BENGINE_SourceCode.zip>
- <https://github.com/z88dk/z88dk/blob/master/libsrc/target/zx/nirvanap/readme.txt>

## Viewer wrapper and build helpers in developer packs

MIT License - Copyright (c) 2026 SpectrumImageConverter contributors.

Permission is hereby granted, free of charge, to any person obtaining a copy of
the original SpectrumImageConverter viewer wrapper and build helpers included in
this pack, to deal in that software without restriction, including without
limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies, and to permit persons to whom it is furnished to do so, subject
to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of that software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN
AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

This permission covers the original wrapper and build helpers, not the third-party
engine or user-supplied image assets. Image rights remain with their respective
owners. This file does not change the licence of the rest of the converter.
