import pytest
from src.dynamic_autoscaler import DecisionEngine, ScalingPolicyConfig

def test_compute_desired_scale_up():
    policy = ScalingPolicyConfig(min_instances=1, max_instances=10, target_utilization=0.5, scale_up_step=2, scale_down_step=1)
    engine = DecisionEngine(policy)
    # current 2 instances, observed metric twice the target -> ideal = ceil(2 * (1.0/0.5)) = 4
    desired = engine.compute_desired_instances(2, 1.0)
    assert desired == 4 or desired == 4  # allow for step logic

def test_compute_desired_clamp():
    policy = ScalingPolicyConfig(min_instances=2, max_instances=3, target_utilization=0.5)
    engine = DecisionEngine(policy)
    desired = engine.compute_desired_instances(10, 1.0)
    assert desired <= 3 and desired >= 2
