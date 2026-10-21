"""Build minimal APKs (zip + binary AndroidManifest.xml) for the installer tests."""

import io
import struct
import zipfile

NO = 0xFFFFFFFF
RES = {"versionCode": 0x0101021B, "versionName": 0x0101021C, "minSdkVersion": 0x0101020C}


def _pool(strings, utf8):
    data, offsets = b"", []
    for s in strings:
        offsets.append(len(data))
        if utf8:
            b = s.encode()
            data += bytes([len(s), len(b)]) + b + b"\0"
        else:
            data += struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"
    data += b"\0" * (-len(data) % 4)
    header = 28
    start = header + 4 * len(strings)
    body = struct.pack(f"<{len(strings)}I", *offsets) + data
    return struct.pack("<HHIIIIII", 0x0001, header, header + len(body), len(strings), 0,
                       0x100 if utf8 else 0, start, 0) + body


def manifest(package, version_code, version_name, min_sdk=26, utf8=False, named_attrs=True):
    """`named_attrs=False` mimics obfuscated APKs whose android:* attribute names are empty strings."""
    attrs = ["versionCode", "versionName", "minSdkVersion"]
    strings = [a if named_attrs else "" for a in attrs] + ["package", "manifest", "uses-sdk", "application", package, version_name]
    idx = {s: i for i, s in enumerate(strings) if s}
    resmap = struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(attrs)) + struct.pack(f"<{len(attrs)}I", *(RES[a] for a in attrs))

    def element(name, attributes):
        body = b""
        for name_idx, raw, dtype, data in attributes:
            body += struct.pack("<IIIHBBI", NO, name_idx, raw, 8, 0, dtype, data)
        ext = struct.pack("<IIHHHHHH", NO, idx[name], 20, 20, len(attributes), 0, 0, 0)
        chunk = ext + body
        return struct.pack("<HHIII", 0x0102, 16, 16 + len(chunk), 1, NO) + chunk

    manifest_el = element("manifest", [
        (0, NO, 0x10, version_code),                          # versionCode (resource-mapped, int)
        (1, idx[version_name], 0x03, idx[version_name]),      # versionName (string)
        (idx["package"], idx[package], 0x03, idx[package]),   # package
    ])
    sdk_el = element("uses-sdk", [(2, NO, 0x10, min_sdk)])
    app_el = element("application", [])
    body = _pool(strings, utf8) + resmap + manifest_el + sdk_el + app_el
    return struct.pack("<HHI", 0x0003, 8, 8 + len(body)) + body


def apk(package, version_code, version_name, **kw) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("AndroidManifest.xml", manifest(package, version_code, version_name, **kw))
        z.writestr("classes.dex", b"dex\n035\0")
    return buf.getvalue()
