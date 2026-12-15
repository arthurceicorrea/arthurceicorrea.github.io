"""The images of the articles: what a file is, its width and height, and whether it can be trusted.

Used by ci/body.py, which turns a problem found here into a message with the article's file and the
line. The page writes the width and the height on each image, so that the browser keeps its place
and the text does not move while it loads. They are read from the file itself, without a package:
the three formats say their size in their first blocks, and nothing here decodes a pixel or changes
a byte, since an image is copied as it is (ADR 17).

A size is only worth writing if the file is what it says it is. So size() refuses, with an
ImageError that says what is wrong:

- a file whose content is not what its name says: a JPEG named .png, or something that is none of
  the three. .jpg and .jpeg are the same;
- a damaged or incomplete file. A PNG: each block, up to the last, IEND, has a checksum, and all
  are checked. A JPEG: the block with the size, the image data after it and the mark that ends it.
  A WebP: the length it declares, each block inside it, and the one with the image. And a width or
  a height of zero. What this cannot see is a wrong pixel inside a file whose blocks are whole;
- an image stored turned, with an orientation in its metadata (EXIF) that tells whoever shows it to
  turn it back, as a phone writes it. A browser that obeys shows an image whose width and height are
  not those in the file. It is refused, not turned: the build never repairs (ADR 16). Chrome obeys it
  in a JPEG and in a PNG, and not in a WebP (checked on 2026-12-15); it is refused in the three, since
  the same image would stand or lie depending on who shows it.

Any other metadata passes.
"""
import os
import struct
import zlib

KINDS = {'.png': 'PNG', '.jpg': 'JPEG', '.jpeg': 'JPEG', '.webp': 'WebP'}
PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
# JPEG: the markers that open a block with the size of the image (SOF0 to SOF15). Three in that range are
# something else: C4 (Huffman tables), C8 (reserved) and CC (arithmetic coding).
JPEG_SIZE = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
# JPEG: the markers that stand alone, with no length after them: TEM and RST0 to RST7.
JPEG_ALONE = {0x01, *range(0xD0, 0xD8)}
ORIENTATION = 0x0112  # the EXIF field that says how the image is turned; 1 is upright


class ImageError(Exception):
    """A problem in an image's file, said so that it can follow the image's name: "is damaged: ..."."""


def size(path):
    """The width and the height, in pixels, of the PNG, JPEG or WebP file at path."""
    with open(path, 'rb') as f:
        data = f.read()
    named = KINDS[os.path.splitext(path)[1]]
    found = kind(data)
    if found != named:
        raise ImageError('its name says it is a %s, and its content is %s: export it again as what its name says, or rename it'
                         % (named, 'a ' + found if found else 'none of PNG, JPEG and WebP'))
    try:
        width, height, exif = {'PNG': png, 'JPEG': jpeg, 'WebP': webp}[found](data)
        turned = orientation(exif) if exif is not None else 1
    except (struct.error, IndexError):  # a length or a block that goes past the end of the file
        raise ImageError('the file is damaged or incomplete: it ends before it should; export it again') from None
    if not width or not height:
        raise ImageError('the file is damaged: it says its size is %d by %d; export it again' % (width, height))
    if turned != 1:
        raise ImageError('it is stored turned, with an orientation in its metadata (EXIF %d) that a browser obeys, so its width and height '
                         'are not those of what is shown: open it and export it upright, without that metadata' % turned)
    return width, height


def kind(data):
    """What the first bytes of a file say it is: PNG, JPEG, WebP, or None."""
    if data.startswith(PNG_SIGNATURE):
        return 'PNG'
    if data.startswith(b'\xff\xd8\xff'):
        return 'JPEG'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'WebP'
    return None


def damaged(what):
    return ImageError('the file is damaged or incomplete: %s; export it again' % what)


def png(data):
    """(width, height, EXIF or None) of a PNG: blocks of a length, a name, the content and a checksum."""
    at, found, exif, pixels = len(PNG_SIGNATURE), None, None, False
    while True:
        length, name = struct.unpack_from('>I4s', data, at)
        content = data[at + 8:at + 8 + length]
        if struct.unpack_from('>I', data, at + 8 + length)[0] != zlib.crc32(name + content):
            raise damaged('a block of the PNG does not match its checksum')
        if found is None and name != b'IHDR':
            raise damaged('the PNG does not start with its size')
        if name == b'IHDR':
            found = struct.unpack_from('>II', content)
        pixels = pixels or name == b'IDAT'
        if name == b'eXIf':
            exif = content
        if name == b'IEND':
            break
        at += 12 + length
    if not pixels:
        raise damaged('the PNG has no image in it')
    return (*found, exif)


def jpeg(data):
    """(width, height, EXIF or None) of a JPEG: blocks of a marker, a length and the content, up to the
    image data, which goes on to the marker that ends the file (FF D9)."""
    at, found, exif = 2, None, None
    while True:
        if data[at] != 0xFF:
            raise damaged('a block of the JPEG does not start where the one before it ends')
        marker = data[at + 1]
        if marker == 0xFF:  # a byte of filling before a marker
            at += 1
            continue
        if marker in JPEG_ALONE:
            at += 2
            continue
        if marker == 0xD9:
            raise damaged('the JPEG has no image in it')
        length = struct.unpack_from('>H', data, at + 2)[0]
        content = data[at + 4:at + 2 + length]
        if marker in JPEG_SIZE and found is None:
            height, width = struct.unpack_from('>HH', content, 1)
            found = width, height
        if marker == 0xE1 and content.startswith(b'Exif\0\0') and exif is None:
            exif = content[6:]
        at += 2 + length
        if marker == 0xDA:  # the image data starts here
            break
    if found is None:
        raise damaged('the JPEG does not say its size')
    if data.find(b'\xff\xd9', at) < 0:
        raise damaged('the JPEG has no end')
    return (*found, exif)


def webp(data):
    """(width, height, EXIF or None) of a WebP: a RIFF file, with blocks of a name, a length and the
    content, filled to an even length. The size is in the first block: VP8X, when the file has more
    than the image, or the image itself, VP8 (with a space: lossy) or VP8L (lossless)."""
    end = 8 + struct.unpack_from('<I', data, 4)[0]
    if end > len(data):
        raise damaged('the WebP is shorter than it says')
    at, found, exif, pixels = 12, None, None, False
    while at < end:
        name, length = struct.unpack_from('<4sI', data, at)
        content = data[at + 8:at + 8 + length]
        if at + 8 + length > end:
            raise damaged('a block of the WebP goes past its end')
        if name in (b'VP8X', b'VP8 ', b'VP8L') and found is None:
            found = webp_size(name, content)
        pixels = pixels or name in (b'VP8 ', b'VP8L', b'ANMF')
        if name == b'EXIF':
            exif = content[6:] if content.startswith(b'Exif\0\0') else content
        at += 8 + length + length % 2
    if not pixels:
        raise damaged('the WebP has no image in it')
    return (*found, exif)


def webp_size(name, content):
    """The width and the height in the first block of a WebP, each format with its own way to write them."""
    if name == b'VP8X':  # 24 bits each, less one
        return (int.from_bytes(content[4:7], 'little') + 1, int.from_bytes(content[7:10], 'little') + 1) if len(content) >= 10 else (0, 0)
    if name == b'VP8L':  # 14 bits each, less one, after a signature
        bits = struct.unpack_from('<I', content, 1)[0]
        if content[0] != 0x2F:
            raise damaged('the image in the WebP does not start as one')
        return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    if content[3:6] != b'\x9d\x01\x2a':
        raise damaged('the image in the WebP does not start as one')
    width, height = struct.unpack_from('<HH', content, 6)
    return width & 0x3FFF, height & 0x3FFF


def orientation(exif):
    """The orientation in a block of EXIF metadata, 1 to 8, or 1 if it has none: a TIFF header, which says
    the order of the bytes, and a table of fields of twelve bytes each."""
    order = {b'II': '<', b'MM': '>'}.get(exif[:2])
    if order is None:
        raise damaged('its EXIF metadata cannot be read')
    start = struct.unpack_from(order + 'I', exif, 4)[0]
    for i in range(struct.unpack_from(order + 'H', exif, start)[0]):
        field, _type, _count, value = struct.unpack_from(order + 'HHIH', exif, start + 2 + 12 * i)
        if field == ORIENTATION:
            return value if 1 <= value <= 8 else 1  # any other number says nothing, and the browser ignores it
    return 1
