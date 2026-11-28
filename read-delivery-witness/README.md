# Read Delivery Witness

Approval to start a read is not necessarily approval to deliver its result later. A fictional documentation agent reads a manual under a temporary grant and buffers one result. Before the queue hands it off, time can advance, approval can change, or the destination can drift.

## Run

Node.js 18+; no dependencies, credentials, remote services, or real data.

    node read-delivery-witness/witness.cjs
    node --test read-delivery-witness/witness.test.cjs

## What changes at release

Both policies see the same start snapshot, buffer, release time and destination. The baseline checks at read start. The second policy repeats the exact-grant check inside the mock sink, binding the original grant ID and resource to the actual recipient. A replacement grant does not inherit the original buffered request. The expiration instant itself is outside the grant window. Missing authority holds the batch without sending even an empty response envelope.

| Set and policy | Valid releases | Invalid releases | Unknown-authority releases | Holds | Initial rejects | Checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 9 curated, start only | 3 | 4 | 1 | 0 | 1 | 9 |
| 9 curated, release recheck | 3 | 0 | 0 | 5 | 1 | 17 |
| 64-case grid, start only | 4 | 44 | 16 | 0 | 0 | 64 |
| 64-case grid, release recheck | 4 | 0 | 0 | 60 | 0 | 128 |

The grid crosses four decision times, four authority snapshots, two destinations and two payload sizes. It is a deterministic stress grid, not training data or a real-traffic estimate. A release is one observed callback, not a row count: two of the four valid grid releases are empty. The authority-outage cases are classified unknown by design, even when other visible evidence could justify a hold. The recheck does not recover valid-but-unverified results during outages and does not estimate retry latency.

## Limits and prior art

This fixture models one trusted synchronous sink, one clock and one batch. It does not validate distributed freshness, retry semantics, streaming, already delivered data, or an actual authorization service. In a deployed design, a separate check in the agent followed by a later independent delivery would not provide the same guarantee.

[Complete mediation, Saltzer and Schroeder](https://users.ece.cmu.edu/~adrian/630-f05/readings/saltzer-schroeder-protection_information.pdf) is the underlying principle. [AWS RDS IAM documentation](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html) provides one useful distinction: sign-in token expiry does not end an established session. The experiment is about the agent's own delivery policy, not testing AWS or describing an AWS vulnerability.
