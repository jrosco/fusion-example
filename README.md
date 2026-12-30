# Fusion example

A Blood configuration using [Fusion Core](https://github.com/jrosco/fusion) at
`6d8181c` and [AWS v0.12.0](https://github.com/jrosco/fusion-provider-aws/tree/v0.12.0).
The config binary prints a manifest. Fusion, not the config program, contacts
providers. The provider IDs are still `aws/iam` and `aws/s3`.

## Start offline (Ubuntu or WSL)

Use Blood 0.0.25, Python 3, Git and a Phase 6 Fusion CLI. Run from this repo:

```sh
blood check && blood test
blood lint --dead --entry config.main
python3 tests/offline.py
# Or, when the CLI is not on PATH:
# FUSION_BIN=/absolute/path/to/fusion python3 tests/offline.py
```

The lockfile pins both packages. Initial dependency retrieval may require GitHub
access. The Python suite builds `config.main` into a temporary directory and
runs it with a disposable HOME, mock providers, file state and a local bare Git
remote. It does not use your AWS profile, installed providers or real state.
It covers dependency order, parallel creates, guards and retention, partial
failure recovery, stale plans, no-op reapply and cross-stack resolution.

## Stacks

| Stack | Resources and behaviour |
| --- | --- |
| `dev`, `prod` | IAM role and versioned S3 bucket. The explicit dependency orders the role before the bucket policy. The sample expiration rule applies to objects, not the bucket. |
| `lifecycle` | A reader role, a protected bucket depending on it, a retained bucket and a normal bucket. Independent operations can run concurrently. |
| `reports` | A separate bucket tagged with the `arn` output of the `dev` bucket. Deploy `dev` first. |

See [config.blood](config.blood). Use `aws.resource(payload, fusion.Options { ... })`
for normal declarations. `fusion.run` emits named stacks. The `reports` payload
uses `fusion.Input` because `aws.Tag.value` accepts only a string. Fusion resolves
`StackOutput` before invoking S3. A Blood test checks the resulting tag against
the AWS type. A reference does not deploy or lock the producer stack.

## Before using real AWS

**Do not apply the sample unchanged to an existing stack.** Check `prefix`, `reg`,
`expiry` and `protect` in `main` first. Preserve existing logical IDs, AWS names,
regions, policy ARNs, lifecycle rule IDs and expiration days. Changing the prefix
can schedule deletion of existing resources. For a new deployment choose a globally
unique S3 prefix. The sample uses 30-day expiration and `ap-southeast-2`.

This repo uses Git state (`fusion.json`); check the intended `origin`, stack and
AWS account. Back up state. Do not switch backends to bypass missing state. Use
`fusion state version dev` for an existing stack and follow [migration guidance](https://github.com/jrosco/fusion/blob/main/STATE.md#schema-2-to-3)
if needed. Install the matching v2 [AWS binaries](https://github.com/jrosco/fusion-provider-aws/tree/v0.12.0)
from a stable location. Even `plan` can contact AWS. The following examples are
**not** offline tests. Review each plan before applying; resources can incur costs.

```sh
blood build config.main -o ./config
fusion plan dev ./config --json --out dev.fplan
fusion plan show dev.fplan --json
fusion apply dev ./config --plan dev.fplan
fusion outputs dev
fusion plan reports ./config
```

A JSON report is not an executable plan. Saved plans require the original config
and are rechecked under lock. Use a fresh filename if state, provider, executable
or upstream data changes. Never commit plans. Review `reports` again when `dev`
changes; remove consumers before removing producers.

## Deletion protection and retention

```sh
fusion plan lifecycle ./config
fusion apply lifecycle ./config --parallelism 2
fusion plan lifecycle ./config --json
```

After an unchanged apply, `operations` should be empty. Fusion stores the guard
in state. Removing the protected declaration or destroying the stack will fail.
Protection does not prevent external AWS deletion or S3 object expiration.

To deliberately remove protection:

1. Leave the protected resource declared. Set `protect = false` in `main`, rebuild
   with `blood build config.main -o ./config`, and review `fusion plan lifecycle ./config`.
   Run `fusion apply lifecycle ./config --allow-unprotect` to record that change.
2. Only after that succeeds, remove the resource and review another plan, or run
   `fusion destroy lifecycle` if you intend to remove the stack. There is no
   `destroy --allow-unprotect` override. S3 buckets must be empty to delete.

`retain_on_delete` removes the retained bucket from Fusion state without deleting
it. It can continue to incur AWS charges. Re-adoption requires import approval.
Restore `protect = true` before using the protected example again.
