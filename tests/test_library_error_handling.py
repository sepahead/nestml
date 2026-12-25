# -*- coding: utf-8 -*-
#
# test_library_error_handling.py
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

import builtins
import subprocess
from unittest.mock import MagicMock

import pytest

from pynestml.codegeneration.nest_builder import NESTBuilder
from pynestml.codegeneration.nest_tools import NESTTools
from pynestml.codegeneration.python_standalone_target_tools import PythonStandaloneTargetTools
from pynestml.exceptions.code_generation_exception import CodeGenerationException
from pynestml.exceptions.invalid_path_exception import InvalidPathException


def test_nest_builder_raises_invalid_path_when_nest_missing(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "nest":
            raise ModuleNotFoundError("No module named 'nest'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(InvalidPathException, match="nest"):
        NESTBuilder(options={})


def test_detect_nest_version_ignores_unrelated_stderr_warnings(monkeypatch):
    fake_proc = MagicMock()
    fake_proc.communicate.return_value = (
        b"",
        b"/some/pkg.py:12: DeprecationWarning: noisy warning\n"
        b"__NEST_VERSION__=v3.10.0\n"
        b"atexit warning on stderr\n",
    )
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: fake_proc)
    assert NESTTools.detect_nest_version() == "v3.10.0"


def test_detect_nest_version_raises_code_generation_exception_on_empty_version(monkeypatch):
    fake_proc = MagicMock()
    fake_proc.communicate.return_value = (b"", b"__NEST_VERSION__=\n")
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: fake_proc)
    with pytest.raises(CodeGenerationException, match="nest_version"):
        NESTTools.detect_nest_version()


def test_python_standalone_initial_values_raises_code_generation_exception(monkeypatch):
    monkeypatch.setattr(
        PythonStandaloneTargetTools,
        "_get_model_parameters_and_state",
        classmethod(lambda cls, _path: ({}, {}, {})),
    )
    with pytest.raises(CodeGenerationException, match="dummy.nestml"):
        PythonStandaloneTargetTools.get_neuron_numerical_initial_values("dummy.nestml")
