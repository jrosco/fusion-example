# iac-example

A sample app-config for [iac](https://github.com/jrosco/iac) — the template your own app
repo should model. This is the **source of truth** for what infrastructure you want; it is
compiled and released from here (CI), never edited on a user's machine.

Declares resources as typed [Blood](https://github.com/anomalyco/blood) via
[iac-model](https://github.com/jrosco/iac-model). The compiled binary just prints the
desired stack as JSON, which the engine consumes.

## Configure

Edit `config.blood` (add buckets, remove them, change regions — it's real code).

## Build & deploy

```console
blood pkg lock
blood build config.main -o ./iac-config
iac plan ./iac-config
iac apply ./iac-config
```