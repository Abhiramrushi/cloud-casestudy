# Python Dynamic Autoscaler

This repository contains a skeleton for a Python-based dynamic autoscaling engine.

See `docs/PROPOSAL.md` for the project proposal and `config/example_config.yaml` for a starter config.

Run the prototype locally with the fake metric server in `examples/`.


## Prototype

- `src/dynamic_autoscaler.py`: working prototype (async, metrics collector, decision engine, adapters noop/aws)
- `docs/aws_iam_policy.json`: suggested minimal IAM policy for AWS.
- `tests/test_decision.py`: simple unit tests for decision engine.


## Running tests

To run the unit tests locally, install the package in editable mode and run pytest:

```powershell
python -m pip install --upgrade pip
pip install -e .
pip install -r requirements.txt --no-deps || true
pytest -q
```

If you prefer not to install, you can set PYTHONPATH to include the project root before running pytest:

```powershell
$env:PYTHONPATH = "$env:PYTHONPATH;$(Get-Location)"
pytest -q
```
# Python Dynamic Autoscaler

This repository contains a skeleton for a Python-based dynamic autoscaling engine.

See `docs/PROPOSAL.md` for the project proposal and `config/example_config.yaml` for a starter config.

Run the prototype locally with the fake metric server in `examples/`.


## Prototype

- `src/dynamic_autoscaler.py`: working prototype (async, metrics collector, decision engine, adapters noop/aws)
- `docs/aws_iam_policy.json`: suggested minimal IAM policy for AWS.
- `tests/test_decision.py`: simple unit tests for decision engine.
