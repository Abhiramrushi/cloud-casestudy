"""
Prototype Python Dynamic Autoscaler (simplified)

Run locally against the fake metric server:
1) Start examples/fake_metric_server.py
2) Run: python -m src.dynamic_autoscaler --config config/example_config.yaml

This prototype supports a noop adapter and an AWS adapter (requires boto3 and credentials).
It demonstrates metric polling, smoothing, decision engine, cooldown, and scaling action calls.
"""


from __future__ import annotations
import asyncio
import time
import math
import logging
import argparse
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

import aiohttp
import yaml

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")
logger = logging.getLogger("autoscaler")


@dataclass
class MetricSourceConfig:
    name: str
    endpoint: str
    weight: float = 1.0


@dataclass
class ScalingPolicyConfig:
    min_instances: int = 1
    max_instances: int = 50
    target_utilization: float = 0.6
    scale_up_step: int = 1
    scale_down_step: int = 1
    cooldown_seconds: int = 60
    stabilization_window_seconds: int = 120
    moving_average_samples: int = 5
    scale_up_threshold: float = 1.05
    scale_down_threshold: float = 0.9


@dataclass
class AppConfig:
    metric_sources: List[MetricSourceConfig] = field(default_factory=list)
    policy: ScalingPolicyConfig = field(default_factory=ScalingPolicyConfig)
    poll_interval_seconds: int = 15
    adapter: Dict[str, Any] = field(default_factory=lambda: {"type": "noop"})


class MetricsCollector:
    def __init__(self, sources: List[MetricSourceConfig], session: aiohttp.ClientSession):
        self.sources = sources
        self.session = session

    async def fetch_one(self, src: MetricSourceConfig) -> Optional[float]:
        try:
            async with self.session.get(src.endpoint, timeout=10) as resp:
                text = await resp.text()
                try:
                    data = await resp.json()
                except Exception:
                    try:
                        return float(text.strip()) * src.weight
                    except Exception:
                        logger.warning("Failed parse metric from %s: %s", src.name, text[:200])
                        return None
                # simple parser
                if isinstance(data, (int, float)):
                    return float(data) * src.weight
                if isinstance(data, dict):
                    for key in ("value", "metric", "result", "data"):
                        if key in data and isinstance(data[key], (int, float)):
                            return float(data[key]) * src.weight
                return None
        except Exception as e:
            logger.debug("Error fetching metric %s: %s", src.name, e)
            return None

    async def poll(self) -> Optional[float]:
        tasks = [self.fetch_one(src) for src in self.sources]
        results = await asyncio.gather(*tasks)
        nums = [r for r in results if isinstance(r, (int, float))]
        if not nums:
            return None
        return sum(nums) / len(nums)


class DecisionEngine:
    def __init__(self, policy: ScalingPolicyConfig):
        self.policy = policy
        self.history = []
        self.last_scale_time: Optional[float] = None

    def compute_desired_instances(self, current_instances: int, metric_value: float) -> int:
        policy = self.policy
        if policy.target_utilization <= 0:
            raise ValueError("target_utilization must be > 0")
        ratio = metric_value / policy.target_utilization
        ideal = max(1, math.ceil(current_instances * ratio))
        if ideal > current_instances:
            desired = min(current_instances + policy.scale_up_step, ideal)
        elif ideal < current_instances:
            desired = max(current_instances - policy.scale_down_step, ideal)
        else:
            desired = current_instances
        desired = max(policy.min_instances, min(policy.max_instances, desired))
        return desired

    def add_observation(self, metric_value: float, desired: int):
        ts = time.time()
        self.history.append({"ts": ts, "metric": metric_value, "desired": desired})
        cutoff = ts - self.policy.stabilization_window_seconds
        self.history = [h for h in self.history if h["ts"] >= cutoff]

    def should_scale(self, current_instances: int, desired_instances: int) -> bool:
        now = time.time()
        if self.last_scale_time and (now - self.last_scale_time) < self.policy.cooldown_seconds:
            return False
        if not self.history:
            return False
        desired_values = [h["desired"] for h in self.history]
        avg_desired = sum(desired_values) / len(desired_values)
        if desired_instances > current_instances:
            return avg_desired >= (current_instances + self.policy.scale_up_threshold)
        elif desired_instances < current_instances:
            return avg_desired <= (current_instances - self.policy.scale_down_threshold)
        return False

    def record_scale_action(self):
        self.last_scale_time = time.time()


class CloudAdapter(Protocol):
    async def get_current_instances(self) -> int: ...
    async def scale_to(self, desired_instances: int) -> None: ...


class NoopAdapter:
    def __init__(self, initial: int = 1):
        self.count = initial
    async def get_current_instances(self) -> int:
        return self.count
    async def scale_to(self, desired_instances: int) -> None:
        logger.info("[NOOP] Scaling %s -> %s", self.count, desired_instances)
        self.count = desired_instances


class AWSAutoScalingAdapter:
    def __init__(self, config: Dict[str, Any]):
        try:
            import boto3
        except Exception as e:
            raise RuntimeError("boto3 required for AWS adapter") from e
        self.client = boto3.client("autoscaling")
        self.group_name = config.get("autoscaling_group_name")
        if not self.group_name:
            raise ValueError("autoscaling_group_name required")

    async def get_current_instances(self) -> int:
        loop = asyncio.get_event_loop()
        def describe():
            resp = self.client.describe_auto_scaling_groups(AutoScalingGroupNames=[self.group_name])
            groups = resp.get("AutoScalingGroups", [])
            if not groups:
                raise RuntimeError(f"ASG not found: {self.group_name}")
            return int(groups[0].get("DesiredCapacity", 0))
        return await loop.run_in_executor(None, describe)

    async def scale_to(self, desired_instances: int) -> None:
        loop = asyncio.get_event_loop()
        def update():
            self.client.set_desired_capacity(AutoScalingGroupName=self.group_name, DesiredCapacity=int(desired_instances), HonorCooldown=False)
        await loop.run_in_executor(None, update)
        logger.info("AWS ASG %s set desired=%s", self.group_name, desired_instances)


class Autoscaler:
    def __init__(self, config: AppConfig, adapter: CloudAdapter):
        self.config = config
        self.adapter = adapter
        self.decision = DecisionEngine(config.policy)
        self.metric_buffer = []

    async def run_once(self):
        async with aiohttp.ClientSession() as session:
            collector = MetricsCollector(self.config.metric_sources, session)
            metric = await collector.poll()
            if metric is None:
                logger.warning("No metric received this poll")
                return
            self.metric_buffer.append(metric)
            if len(self.metric_buffer) > self.config.policy.moving_average_samples:
                self.metric_buffer.pop(0)
            smoothed = sum(self.metric_buffer) / len(self.metric_buffer)
            current_instances = await self.adapter.get_current_instances()
            desired = self.decision.compute_desired_instances(current_instances, smoothed)
            self.decision.add_observation(smoothed, desired)
            if desired == current_instances:
                logger.info("No scaling action needed (current=%s) metric=%.3f smoothed=%.3f", current_instances, metric, smoothed)
                return
            if self.decision.should_scale(current_instances, desired):
                logger.info("Scaling current=%s desired=%s metric=%.3f smoothed=%.3f", current_instances, desired, metric, smoothed)
                await self.adapter.scale_to(desired)
                self.decision.record_scale_action()
            else:
                logger.info("Desired=%s but hysteresis/cooldown prevented scaling", desired)

    async def run_loop(self):
        while True:
            try:
                await self.run_once()
            except Exception:
                logger.exception("Error during run_once")
            await asyncio.sleep(self.config.poll_interval_seconds)


def load_config(path: str) -> AppConfig:
    with open(path, "r") as f:
        raw = yaml.safe_load(f)
    metric_sources = []
    for m in raw.get("metric_sources", []):
        metric_sources.append(MetricSourceConfig(name=m.get("name"), endpoint=m.get("endpoint"), weight=m.get("weight", 1.0)))
    p = raw.get("policy", {})
    policy = ScalingPolicyConfig(
        min_instances=p.get("min_instances", 1),
        max_instances=p.get("max_instances", 50),
        target_utilization=p.get("target_utilization", 0.6),
        scale_up_step=p.get("scale_up_step", 1),
        scale_down_step=p.get("scale_down_step", 1),
        cooldown_seconds=p.get("cooldown_seconds", 60),
        stabilization_window_seconds=p.get("stabilization_window_seconds", 120),
        moving_average_samples=p.get("moving_average_samples", 5),
        scale_up_threshold=p.get("scale_up_threshold", 1.05),
        scale_down_threshold=p.get("scale_down_threshold", 0.9),
    )
    return AppConfig(metric_sources=metric_sources, policy=policy, poll_interval_seconds=raw.get("poll_interval_seconds", 15), adapter=raw.get("adapter", {"type":"noop"}))


def make_adapter(adapter_cfg: Dict[str, Any]):
    t = adapter_cfg.get("type", "noop")
    if t == "noop":
        return NoopAdapter(initial=adapter_cfg.get("initial", 1))
    if t == "aws":
        return AWSAutoScalingAdapter(adapter_cfg)
    raise ValueError(f"Unknown adapter type: {t}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = load_config(args.config)
    adapter = make_adapter(cfg.adapter)
    autoscaler = Autoscaler(cfg, adapter)
    try:
        asyncio.run(autoscaler.run_loop())
    except KeyboardInterrupt:
        logger.info("Exiting")


if __name__ == "__main__":
    main()
