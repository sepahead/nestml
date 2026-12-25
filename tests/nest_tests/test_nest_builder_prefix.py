# -*- coding: utf-8 -*-
#
# test_nest_builder_prefix.py
#
# This file is part of NEST.
#
# Copyright (C) 2004 The NEST Initiative
#
# NEST is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 2 of the License, or
# (at your option) any later version.
#
# NEST is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with NEST.  If not, see <http://www.gnu.org/licenses/>.

import sys
import types
from unittest.mock import patch

from pynestml.codegeneration.nest_builder import NESTBuilder


def test_nest_builder_strips_trailing_nul_padding_from_prefix(tmp_path):
    fake_nest = types.SimpleNamespace(
        build_info={"prefix": str(tmp_path) + "\x00" * 32}
    )
    with patch.dict(sys.modules, {"nest": fake_nest}):
        builder = NESTBuilder({})
    assert builder.get_option("nest_path") == str(tmp_path)


def test_nest_builder_preserves_embedded_nul_bytes_for_downstream_rejection(tmp_path):
    raw = str(tmp_path) + "\x00trailing"
    fake_nest = types.SimpleNamespace(build_info={"prefix": raw})
    with patch.dict(sys.modules, {"nest": fake_nest}):
        builder = NESTBuilder({})
    assert builder.get_option("nest_path") == raw
