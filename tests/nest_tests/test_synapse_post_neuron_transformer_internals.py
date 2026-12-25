# -*- coding: utf-8 -*-
#
# test_synapse_post_neuron_transformer_internals.py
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

import math
from pathlib import Path

import nest
import pytest

from pynestml.frontend.pynestml_frontend import generate_nest_target


_NEURON_SRC = """model post_internals_test_neuron:
    state:
        V_m mV = -65.0 mV
    equations:
        V_m' = -(V_m - E_L) / tau_m + I_e / C_m
    parameters:
        C_m pF = 250.0 pF
        tau_m ms = 10.0 ms
        E_L mV = -65.0 mV
        V_th mV = -55.0 mV
        V_reset mV = -65.0 mV
        I_e pA = 500.0 pA
    input:
        spikes <- spike
    output:
        spike
    update:
        integrate_odes()
        if V_m >= V_th:
            V_m = V_reset
            emit_spike()
"""

_SYNAPSE_SRC = """model stdp_internals_test_synapse:
    state:
        w real = 1.0
        post_trace real = 0.0
    parameters:
        tau_post ms = 20.0 ms
        post_scale real = 2.0
        syn_only_param real = 3.0
    internals:
        inv_tau_post ms**-1 = 1.0 / tau_post
        post_step real = 0.5 * post_scale
        chained_rate ms**-1 = inv_tau_post
        syn_only_internal real = 2.0 * syn_only_param
    equations:
        post_trace' = -post_trace * chained_rate
    input:
        pre_spikes <- spike
        post_spikes <- spike
    output:
        spike
    onReceive(post_spikes):
        post_trace += post_step
    onReceive(pre_spikes):
        w += 0.01 * syn_only_internal * post_trace
        emit_spike(w)
    update:
        integrate_odes()
"""


def test_cogeneration_copies_referenced_synapse_internals_and_skips_synapse_only(tmp_path: Path):
    neuron_path = tmp_path / "post_internals_test_neuron.nestml"
    synapse_path = tmp_path / "stdp_internals_test_synapse.nestml"
    neuron_path.write_text(_NEURON_SRC, encoding="utf-8")
    synapse_path.write_text(_SYNAPSE_SRC, encoding="utf-8")

    target_dir = tmp_path / "target"
    install_dir = tmp_path / "install"
    nest_prefix = nest.build_info["prefix"].rstrip("\x00")
    error = generate_nest_target(
        input_path=[str(neuron_path), str(synapse_path)],
        target_path=str(target_dir),
        install_path=str(install_dir),
        module_name="stdp_internals_test_module",
        logging_level="ERROR",
        codegen_opts={
            "nest_path": nest_prefix,
            "weight_variable": {"stdp_internals_test_synapse": "w"},
            "neuron_synapse_pairs": [
                {
                    "neuron": "post_internals_test_neuron",
                    "synapses": {
                        "stdp_internals_test_synapse": {
                            "post_ports": ["post_spikes"],
                        }
                    },
                }
            ],
        },
    )
    assert not error

    # Inspect generated post-neuron header: referenced internals (and their
    # transitive parameter dependencies) must be copied; strictly synaptic
    # internals must NOT be copied onto the post neuron.
    paired_header = (
        target_dir / "post_internals_test_neuron__with_stdp_internals_test_synapse.h"
    ).read_text(encoding="utf-8")
    assert "inv_tau_post__for_stdp_internals_test_synapse" in paired_header
    assert "chained_rate__for_stdp_internals_test_synapse" in paired_header
    assert "post_step__for_stdp_internals_test_synapse" in paired_header
    assert "post_scale__for_stdp_internals_test_synapse" in paired_header
    assert "syn_only_internal__for_stdp_internals_test_synapse" not in paired_header

    # Live NEST simulation check
    nest.ResetKernel()
    nest.resolution = 0.1
    nest.Install(str(install_dir / "stdp_internals_test_module.so"))
    pre = nest.Create("post_internals_test_neuron__with_stdp_internals_test_synapse")
    post = nest.Create("post_internals_test_neuron__with_stdp_internals_test_synapse")
    nest.Connect(
        pre,
        post,
        syn_spec={
            "synapse_model": "stdp_internals_test_synapse__with_post_internals_test_neuron",
            "weight": 1.0,
            "delay": 1.0,
        },
    )
    nest.Simulate(50.0)
    post_trace = post.get("post_trace__for_stdp_internals_test_synapse")
    assert math.isfinite(post_trace) and post_trace > 0.0
    conns = nest.GetConnections(source=pre, target=post)
    assert conns.get("w") > 1.0
