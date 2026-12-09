# Workforce model reference checks

The production workforce scheduler allocates contacts in arrival order, reserving the earliest compatible future start within patience. Dedicated agents win ties. That is a reservation policy, not a general event-driven contact-centre dispatch model; later arrivals cannot fill an earlier gap on an agent already reserved for a future contact. The distinction should be considered when calibrating a real queue.

The independent integer-minute oracle in tests/test_workforce_reference.py enumerates legal start minutes instead of computing the earliest start with the production formula. It computes paid time, worked time, missed breaks and overtime through sets of occupied minutes. It checks aggregate, product, interval and team metrics on 576 exhaustive two-contact configurations, 100 seeded random integer workloads, empty and closing-time cases, and time-weighted coverage. It uses the same stated routing policy, not a different model of actual agent behaviour.

This checks implementation correctness on integer-time cases. It is not external review, empirical calibration, validation of exponential assumptions, or a proof for arbitrary continuous-time inputs. No credit for actual business benefit is warranted.
