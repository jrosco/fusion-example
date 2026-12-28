# ichor-example

A sample app-config for [ichor](https://github.com/jrosco/ichor) — the template your own app
repo should model. This is the **source of truth** for what infrastructure you want; it is
compiled and released from here (CI), never edited on a user's machine.

Declares resources as typed [Blood](https://github.com/anomalyco/blood) via
[ichor-model](https://github.com/jrosco/ichor-model). The compiled binary just prints the
desired stack as JSON, which the engine consumes.

## Configure

Edit `config.blood` (add buckets, remove them, change regions — it's real code).

## Build & deploy

```console
blood pkg lock
blood build config.main -o ./ichor-config
ichor plan ./ichor-config
ichor apply ./ichor-config
```