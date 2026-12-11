import struct, zstandard, texture2ddecoder
from PIL import Image
def load(path):
    raw = zstandard.ZstdDecompressor().decompress(open(path, 'rb').read(), max_output_size=1 << 31)
    assert raw[:4] == b'DDS '
    h, w = struct.unpack_from('<II', raw, 12); mips = max(1, struct.unpack_from('<I', raw, 28)[0])
    fourcc = raw[84:88]; off = 128; arr = 1; fmt = None
    if fourcc == b'DX10':
        fmt, dim, misc, arr, misc2 = struct.unpack_from('<IIIII', raw, 128); off = 148
    else:
        fmt = {b'DXT1': 71}.get(fourcc, fourcc)
    bc1 = fmt in (71, 72); bpb = 8 if bc1 else 16
    rgba = fmt in (28, 87) or fourcc == b'\x00\x00\x00\x00'
    def size(W, H): return W * H * 4 if rgba else max(1, (W + 3) // 4) * max(1, (H + 3) // 4) * bpb
    per = 0; W, H = w, h
    for m in range(mips): per += size(W, H); W = max(1, W // 2); H = max(1, H // 2)
    def layer(i):
        o = off + per * i; data = raw[o:o + size(w, h)]
        if rgba: return Image.frombytes('RGBA', (w, h), data)
        dec = texture2ddecoder.decode_bc1(data, w, h) if bc1 else texture2ddecoder.decode_bc7(data, w, h)
        return Image.frombytes('RGBA', (w, h), dec, 'raw', 'BGRA')
    return {'w': w, 'h': h, 'arr': arr, 'mips': mips, 'fmt': fmt, 'layer': layer}
