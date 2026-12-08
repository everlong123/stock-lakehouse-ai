# -*- coding: utf-8 -*-
"""Cac bien dung chung cho toan bo khoa luan (import tu build_thesis de khong tao vong lap)."""
# Chuẩn bị đường dẫn và giá trị dùng chung giữa các phần sinh khóa luận.
from build_thesis import (T, doc, center, left, right, blank, field,
                          SV, GVHD, BOMON, KHOA, TRUONG, DE_TAI, THOI_GIAN,
                          KHOA_LUAN, CHUYEN_NGANH, FIG,
                          _set_font, _spacing, _no_autospace,
                          add_complex_field)
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

__all__ = ["T", "doc", "center", "left", "right", "blank", "field",
           "SV", "GVHD", "BOMON", "KHOA", "TRUONG", "DE_TAI", "THOI_GIAN",
           "KHOA_LUAN", "CHUYEN_NGANH", "FIG",
           "_set_font", "_spacing", "_no_autospace", "add_complex_field",
           "qn", "OxmlElement"]
