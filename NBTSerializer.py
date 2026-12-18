import struct

# Protocol 47 (Minecraft 1.8.x) NBT tag IDs
TAG_END = 0x00
TAG_BYTE = 0x01
TAG_SHORT = 0x02
TAG_INT = 0x03
TAG_LONG = 0x04
TAG_FLOAT = 0x05
TAG_DOUBLE = 0x06
TAG_BYTE_ARRAY = 0x07
TAG_STRING = 0x08
TAG_LIST = 0x09
TAG_COMPOUND = 0x0A
TAG_INT_ARRAY = 0x0B


def _encode_header(tag_id: int, name: str = "", inside_tag_list: bool = False) -> bytes:
    if inside_tag_list:
        return b""
    name_encoded = name.encode("utf-8")
    return struct.pack(">BH", tag_id, len(name_encoded)) + name_encoded


def serialize_tag_end():
    return struct.pack(">B", TAG_END)


def serialize_tag_byte(name: str = "", value: int = 0, inside_tag_list: bool = False):
    return _encode_header(TAG_BYTE, name, inside_tag_list) + struct.pack(">b", value)


def serialize_tag_short(name: str = "", value: int = 0, inside_tag_list: bool = False):
    return _encode_header(TAG_SHORT, name, inside_tag_list) + struct.pack(">h", value)


def serialize_tag_int(name: str = "", value: int = 0, inside_tag_list: bool = False):
    return _encode_header(TAG_INT, name, inside_tag_list) + struct.pack(">i", value)


def serialize_tag_long(name: str = "", value: int = 0, inside_tag_list: bool = False):
    return _encode_header(TAG_LONG, name, inside_tag_list) + struct.pack(">q", value)


def serialize_tag_float(name: str = "", value: float = 0.0, inside_tag_list: bool = False):
    return _encode_header(TAG_FLOAT, name, inside_tag_list) + struct.pack(">f", value)


def serialize_tag_double(name: str = "", value: float = 0.0, inside_tag_list: bool = False):
    return _encode_header(TAG_DOUBLE, name, inside_tag_list) + struct.pack(">d", value)


def serialize_tag_byte_array(name: str = "", values=b"", inside_tag_list: bool = False):
    if isinstance(values, (bytes, bytearray)):
        raw = bytes(values)
        count = len(raw)
    else:
        items = list(values)
        count = len(items)
        raw = struct.pack(f">{count}b", *items) if count else b""
    return _encode_header(TAG_BYTE_ARRAY, name, inside_tag_list) + struct.pack(">i", count) + raw


def serialize_tag_string(name: str, value: str, inside_tag_list: bool = False):
    value_encoded = value.encode("utf-8")
    return (
        _encode_header(TAG_STRING, name, inside_tag_list)
        + struct.pack(">H", len(value_encoded))
        + value_encoded
    )


def serialize_tag_list(name: str = "", list_tag_id: int = TAG_END, items=(), inside_tag_list: bool = False):
    items_list = list(items)
    if not items_list:
        return _encode_header(TAG_LIST, name, inside_tag_list) + struct.pack(">Bi", TAG_END, 0)

    payload_serializers = {
        TAG_BYTE: lambda v: serialize_tag_byte(value=v, inside_tag_list=True),
        TAG_SHORT: lambda v: serialize_tag_short(value=v, inside_tag_list=True),
        TAG_INT: lambda v: serialize_tag_int(value=v, inside_tag_list=True),
        TAG_LONG: lambda v: serialize_tag_long(value=v, inside_tag_list=True),
        TAG_FLOAT: lambda v: serialize_tag_float(value=v, inside_tag_list=True),
        TAG_DOUBLE: lambda v: serialize_tag_double(value=v, inside_tag_list=True),
        TAG_BYTE_ARRAY: lambda v: serialize_tag_byte_array(values=v, inside_tag_list=True),
        TAG_STRING: lambda v: serialize_tag_string("", v, inside_tag_list=True),
        TAG_INT_ARRAY: lambda v: serialize_tag_int_array(values=v, inside_tag_list=True),
    }

    encoded_items = bytearray()
    for item in items_list:
        if list_tag_id != TAG_BYTE_ARRAY and isinstance(item, (bytes, bytearray)):
            encoded_items.extend(item)
        elif list_tag_id in payload_serializers:
            encoded_items.extend(payload_serializers[list_tag_id](item))
        else:
            raise ValueError(f"Unsupported or unserialized item for list tag ID {list_tag_id}")

    return (
        _encode_header(TAG_LIST, name, inside_tag_list)
        + struct.pack(">Bi", list_tag_id, len(items_list))
        + bytes(encoded_items)
    )


def serialize_tag_compound(name: str = "", inside_tag_list: bool = False, tags=None):
    header = _encode_header(TAG_COMPOUND, name, inside_tag_list)
    if tags is None:
        return header
    return header + b"".join(tags) + serialize_tag_end()


def serialize_tag_int_array(name: str = "", values=(), inside_tag_list: bool = False):
    items = list(values)
    count = len(items)
    raw = struct.pack(f">{count}i", *items) if count else b""
    return _encode_header(TAG_INT_ARRAY, name, inside_tag_list) + struct.pack(">i", count) + raw


def serialize_tag_compount(name: str = ""):
    return serialize_tag_compound(name=name)


def serialize_trash_int_array(): #test
    tag_id = 0x0B
    name = "i_spadasz"
    name_encoded = name.encode("utf-8")
    values = [2147483641]
    name_length = len(name_encoded)
    array_length = len(values)
    data = (
            struct.pack('>B', tag_id)
            + struct.pack('>H', name_length)
            + name_encoded
            + struct.pack('>i', 2147483641))
    return data


def serialize_short_nbt(num):
    return struct.pack('>h', num)
