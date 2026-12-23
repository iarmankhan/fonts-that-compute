"""Shared pieces for fonts that compute: glyph creation, compiling rules, shaping."""

import io
import pathlib

import uharfbuzz as hb
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.DefaultTable import DefaultTable

from pack import pack

HERE = pathlib.Path(__file__).parent
BASE = HERE.parent.parent / "web/fonts/inter-regular.ttf"


class Lab:
    def __init__(self):
        self.font = TTFont(BASE)
        self.cmap = self.font.getBestCmap()
        del self.font["GSUB"]
        self.order = list(self.font.getGlyphOrder())
        self.layers = {}

    def glyph(self, name, width, draw=None, component=None, color=None):
        """Add a glyph: empty, drawn by `draw(pen)`, or a (optionally tinted) copy of `component`."""
        pen = TTGlyphPen(dict.fromkeys(self.order))
        if component:
            pen.addComponent(component, (1, 0, 0, 1, 0, 0))
            width = self.font["hmtx"][component][0]
            if color is not None:
                self.layers[name] = [(component, color)]
        elif draw:
            draw(pen)
        self.order.append(name)
        self.font["glyf"][name] = pen.glyph()
        self.font["hmtx"][name] = (width, 0)
        return name

    def compile(self, features, name, repeat=1):
        font = self.font
        font.setGlyphOrder(self.order)
        font["glyf"].glyphOrder = self.order
        addOpenTypeFeaturesFromString(font, "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n" + features, tables=["GSUB"])
        font["CPAL"] = buildCPAL([[(0.55, 0.36, 0.96, 1.0)]])
        font["COLR"] = buildCOLR(self.layers, version=0, glyphMap=font.getReverseGlyphMap())
        font["post"].formatType = 2.0
        font["post"].extraNames, font["post"].mapping = [], {}
        for record in font["name"].names:
            if record.nameID in (1, 4, 6, 16):
                record.string = name
        if repeat > 1:
            packed = DefaultTable("GSUB")
            packed.data = pack(font, repeat)
            font["GSUB"] = packed
        out = io.BytesIO()
        font.save(out)
        data = out.getvalue()
        (HERE / f"{name}.ttf").write_bytes(data)
        return data


def shaper(data):
    order = TTFont(io.BytesIO(data)).getGlyphOrder()
    font = hb.Font(hb.Face(hb.Blob(data)))

    def shape(text):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(font, buffer)
        return [order[i.codepoint] for i in buffer.glyph_infos]

    return shape
