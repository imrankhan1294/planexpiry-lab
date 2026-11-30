# When a completed scan misses an exception

An operations agent scans a fictional list of unresolved exceptions before it summarizes a maintenance window. The first page returns B from [B, C]. Before the next call, the list becomes [A, B]. Continuing at offset 1 returns B again. Deduplication leaves one seemingly valid exception and silently loses A.

This is an offline policy experiment. It has no agent credentials, live endpoints, or write permissions. All three policies issue the same requests to a mock API and start with the same six-call ceiling. They differ only in how they treat incomplete evidence:

- **Splice:** Continue from the saved offset, also retrying it after a 410. Deduplicate at the end. This is a lenient reference policy, not a recommended client.
- **Hold:** Require a revision on every page and stop if it changes, the cursor expires, or evidence is unavailable.
- **Restart:** Apply the same checks, but on a revision change or 410 discard the entire scan and restart once at offset zero.

Run with Node.js 18+; no dependencies:

```sh
node snapshot-witness/demo.cjs --self-test
```

## Results

| Fixtures | Policy | Exact reports | Wrong reports | Held | Requests |
| --- | --- | ---: | ---: | ---: | ---: |
| 16 stable lists | All three (each) | 16 | 0 | 0 | 33 |
| 660 changed-list cases | Splice | 177 | 318 | 165 | 1,665 |
| 660 changed-list cases | Hold | 0 | 0 | 660 | 1,155 |
| 660 changed-list cases | Restart | 330 | 0 | 330 | 1,825 |

The stable development set exhausts all subsets of four IDs. The held-out grid exhausts distinct before/after lists with at least two items before the change, across four injected conditions: silent revision change, cursor expiration, outage, and missing first-page revision. The oracle compares the reported set to authoritative membership at the report's cited revision. Holds never count as correct reports. Restart resolves every revision-change and expiry case within this fixture budget and holds on outages or missing revision evidence. A complete list is evidence only **as of its revision**. A later write still needs an authoritative precondition.

These are synthetic case counts, not real-world incident rates. The mock grants a single stable revision after the change. Repeated churn or a tighter budget can force restart to hold. The check also trusts the provider's revision contract; it cannot discover omissions if the provider serves inconsistent pages under the same revision. Do not ship an absence claim from a provider that cannot prove a scoped, consistent snapshot.

Related documentation: [Kubernetes consistent list pagination and cursor expiry](https://kubernetes.io/docs/reference/using-api/api-concepts/). [DynamoDB Scan](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Scan.html) explicitly does not promise snapshot isolation for an entire scan even with consistent reads enabled. The demo's numeric offsets are synthetic and are not a Kubernetes or DynamoDB client.
