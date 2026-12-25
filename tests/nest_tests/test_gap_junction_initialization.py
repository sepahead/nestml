# -*- coding: utf-8 -*-
#
# test_gap_junction_initialization.py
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

from pathlib import Path

import nest
import numpy as np
import pytest

from pynestml.frontend.pynestml_frontend import generate_nest_target


def test_gap_junction_step_and_buffers_are_initialized_and_finite(tmp_path: Path):
    repo_root = Path(__file__).resolve().parents[2]
    model_path = repo_root / "models/neurons/iaf_psc_exp_neuron.nestml"
    target_dir = tmp_path / "target"
    install_dir = tmp_path / "install"
    nest_prefix = nest.build_info["prefix"].rstrip("\x00")

    error = generate_nest_target(
        input_path=str(model_path),
        target_path=str(target_dir),
        install_path=str(install_dir),
        module_name="nestml_gap_init_test_module",
        suffix="_gap_init_test",
        logging_level="ERROR",
        codegen_opts={
            "nest_path": nest_prefix,
            "gap_junctions": {
                "enable": True,
                "gap_current_port": "I_stim",
                "membrane_potential_variable": "V_m",
            },
        },
    )
    assert not error

    header = (target_dir / "iaf_psc_exp_neuron_gap_init_test.h").read_text(encoding="utf-8")
    source = (target_dir / "iaf_psc_exp_neuron_gap_init_test.cpp").read_text(encoding="utf-8")
    assert "double gap_junction_step = 0.0;" in header
    assert "long lag_ = 0;" in header
    assert "double sumj_g_ij_ = 0.0;" in header
    assert "gap_junction_step = 0.0;" in source

    for wfr_order in (0, 1, 3):
        nest.ResetKernel()
        nest.Install(str(install_dir / "nestml_gap_init_test_module.so"))
        nest.resolution = 0.1
        nest.wfr_comm_interval = 2.0
        nest.wfr_interpolation_order = wfr_order

        pre = nest.Create("iaf_psc_exp_neuron_gap_init_test")
        post = nest.Create("iaf_psc_exp_neuron_gap_init_test")
        pre.E_L = -70.0
        post.E_L = -80.0
        nest.Connect(
            pre,
            post,
            conn_spec={"rule": "one_to_one", "make_symmetric": True},
            syn_spec={"synapse_model": "gap_junction"},
        )
        mm = nest.Create("multimeter", params={"record_from": ["V_m"]})
        nest.Connect(mm, post)
        nest.Simulate(200.0)
        vm = np.asarray(mm.get("events")["V_m"], dtype=float)
        assert vm.size > 0
        assert np.all(np.isfinite(vm))
        assert -85.0 <= float(np.min(vm)) <= float(np.max(vm)) <= -65.0
