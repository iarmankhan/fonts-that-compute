"""Serialize a GSUB table with its whole program repeated `repeat` times.

Every repeat is just more entries in the lookup list pointing at the same lookup tables,
and every subtable sits behind a 32-bit extension offset, so nothing overflows.
"""

import struct

from fontTools.ttLib.tables.otBase import OTTableWriter


def u16(*values):
    return struct.pack(f">{len(values)}H", *values)


class _Ignore:
    def setValue(self, value):
        pass


def pack(font, repeat):
    table = font["GSUB"].table
    lookups = []
    for lookup in table.LookupList.Lookup:
        subtables = []
        for sub in lookup.SubTable:
            kind = lookup.LookupType
            if kind == 7:
                kind, sub = sub.ExtensionLookupType, sub.ExtSubTable
            writer = OTTableWriter(tableTag="GSUB")
            writer.localState = {"LookupType": _Ignore()}  # normally supplied by the parent lookup
            sub.compile(writer, font)
            subtables.append((kind, writer.getAllData()))
        lookups.append((lookup.LookupFlag, subtables))

    program = list(table.FeatureList.FeatureRecord[0].Feature.LookupListIndex)
    count = len(lookups)
    entries = list(range(count))  # which unique lookup each list entry points at
    feature = []
    for step in range(repeat):
        for index in program:
            if step == 0:
                feature.append(index)
            else:
                feature.append(len(entries))
                entries.append(index)

    # ScriptList: DFLT and latn, both using feature 0.
    script = u16(4, 0) + u16(0, 0xFFFF, 1, 0)
    scripts = u16(2) + b"DFLT" + u16(14) + b"latn" + u16(14 + len(script)) + script + script
    features = u16(1) + b"calt" + u16(8) + u16(0, len(feature), *feature)

    list_size = 2 + 2 * len(entries)
    # Lookup tables must start within 64 KB, so the biggest one goes last.
    order = sorted(range(count), key=lambda i: len(lookups[i][1]))
    heads, offset = [0] * count, list_size
    for i in order:
        heads[i] = offset
        offset += 6 + 10 * len(lookups[i][1])
    lookup_list = u16(len(entries), *[heads[i] for i in entries])
    total, blobs, position = offset, [], offset
    for head, (flag, subtables) in ((heads[i], lookups[i]) for i in order):
        n = len(subtables)
        lookup_list += u16(7, flag, n, *[6 + 2 * n + 8 * i for i in range(n)])
        for i, (kind, blob) in enumerate(subtables):
            record_at = head + 6 + 2 * n + 8 * i
            lookup_list += u16(1, kind) + struct.pack(">I", position - record_at)
            blobs.append(blob)
            position += len(blob)
    assert len(lookup_list) == total and max(heads) < 0x10000

    start = 10
    header = u16(1, 0, start, start + len(scripts), start + len(scripts) + len(features))
    return header + scripts + features + lookup_list + b"".join(blobs)
