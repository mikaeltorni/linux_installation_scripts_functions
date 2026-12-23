# Develop and test the installer framework

[Back to the Linux Installation Scripts Functions README](../README.md)

## Tests

```bash
bash tests/run_tests.sh
```

The tests are simulation-only: they exercise the contract, the menu count
helpers, and loader resolution with a synthetic manifest in isolated Bash
subprocesses. No packages are installed and no desktop settings change.


The runner checks the syntax of the shell and Python sources, then runs every `tests/test_*.py` file.

The contract checks for generated support are listed in [Generated standalone installer support](standalone-support.md).
