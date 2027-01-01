# Release checklist for yosr-quant-ladder 0.1.0

Prepared on 2027-01-01. Nothing below has been published to PyPI, and the GitHub repo is private.

## Already done

- [x] Library, CLI `yosr-quant-ladder`, local tests, README, changelog, security policy
- [x] Local pytest suite passes
- [x] `uv build` produced the wheel and sdist; `twine check` passed
- [x] The wheel was installed in a fresh virtual environment and the CLI ran
- [x] Full 574-row x 7-level quantization ladder + noise check + wllama browser comparison on Yosr JSON Extractor 0.8B; reports in `reports/`
- [x] Pushed to the private repo `wzohny/yosr-quant-ladder`

## Before publishing

- [ ] Review the README and `reports/0.8b/report.md`
- [ ] Rebuild if anything changed: `rm -rf dist && uv build && twine check dist/*`

## Publish (you)

```bash
cd yosr-quant-ladder
twine upload dist/*
```

- [ ] Check https://pypi.org/project/yosr-quant-ladder/ shows 0.1.0
- [ ] In a fresh environment: `pip install yosr-quant-ladder==0.1.0 && yosr-quant-ladder --version`

## Make the repo & Space public (you)

- [ ] `gh repo edit wzohny/yosr-quant-ladder --visibility public`
- [ ] Make the private HF Space `YosrAI/yosr-quant-ladder` public once reviewed
- [ ] Optional: tag the release, `git tag v0.1.0 && git push origin v0.1.0`
