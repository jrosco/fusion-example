# fusion-example

A sample app-config for [fusion](https://github.com/jrosco/fusion) — the template your own app
repo should model. This is the **source of truth** for what infrastructure you want; it is
compiled and released from here (CI), never edited on a user's machine.

Declares resources as typed [Blood](https://github.com/anomalyco/blood) via the schema in
[fusion-provider-aws](https://github.com/jrosco/fusion-provider-aws)'s `model/` package. The
compiled binary just prints the desired stack as JSON, which the engine consumes.

## Configure

Edit `config.blood` (add buckets, remove them, change regions — it's real code).

## Build & deploy

```console
blood pkg lock
blood build config.main -o ./fusion-config
fusion plan ./fusion-config
fusion apply ./fusion-config
```