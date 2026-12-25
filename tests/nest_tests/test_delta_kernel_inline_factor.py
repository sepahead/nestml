# -*- coding: utf-8 -*-
#
# test_delta_kernel_inline_factor.py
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

import os
import tempfile

import nest
import numpy as np

from pynestml.frontend.pynestml_frontend import generate_nest_target


def _codegen_opts():
    if "build_info" in dir(nest) and "prefix" in nest.build_info:
        prefix = nest.build_info["prefix"].split("\x00", 1)[0].strip()
        if prefix and os.path.isdir(prefix):
            return {"nest_path": prefix}
    return {}


class TestDeltaKernelInlineFactor:
    r"""Verify delta-kernel factors containing rational or power expressions parse as NESTML."""

    def test_delta_kernel_inline_rational_and_power_factors(self):
        nestml_src = """
model delta_inline_factor_neuron:
    state:
        V_rat mV = 0 mV
        V_pow mV = 0 mV

    parameters:
        a real = 2.0
        C_m pF = 250 pF
        tau_m ms = 10 ms

    equations:
        kernel K_delta = delta(t)
        inline I_rat pA = convolve(K_delta, spikes) * 1 pA
        inline I_pow pA = (a ** 2) * convolve(K_delta, spikes) * 1 pA
        V_rat' = -V_rat / (10 ms) + I_rat / (250 pF)
        V_pow' = -V_pow / tau_m + I_pow / C_m

    input:
        spikes <- spike

    output:
        spike

    update:
        integrate_odes()
"""
        module_name = "delta_inline_factor_module"
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = os.path.join(tmpdir, "delta_inline_factor_neuron.nestml")
            target_path = os.path.join(tmpdir, "target")
            install_path = os.path.join(tmpdir, "install")
            with open(input_path, "w", encoding="utf-8") as handle:
                handle.write(nestml_src)

            generate_nest_target(
                input_path=input_path,
                target_path=target_path,
                install_path=install_path,
                logging_level="ERROR",
                module_name=module_name,
                codegen_opts=_codegen_opts(),
            )

            nest.ResetKernel()
            nest.resolution = 0.1
            nest.Install(module_name)

            neuron = nest.Create("delta_inline_factor_neuron")
            sg = nest.Create("spike_generator", params={"spike_times": [10.0]})
            nest.Connect(sg, neuron, syn_spec={"weight": 1000.0, "delay": 0.1})

            mm = nest.Create(
                "multimeter",
                params={"record_from": ["V_rat", "V_pow"], "interval": nest.resolution},
            )
            nest.Connect(mm, neuron)

            nest.Simulate(20.0)
            events = mm.get("events")
            # Weight 1000 with factor 1/250 gives +4.0 mV jump; factor a**2 / C_m = 4/250 gives +16.0 mV jump.
            np.testing.assert_allclose(np.amax(events["V_rat"]), 4.0, rtol=1e-5)
            np.testing.assert_allclose(np.amax(events["V_pow"]), 16.0, rtol=1e-5)
