"""Images made by the tests, byte by byte, with the size and the metadata a test asks for.

png() is a whole picture, all black. jpeg() and the three forms of webp() have the blocks of one, with
the size where each format keeps it, and a few bytes in place of the pixels: enough for ci/images.py,
which decodes nothing, and not for a browser. Each takes blocks, more blocks to carry before the image
data, as png_block(), jpeg_block() and webp_block() make them. The forged article has real ones (tests/forged/articles/),
and the browser tests compare their sizes with what Chrome reads from them.
"""
import struct
import zlib


def exif(orientation, order='<'):
    """EXIF metadata with two fields, the second the orientation, in either order of bytes."""
    fields = [struct.pack(order + 'HHII', 0x0100, 4, 1, 640), struct.pack(order + 'HHIHH', 0x0112, 3, 1, orientation, 0)]
    return {'<': b'II*\0', '>': b'MM\0*'}[order] + struct.pack(order + 'IH', 8, 2) + b''.join(fields) + bytes(4)


def png_block(name, content):
    return struct.pack('>I', len(content)) + name + content + struct.pack('>I', zlib.crc32(name + content))


def png(width, height, metadata=None, blocks=b''):
    rows = (b'\0' + bytes((width + 7) // 8)) * height  # one bit for each pixel
    return (b'\x89PNG\r\n\x1a\n' + png_block(b'IHDR', struct.pack('>IIBBBBB', width, height, 1, 0, 0, 0, 0))
            + (png_block(b'eXIf', metadata) if metadata else b'') + blocks + png_block(b'IDAT', zlib.compress(rows)) + png_block(b'IEND', b''))


def jpeg_block(marker, content):
    return bytes([0xFF, marker]) + struct.pack('>H', 2 + len(content)) + content


def jpeg(width, height, metadata=None, marker=0xC0, blocks=b''):
    """marker: the block with the size, C0 in an ordinary JPEG and C2 in a progressive one."""
    return (b'\xff\xd8' + jpeg_block(0xE0, b'JFIF\0\x01\x01\0\0\x01\0\x01\0\0') + (jpeg_block(0xE1, b'Exif\0\0' + metadata) if metadata else b'')
            + blocks + jpeg_block(0xC4, bytes(19)) + jpeg_block(marker, struct.pack('>BHHB', 8, height, width, 1) + b'\x01\x11\0')
            + jpeg_block(0xDA, b'\x01\x01\0\0\x3f\0') + b'\x12\x34\xff\x00\x56' + b'\xff\xd9')


def webp_block(name, content):
    return name + struct.pack('<I', len(content)) + content + bytes(len(content) % 2)


def webp(width, height, form='VP8 ', metadata=None, blocks=b''):
    """form: how the size is written: 'VP8 ' (lossy), 'VP8L' (lossless) or 'VP8X' (a file with more than the image)."""
    image = webp_block(b'VP8 ', b'\0\0\0\x9d\x01\x2a' + struct.pack('<HH', width, height) + b'\x12')
    if form == 'VP8L':
        image = webp_block(b'VP8L', b'\x2f' + struct.pack('<I', width - 1 | height - 1 << 14) + b'\x12')
    if form == 'VP8X':
        image = webp_block(b'VP8X', bytes([8 if metadata else 0, 0, 0, 0]) + (width - 1).to_bytes(3, 'little') + (height - 1).to_bytes(3, 'little')) + image
    content = b'WEBP' + image + blocks + (webp_block(b'EXIF', metadata) if metadata else b'')
    return b'RIFF' + struct.pack('<I', len(content)) + content


def picture(name, width=40, height=30):
    """An image of the kind its name says."""
    return {'png': png, 'jpg': jpeg, 'jpeg': jpeg, 'webp': webp}[name.rsplit('.', 1)[1].lower()](width, height)
