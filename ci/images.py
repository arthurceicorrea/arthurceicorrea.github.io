"""The images of the articles: what a file is, its width and height, and whether it may be published.

Used by ci/body.py, which turns a problem found here into a message with the article's file and the
line. The page writes the width and the height on each image, so that the browser keeps its place
and the text does not move while it loads. They are read from the file itself, without a package:
the three formats say their size in their first blocks, and nothing here decodes a pixel or changes
a byte, since an image is copied as it is (ADR 17).

A size is only worth writing if the file is what it says it is, and a file copied as it is takes to
the site everything in it. So size() refuses, with an ImageError that says what is wrong:

- a file whose content is not what its name says: a JPEG named .png, or something that is none of
  the three. .jpg and .jpeg are the same;
- a damaged or incomplete file. A PNG: each block, up to the last, IEND, has a checksum, and all
  are checked. A JPEG: the block with the size, the image data after it and the mark that ends it.
  A WebP: the length it declares, each block inside it, and the one with the image. And a width or
  a height of zero. What this cannot see is a wrong pixel inside a file whose blocks are whole;
- an animated PNG or WebP: it would play on its own, with no way to stop it, which WCAG 2.2.2 asks for;
- an image stored turned, with an orientation in its metadata (EXIF) that tells whoever shows it to
  turn it back, as a phone writes it. A browser that obeys shows an image whose width and height are
  not those in the file. It is refused, not turned: the build never repairs (ADR 16). Chrome obeys it
  in a JPEG and in a PNG, and not in a WebP (checked on 2026-12-15); it is refused in the three, since
  the same image would stand or lie depending on who shows it;
- an image that carries more than itself: metadata (EXIF, XMP, texts, a date, a thumbnail), which may
  say where, when and with what it was made; a block not known here; or bytes after the end of the
  image, where a phone puts a video and a program may have left what was cropped. Nobody sees any of it
  on the page, and it would be published with the file. It is refused, not taken out.

What an image may have is a list, PNG_SHOWN, JPEG_SHOWN with the three blocks of jpeg_extra(), and
WEBP_SHOWN: what is needed to show it as it was made. A colour profile is in it, since without one the
colours change, though it may hold the name of the screen it was made for. What is not in the list is
refused, whatever it is, so a kind of metadata nobody thought of is refused too.
"""
import os
import re
import struct
import types
import zlib

KINDS = {'.png': 'PNG', '.jpg': 'JPEG', '.jpeg': 'JPEG', '.webp': 'WebP'}
PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
# JPEG: the markers that open a block with the size of the image (SOF0 to SOF15). Three in that range are
# something else: C4 (Huffman tables), C8 (reserved) and CC (arithmetic coding).
JPEG_SIZE = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
# JPEG: the markers that stand alone, with no length after them: TEM and RST0 to RST7.
JPEG_ALONE = {0x01, *range(0xD0, 0xD8)}
# JPEG: where the image data stops, which is the first marker in it that is not a byte of the image (FF 00) or
# one of RST0 to RST7. It may be the end, or a block before the next part of a progressive image.
JPEG_NEXT = re.compile(rb'\xff+[^\x00\xff\xd0-\xd7]')
# The blocks each format needs to show an image as it was made: its size, its pixels, its transparency,
# its colours and its density. Every other block is refused; the application blocks of a JPEG, which carry
# a colour profile and metadata alike, are told apart by how they begin (jpeg_extra).
PNG_SHOWN = {b'IHDR', b'PLTE', b'IDAT', b'IEND', b'tRNS', b'gAMA', b'cHRM', b'sRGB', b'iCCP', b'cICP', b'mDCV', b'cLLI', b'sBIT', b'bKGD', b'pHYs'}
JPEG_SHOWN = JPEG_SIZE | {0xC4, 0xCC, 0xDA, 0xDB, 0xDC, 0xDD}  # tables, the image data, the number of lines, the restart interval
WEBP_SHOWN = {b'VP8X', b'VP8 ', b'VP8L', b'ALPH', b'ICCP'}
# What the messages call the blocks of metadata; another is called by its name in the file.
PNG_EXTRA = {b'eXIf': 'EXIF', b'tEXt': 'a text', b'zTXt': 'a text', b'iTXt': 'a text', b'tIME': 'a date'}
WEBP_EXTRA = {b'EXIF': 'EXIF', b'XMP ': 'XMP'}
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
        image = {'PNG': png, 'JPEG': jpeg, 'WebP': webp}[found](data)
        turned = orientation(image.exif) if image.exif is not None else 1
    except (struct.error, IndexError):  # a length or a block that goes past the end of the file
        raise ImageError('the file is damaged or incomplete: it ends before it should; export it again') from None
    width, height = image.size
    if not width or not height:
        raise ImageError('the file is damaged: it says its size is %d by %d; export it again' % (width, height))
    if image.animated:
        raise ImageError('it is animated, and would play on its own, with no way to stop it: export one still image of it')
    if turned != 1:
        raise ImageError('it is stored turned, with an orientation in its metadata (EXIF %d) that a browser obeys, so its width and height '
                         'are not those of what is shown: open it and export it upright, without that metadata' % turned)
    if image.extra:
        raise ImageError('it carries more than the image: %s; nobody sees it on the page, it would be published with the file, and it may say '
                         'where, when and with what the image was made: export the image again without it' % ', '.join(dict.fromkeys(image.extra)))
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


def read(size, exif, animated, extra, after):
    """What a file says of its image: size, its width and height; exif, its EXIF metadata, or None;
    animated; and extra, what it carries that is not needed to show it, by the name the messages give
    it. after: how many bytes the file has after the end of the image."""
    return types.SimpleNamespace(size=size, exif=exif, animated=animated,
                                 extra=extra + (['%d bytes after the end of the image' % after] if after > 0 else []))


def png(data):
    """What a PNG says of its image: blocks of a length, a name, the content and a checksum."""
    at, found, exif, pixels, animated, extra = len(PNG_SIGNATURE), None, None, False, False, []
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
        animated = animated or name == b'acTL'
        if name == b'eXIf':
            exif = content
        if name not in PNG_SHOWN:
            extra.append(PNG_EXTRA.get(name) or 'the block ' + name.decode('ascii', 'backslashreplace'))
        at += 12 + length
        if name == b'IEND':
            break
    if not pixels:
        raise damaged('the PNG has no image in it')
    return read(found, exif, animated, extra, len(data) - at)


def jpeg(data):
    """What a JPEG says of its image: blocks of a marker, a length and the content. After the block that
    starts the image data (FF DA) comes the data, up to the next marker: more blocks, in a progressive
    image, or the one that ends the file (FF D9)."""
    at, found, exif, pixels, extra = 2, None, None, False, []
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
            at += 2
            break
        length = struct.unpack_from('>H', data, at + 2)[0]
        content = data[at + 4:at + 2 + length]
        if marker in JPEG_SIZE and found is None:
            height, width = struct.unpack_from('>HH', content, 1)
            found = width, height
        if marker == 0xE1 and content.startswith(b'Exif\0\0') and exif is None:
            exif = content[6:]
        carried = jpeg_extra(marker, content)
        if carried:
            extra.append(carried)
        at += 2 + length
        if marker == 0xDA:  # the image data starts here
            pixels = True
            following = JPEG_NEXT.search(data, at)
            if not following:
                raise damaged('the JPEG has no end')
            at = following.start()
    if not pixels:
        raise damaged('the JPEG has no image in it')
    if found is None:
        raise damaged('the JPEG does not say its size')
    return read(found, exif, False, extra, len(data) - at)


def jpeg_extra(marker, content):
    """What a block of a JPEG is, if it is not needed to show the image, or None. Of the application blocks
    (E0 to EF), three are needed: JFIF, with the density, as long as it has no thumbnail; the colour profile;
    and Adobe's, which says how the colours are written."""
    if marker in JPEG_SHOWN:
        return None
    if marker == 0xE0:
        return None if content[:5] == b'JFIF\0' and content[12:] == b'\0\0' else 'a thumbnail'
    if marker == 0xE1 and content.startswith(b'Exif\0\0'):
        return 'EXIF'
    if marker == 0xE1 and content.startswith(b'http://ns.adobe.com/'):
        return 'XMP'
    if marker == 0xE2 and content.startswith(b'ICC_PROFILE\0'):
        return None
    if marker == 0xEE and content.startswith(b'Adobe\0'):  # Photoshop writes it longer, with tables of its own after it
        return None
    return {0xED: 'IPTC', 0xFE: 'a comment'}.get(marker, 'the block FF %02X' % marker)


def webp(data):
    """What a WebP says of its image: a RIFF file, with blocks of a name, a length and the
    content, filled to an even length. The size is in the first block: VP8X, when the file has more
    than the image, or the image itself, VP8 (with a space: lossy) or VP8L (lossless)."""
    end = 8 + struct.unpack_from('<I', data, 4)[0]
    if end > len(data):
        raise damaged('the WebP is shorter than it says')
    at, found, exif, pixels, animated, extra = 12, None, None, False, False, []
    while at < end:
        name, length = struct.unpack_from('<4sI', data, at)
        content = data[at + 8:at + 8 + length]
        if at + 8 + length > end:
            raise damaged('a block of the WebP goes past its end')
        if name in (b'VP8X', b'VP8 ', b'VP8L') and found is None:
            found = webp_size(name, content)
        pixels = pixels or name in (b'VP8 ', b'VP8L', b'ANMF')
        animated = animated or name in (b'ANIM', b'ANMF')
        if name == b'EXIF':
            exif = content[6:] if content.startswith(b'Exif\0\0') else content
        if name not in WEBP_SHOWN:
            extra.append(WEBP_EXTRA.get(name) or 'the block ' + name.decode('ascii', 'backslashreplace'))
        at += 8 + length + length % 2
    if not pixels:
        raise damaged('the WebP has no image in it')
    return read(found, exif, animated, extra, len(data) - end)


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
