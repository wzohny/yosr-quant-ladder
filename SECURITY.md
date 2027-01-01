# Security policy

`yosr-quant-ladder` runs local GGUF models through your local `llama.cpp` binaries (`llama-server` and `llama-perplexity`) on local eval files. It never uploads data, model weights, or predictions to external services.

The local `llama-server` process binds to `127.0.0.1` only and is terminated automatically when each level finishes.

To report a security issue, please open a private advisory at
https://github.com/wzohny/yosr-quant-ladder/security/advisories/new
rather than a public issue.
